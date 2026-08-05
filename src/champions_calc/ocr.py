from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

import cv2
import pytesseract


@dataclass(frozen=True)
class OcrMatch:
    name: str
    score: float
    raw_text: str


class BoardReader:
    def __init__(self, known_names: list[str], language: str = "jpn+eng"):
        self.known_names = known_names
        self.language = language

    def recognize(self, frame) -> list[OcrMatch]:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        enlarged = cv2.resize(gray, None, fx=1.75, fy=1.75, interpolation=cv2.INTER_CUBIC)
        binary = cv2.threshold(enlarged, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        text = pytesseract.image_to_string(binary, lang=self.language, config="--psm 11")
        return self.match_text(text)

    def match_text(self, text: str) -> list[OcrMatch]:
        normalized = "".join(text.split()).lower()
        matches = []
        for name in self.known_names:
            token = "".join(name.split()).lower()
            if token in normalized:
                score = 1.0
            else:
                score = SequenceMatcher(None, token, normalized).quick_ratio()
            if score >= 0.58:
                matches.append(OcrMatch(name, score, text.strip()))
        return sorted(matches, key=lambda item: item.score, reverse=True)


class CameraSource:
    def __init__(self, index: int = 0):
        self.index = index
        self.capture = None

    def open(self) -> None:
        self.capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
        if not self.capture.isOpened():
            raise RuntimeError(f"カメラ {self.index} を開けません。OBS仮想カメラを開始してください。")

    def read(self):
        if self.capture is None:
            self.open()
        ok, frame = self.capture.read()
        if not ok:
            raise RuntimeError("映像フレームを取得できません。")
        return frame

    def close(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None

