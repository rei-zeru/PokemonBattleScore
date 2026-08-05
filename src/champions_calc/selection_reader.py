from __future__ import annotations

import base64
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

SLOT_CENTERS = (0.178, 0.291, 0.408, 0.521, 0.638, 0.755)
CAMERA_WIDTH = 1920
CAMERA_HEIGHT = 1080
CAMERA_FPS = 60


@dataclass(frozen=True)
class SlotMatch:
    slot: int
    key: str | None
    name: str
    confidence: float
    accepted: bool
    formKey: str | None = None


class SelectionScreenReader:
    """Recognize the six opponent slots on the Champions selection screen."""

    def __init__(self, template_dir: Path, threshold: float = 0.60, capture_dir: Path | None = None):
        self.template_dir = template_dir
        self.threshold = threshold
        self.capture_dir = capture_dir or Path(__file__).resolve().parents[2] / "captures" / "camera"
        manifest_path = template_dir / "manifest.json"
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
        # The Serebii Pic assets are only 40 px square.  Detecting features on
        # the original files yields no descriptors, so enlarge them to roughly
        # the same size as the icons rendered by Champions first.
        self.orb = cv2.ORB_create(
            nfeatures=1000, edgeThreshold=5, patchSize=15, fastThreshold=5
        )
        self.templates = []
        for entry in self.manifest:
            source = cv2.imread(str(template_dir / entry["file"]), cv2.IMREAD_UNCHANGED)
            image = cv2.imread(str(template_dir / entry["file"]), cv2.IMREAD_GRAYSCALE)
            if source is None or image is None:
                continue
            enlarged = cv2.resize(image, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
            keypoints, descriptors = self.orb.detectAndCompute(enlarged, None)
            self.templates.append((entry, source, keypoints, descriptors))

    @staticmethod
    def crop_slots(frame):
        height, width = frame.shape[:2]
        x1, x2 = int(width * 0.695), int(width * 0.790)
        half_height = int(height * 0.052)
        return [
            frame[max(0, int(height * center) - half_height):min(height, int(height * center) + half_height), x1:x2]
            for center in SLOT_CENTERS
        ]

    @staticmethod
    def _red_mask(frame):
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        hue, saturation, value = cv2.split(hsv)
        return (((hue >= 160) & (hue <= 179) & (saturation > 70) & (value > 45)) * 255).astype(np.uint8)

    @classmethod
    def locate_opponent_slots(cls, frame):
        """Locate only the six red opponent panels, including shifted captures."""
        height, width = frame.shape[:2]
        red = cls._red_mask(frame).astype(np.float32) / 255.0

        # Captures can be letterboxed or shifted horizontally. Find the
        # 17%-wide region with the greatest amount of opponent-panel red.
        panel_width = max(1, int(width * 0.17))
        column_score = np.convolve(red.sum(axis=0), np.ones(panel_width), mode="valid")
        search_start = min(len(column_score) - 1, int(width * 0.55))
        panel_x = search_start + int(np.argmax(column_score[search_start:]))

        # Six panels are evenly spaced, while the trainer-name header is not
        # part of that sequence. Fit the start and spacing against red density.
        half_height = max(1, int(height * 0.055))
        best = None
        for start_ratio in np.linspace(0.17, 0.23, 61):
            for step_ratio in np.linspace(0.11, 0.125, 31):
                centers = [int(height * (start_ratio + i * step_ratio)) for i in range(6)]
                densities = []
                for center in centers:
                    y1, y2 = max(0, center - half_height), min(height, center + half_height)
                    densities.append(float(red[y1:y2, panel_x:panel_x + panel_width].mean()))
                quality = float(np.mean(densities) - 0.30 * np.std(densities))
                if best is None or quality > best[0]:
                    best = (quality, centers)

        if best is None or best[0] < 0.20:
            return cls.crop_slots(frame)
        icon_width = min(panel_width, int(width * 0.12))
        return [
            frame[max(0, center - half_height):min(height, center + half_height),
                  panel_x:min(width, panel_x + icon_width)]
            for center in best[1]
        ]

    @staticmethod
    def is_selection_screen(frame) -> bool:
        height, width = frame.shape[:2]
        roi = frame[int(height * 0.10):int(height * 0.82), int(width * 0.68):int(width * 0.87)]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        red_a = cv2.inRange(hsv, (0, 70, 45), (14, 255, 255))
        red_b = cv2.inRange(hsv, (165, 70, 45), (179, 255, 255))
        return cv2.countNonZero(red_a | red_b) / max(1, roi.shape[0] * roi.shape[1]) >= 0.12

    def _score(self, query_keypoints, query_descriptors, template_keypoints, template_descriptors) -> float:
        if query_descriptors is None or template_descriptors is None:
            return 0.0
        pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(
            query_descriptors, template_descriptors, k=2
        )
        good = [
            pair[0] for pair in pairs
            if len(pair) == 2 and pair[0].distance < 0.72 * pair[1].distance
        ]
        if len(good) < 4:
            return 0.0
        source = np.float32([template_keypoints[match.trainIdx].pt for match in good])
        target = np.float32([query_keypoints[match.queryIdx].pt for match in good])
        _, mask = cv2.estimateAffinePartial2D(
            source, target, method=cv2.RANSAC, ransacReprojThreshold=5, maxIters=1000
        )
        inliers = int(mask.sum()) if mask is not None else 0
        # Geometry rejects coincidental feature matches from the type icons,
        # lasers and panel decoration. The small tie-break rewards a stronger
        # match when two templates have the same inlier count.
        return min(1.0, inliers / 15.0) + min(len(good), 80) / 8000.0

    @staticmethod
    def _color_score(crop, template) -> float:
        """Compare the rendered sprite colors, respecting its transparent outline."""
        if template.ndim != 3:
            return float("inf")
        bgr = template[:, :, :3]
        alpha = template[:, :, 3] if template.shape[2] >= 4 else np.full(template.shape[:2], 255, np.uint8)
        best = float("inf")
        # Champions renders the 40px Pic assets at roughly 60--140px depending
        # on capture resolution and form. Search that range without assuming a
        # fixed OBS output size.
        for scale in np.linspace(1.4, 3.6, 23):
            width = round(template.shape[1] * scale)
            height = round(template.shape[0] * scale)
            if width > crop.shape[1] or height > crop.shape[0]:
                continue
            resized = cv2.resize(bgr, (width, height), interpolation=cv2.INTER_CUBIC)
            mask = cv2.resize(alpha, (width, height), interpolation=cv2.INTER_NEAREST)
            mask = np.where(mask > 64, 255, 0).astype(np.uint8)
            if cv2.countNonZero(mask) < 20:
                continue
            result = cv2.matchTemplate(crop, resized, cv2.TM_SQDIFF_NORMED, mask=mask)
            finite = result[np.isfinite(result)]
            if finite.size:
                best = min(best, float(finite.min()))
        return best

    @staticmethod
    def _color_similarity(crop, template) -> float:
        """Fallback similarity for very small, compressed camera sprites."""
        if template.ndim != 3:
            return 0.0
        bgr = template[:, :, :3]
        alpha = template[:, :, 3] if template.shape[2] >= 4 else np.full(template.shape[:2], 255, np.uint8)
        best = 0.0
        for scale in np.linspace(0.7, 1.7, 11):
            width = round(template.shape[1] * scale)
            height = round(template.shape[0] * scale)
            if width > crop.shape[1] or height > crop.shape[0]:
                continue
            resized = cv2.resize(bgr, (width, height), interpolation=cv2.INTER_CUBIC)
            mask = cv2.resize(alpha, (width, height), interpolation=cv2.INTER_NEAREST)
            mask = np.where(mask > 64, 255, 0).astype(np.uint8)
            if cv2.countNonZero(mask) < 20:
                continue
            result = cv2.matchTemplate(crop, resized, cv2.TM_CCORR_NORMED, mask=mask)
            finite = result[np.isfinite(result)]
            if finite.size:
                best = max(best, float(finite.max()))
        return best

    def recognize(self, frame) -> list[SlotMatch]:
        matches = []
        used = set()
        for index, crop in enumerate(self.locate_opponent_slots(frame)):
            # A 640x480 virtual-camera frame contains sprites only about 40px
            # high. Normalize small slot crops before ORB extraction so they
            # are compared at the same scale as Full-HD captures.
            query_scale = max(1.0, 210.0 / max(1, crop.shape[1]))
            query_crop = cv2.resize(
                crop, None, fx=query_scale, fy=query_scale, interpolation=cv2.INTER_CUBIC
            ) if query_scale > 1.0 else crop
            gray = cv2.cvtColor(query_crop, cv2.COLOR_BGR2GRAY)
            query_keypoints, query_descriptors = self.orb.detectAndCompute(gray, None)
            ranked = sorted(
                ((self._score(query_keypoints, query_descriptors, template_keypoints, descriptors), entry, template)
                 for entry, template, template_keypoints, descriptors in self.templates
                 if entry["key"] not in used),
                key=lambda pair: pair[0], reverse=True,
            )
            score, entry, _ = ranked[0] if ranked else (0.0, None, None)
            # A near-perfect geometric match is decisive. For weaker matches,
            # use sprite color/alpha similarity to separate lookalikes such as
            # Dragonite and Ampharos, which share many ORB shape features.
            if score < 0.95:
                candidates = [candidate for candidate in ranked if candidate[0] >= self.threshold]
                if len(candidates) > 1:
                    score, entry, _ = min(
                        candidates,
                        key=lambda candidate: self._color_score(crop, candidate[2]),
                    )
            # Heavy downscaling/JPEG compression can leave too few stable ORB
            # points. In that case compare all transparent sprite templates by
            # color correlation, accepting only a strong and distinct winner.
            if score < self.threshold and crop.shape[1] < 120:
                color_ranked = sorted(
                    ((self._color_similarity(crop, template), entry, template)
                     for entry, template, _keypoints, _descriptors in self.templates
                     if entry["key"] not in used),
                    key=lambda candidate: candidate[0], reverse=True,
                )
                if color_ranked:
                    color_score, color_entry, color_template = color_ranked[0]
                    runner_up = color_ranked[1][0] if len(color_ranked) > 1 else 0.0
                    if color_score >= 0.84 and color_score - runner_up >= 0.01:
                        score, entry, _ = color_score, color_entry, color_template
            accepted = entry is not None and score >= self.threshold
            if accepted:
                used.add(entry["key"])
            confidence = min(1.0, score)
            matches.append(SlotMatch(index + 1, entry["key"] if accepted else None, entry["name"] if accepted else "未判定", round(confidence, 3), accepted, entry.get("formKey") if accepted else None))
        return matches

    def scan_camera(self, camera_index: int = 0) -> dict:
        camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        try:
            if not camera.isOpened():
                raise RuntimeError(f"カメラ {camera_index} を開けません。OBS仮想カメラを開始してください。")
            # DirectShow otherwise commonly negotiates its legacy 640x480
            # default even when OBS Virtual Camera is outputting Full HD.
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            camera.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
            # Discard the first frames because a device may still return its
            # pre-negotiation format immediately after changing properties.
            ok, frame = False, None
            for _ in range(3):
                ok, frame = camera.read()
                if not ok:
                    break
            if not ok:
                raise RuntimeError("映像フレームを取得できません。")
        finally:
            camera.release()
        self.capture_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        saved_path = self.capture_dir / f"camera_{camera_index}_{stamp}.jpg"
        encoded_ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not encoded_ok:
            raise RuntimeError("カメラ画像をJPEGへ変換できませんでした。")
        saved_path.write_bytes(encoded.tobytes())
        result = self.scan_frame(frame)
        result["savedPath"] = str(saved_path.resolve())
        return result

    @staticmethod
    def available_cameras(limit: int = 10) -> list[dict]:
        cameras = []
        for index in range(limit):
            capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            try:
                if capture.isOpened():
                    ok, _ = capture.read()
                    if ok:
                        cameras.append({"index": index, "name": f"カメラ {index}"})
            finally:
                capture.release()
        return cameras

    def scan_data_url(self, data_url: str) -> dict:
        if not isinstance(data_url, str) or "," not in data_url:
            raise ValueError("画像データが不正です")
        try:
            raw = base64.b64decode(data_url.split(",", 1)[1], validate=True)
            frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        except (ValueError, TypeError) as exc:
            raise ValueError("画像を読み込めません") from exc
        if frame is None:
            raise ValueError("PNGまたはJPEG画像を選択してください")
        return self.scan_frame(frame)

    def scan_frame(self, frame) -> dict:
        ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 78])
        return {
            "selectionScreen": self.is_selection_screen(frame),
            "matches": [asdict(match) for match in self.recognize(frame)],
            "preview": "data:image/jpeg;base64," + base64.b64encode(encoded).decode("ascii") if ok else None,
            "resolution": {"width": frame.shape[1], "height": frame.shape[0]},
        }
