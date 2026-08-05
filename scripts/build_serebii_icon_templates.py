"""Serebii Championsのタイプ別一覧（Pic列）からM-B照合画像を収集する。"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

ROOT_DIR = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT_DIR / "src"))
from champions_calc.repository import DataRepository  # noqa: E402

TYPES = "normal fire water electric grass ice fighting poison ground flying psychic bug rock ghost dragon dark steel fairy".split()
ROOT = "https://www.serebii.net/pokedex-champions/"
OUT = ROOT_DIR / "src/champions_calc/web/assets/recognition"


def get(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "ChampionsBoardCalc/0.1 (local template builder)"})
    with urlopen(request, timeout=30) as response:
        return response.read()


def rows(page: str):
    for row in re.findall(r"<tr\b.*?</tr>", page, re.I | re.S):
        images = re.findall(r'<img\b[^>]*src=["\']([^"\']+)["\']', row, re.I)
        detail = re.search(r'href=["\'][^"\']*pokedex-champions/([^/"\'.]+)(?:\.shtml)?["\']', row, re.I)
        image = next((src for src in images if "type" not in src.lower()), None)
        if not image or not detail:
            continue
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", row)).split())
        yield image, detail.group(1), text


def image_token(url: str) -> tuple[str, str] | None:
    stem = Path(url.split("?", 1)[0]).stem.lower().removeprefix("n")
    match = re.search(r"0*(\d{1,4})(?:[-_]?([a-z]+))?$", stem)
    return (match.group(1), (match.group(2) or "")) if match else None


def main():
    repo = DataRepository()
    allowed_families = {entry["key"] for entry in repo.regulation_catalog}
    species_to_family = {}
    for entry in repo.regulation_catalog:
        for form in repo.regulation_forms.get(entry["key"], []):
            species_to_family.setdefault(form["key"], entry["key"])
    candidates = {}
    for species_key, meta in repo.species_metadata.items():
        family_key = species_to_family.get(species_key)
        icon = repo.form_data.get(species_key, {}).get("icon", "")
        token = image_token(icon)
        if family_key in allowed_families and token:
            candidates.setdefault(str(meta["national_dex"]), []).append((species_key, family_key, token, meta))

    with tempfile.TemporaryDirectory(prefix="champions-serebii-") as temp_name:
        temp = Path(temp_name)
        found = {}
        skipped_rows = []
        for type_name in TYPES:
            page = get(f"{ROOT}{type_name}.shtml").decode("latin-1", errors="replace")
            for image_path, slug, row_text in rows(page):
                token = image_token(image_path)
                if not token:
                    skipped_rows.append(f"{type_name}: {slug}（画像番号を判定できません）")
                    continue
                dex, suffix = token
                pool = candidates.get(str(int(dex)), [])
                if not pool:
                    skipped_rows.append(f"{type_name}: {slug} / {image_path}（M-B名簿に対応なし）")
                    continue
                exact = [item for item in pool if item[2] == token]
                if not exact:
                    mega = "mega" in (slug + " " + row_text).lower()
                    exact = [item for item in pool if (item[3].get("form") == "mega") == mega]
                species_key, family_key, _, meta = (exact or pool)[0]
                if species_key in found:
                    continue
                source_url = urljoin(ROOT, image_path)
                suffix_name = Path(image_path.split("?", 1)[0]).suffix or ".png"
                filename = re.sub(r"[^a-zA-Z0-9_-]", "_", species_key) + suffix_name
                (temp / filename).write_bytes(get(source_url))
                found[species_key] = {
                    "file": filename, "key": family_key,
                    "name": repo.form_data.get(species_key, {}).get("name_ja", meta.get("name_ja", species_key)),
                    "formKey": species_key, "source": source_url,
                }
            time.sleep(.15)
        manifest = list(found.values())
        expected_species = {key for values in candidates.values() for key, *_ in values}
        missing_species = sorted(expected_species - set(found))
        for old in OUT.glob("*"):
            if old.is_file():
                old.unlink()
        for source in temp.iterdir():
            shutil.copy2(source, OUT / source.name)
        (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Serebii Pic列からM-B全フォーム {len(manifest)} 件を保存しました: {OUT}")
    print(f"対象 {len(expected_species)} 件 / 保存 {len(manifest)} 件 / スキップ {len(missing_species)} 件")
    if missing_species:
        print("\n[取得できなかったM-Bフォーム]")
        for key in missing_species:
            meta = repo.form_data.get(key, {})
            print(f"- {key}: {meta.get('name_ja', key)}")
    if skipped_rows:
        print("\n[対応付けをスキップしたPic行]")
        for line in sorted(set(skipped_rows)):
            print(f"- {line}")


if __name__ == "__main__":
    main()
