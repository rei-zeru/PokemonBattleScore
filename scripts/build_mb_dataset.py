"""Build the offline M-B move/form data from the captured Yakkun pages."""
from __future__ import annotations

import json
import re
from pathlib import Path

from champions_calc.repository import DataRepository
from champions_calc.web_server import ABILITY_JA, MOVE_JA


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "champions_calc" / "data"
WORK = ROOT / "work"

TYPE_MAP = {
    "ノーマル": "Normal", "ほのお": "Fire", "みず": "Water", "でんき": "Electric",
    "くさ": "Grass", "こおり": "Ice", "かくとう": "Fighting", "どく": "Poison",
    "じめん": "Ground", "ひこう": "Flying", "エスパー": "Psychic", "むし": "Bug",
    "いわ": "Rock", "ゴースト": "Ghost", "ドラゴン": "Dragon", "あく": "Dark",
    "はがね": "Steel", "フェアリー": "Fairy",
}
CATEGORY_MAP = {"物理": "physical", "特殊": "special", "変化": "status"}


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def load_work(name: str):
    return json.loads((WORK / name).read_text(encoding="utf-8"))


def main() -> None:
    repo = DataRepository(DATA)
    regulation = load("regulation_mb.json")
    old_moves = load("moves.json")
    old_learnsets = load("learnsets.json")
    exact_by_name = {row["name"]: row for row in load_work("yakkun_mb_exact.json")}
    outsiders = {row["key"]: row for row in load_work("yakkun_outsiders.json")}
    mega_by_name = {row["name"]: row for row in load_work("yakkun_mega_raw.json")}
    ability_rows = load_work("yakkun_offer_abilities.json")
    abilities_by_url = {row["url"].rstrip("/"): row["abilities"] for row in ability_rows}

    reverse_move = {ja: key for key, ja in MOVE_JA.items()}
    reverse_ability = {ja: key for key, ja in ABILITY_JA.items()}
    # Japanese-keyed rows are generated data; rebuild them to remove stale/duplicate labels.
    moves_by_key = {row["name"]: row for row in old_moves if not row["name"].startswith("ja:")}
    existing_display = {
        MOVE_JA.get(key, key.removeprefix("ja:")): key for key in moves_by_key
    }

    def clean_move_name(name: str) -> str:
        return re.sub(r"(?:(?:人気|NEW|New|シングル|ダブル)+)$", "", name).strip()

    def move_key(source: dict) -> str:
        name = clean_move_name(source["name"])
        key = reverse_move.get(name) or existing_display.get(name) or f"ja:{name}"
        if key not in moves_by_key:
            number = re.search(r"\d+", source.get("power", ""))
            moves_by_key[key] = {
                "name": key,
                "move_type": TYPE_MAP[source["type"]],
                "category": CATEGORY_MAP[source["category"]],
                "power": int(number.group()) if number else 0,
            }
        return key

    pokemon = {}

    def entries_for(source: dict, priority_keys: list[str]) -> list[dict]:
        ordered = []
        seen_names = set()
        for key in priority_keys:
            if key not in moves_by_key:
                continue
            display = MOVE_JA.get(key, key.removeprefix("ja:"))
            if display not in seen_names:
                ordered.append({"move": key, "status": "verified"})
                seen_names.add(display)
        # 図鑑上で「人気」とされる攻撃技を先に並べ、初期4枠へ採用する。
        candidates = sorted(
            enumerate(source["moves"]),
            key=lambda pair: (0 if "人気" in pair[1].get("name", "") else 1, pair[0]),
        )
        for _, candidate in candidates:
            if candidate.get("category") not in CATEGORY_MAP or candidate.get("type") not in TYPE_MAP:
                continue
            key = move_key(candidate)
            display = clean_move_name(candidate["name"])
            if display not in seen_names:
                ordered.append({"move": key, "status": "verified"})
                seen_names.add(display)
        return ordered

    for catalog in repo.regulation_catalog:
        source = exact_by_name[catalog["name"]]
        priority = repo.meta_sets.get(catalog["key"], {}).get("moves", [])
        pokemon[catalog["key"]] = {
            "source_url": source["url"],
            "retrieved_at": "2026-07-19",
            "note": "ポケモンチャンピオンズ図鑑掲載の覚える技。主要技を先頭に保持。",
            "moves": entries_for(source, priority),
        }
    for key, preset in repo.meta_sets.items():
        if key not in pokemon:
            source = outsiders[key]
            pokemon[key] = {
                "source_url": source["url"],
                "retrieved_at": "2026-07-19",
                "note": "MVP初期構成（M-B対象外表示用）。",
                "moves": entries_for(source, preset.get("moves", [])),
            }

    learnsets = {
        "schema_version": 3,
        "retrieved_at": "2026-07-19",
        "source_name": "ポケモン徹底攻略 ポケモンチャンピオンズ図鑑",
        "source_url": "https://yakkun.com/ch/zukan/",
        "pokemon": pokemon,
    }

    metadata_by_ja = {meta["name_ja"]: key for key, meta in repo.species_metadata.items()}
    form_data = {}
    for row in regulation["pokemon"]:
        key = metadata_by_ja[row["name_ja"]]
        if row["is_mega"]:
            source = mega_by_name[row["name_ja"]]
        else:
            source = exact_by_name[row["name_ja"]]
        ability_ja = source.get("ability", "")
        ability = reverse_ability.get(ability_ja, f"ja:{ability_ja}" if ability_ja else "")
        source_url = source.get("url", "")
        raw_abilities = abilities_by_url.get(source_url.rstrip("/"), [])
        abilities = [
            {
                "key": reverse_ability.get(entry["name_ja"], f"ja:{entry['name_ja']}"),
                "name_ja": entry["name_ja"],
            }
            for entry in raw_abilities
        ]
        if ability and all(entry["key"] != ability for entry in abilities):
            abilities.insert(0, {"key": ability, "name_ja": ability_ja})
        page_key = source_url.rstrip("/").rsplit("/", 1)[-1]
        icon = source.get("image", "") or (
            f"https://img.yakkun.com/sprites/home/{page_key}.png" if page_key.startswith("n") else ""
        )
        form_data[key] = {
            "name_ja": row["name_ja"],
            "ability": ability,
            "ability_ja": ability_ja,
            "abilities": abilities or ([{"key": ability, "name_ja": ability_ja}] if ability else []),
            "icon": icon,
            "source_url": source_url,
            "retrieved_at": "2026-07-19",
        }

    (DATA / "moves.json").write_text(
        json.dumps(list(moves_by_key.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / "learnsets.json").write_text(
        json.dumps(learnsets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / "form_data.json").write_text(
        json.dumps(form_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(pokemon)} roster learnsets, {len(moves_by_key)} moves, {len(form_data)} forms")


if __name__ == "__main__":
    main()
