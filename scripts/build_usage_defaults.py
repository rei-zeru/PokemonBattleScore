"""Convert captured Yakkun battle usage into offline form-specific defaults."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from champions_calc.repository import DataRepository
from champions_calc.web_server import (
    ABILITY_JA, ITEM_JA, MOVE_JA, NATURE_JA, OFFENSIVE_ITEM_OPTIONS,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "champions_calc" / "data"
WORK = ROOT / "work"


def _most_common(values):
    """Return the modal value, preserving page/post order for ties."""
    counts = Counter(values)
    return max(values, key=lambda value: counts[value])


def main() -> None:
    repo = DataRepository(DATA)
    usage = json.loads((WORK / "yakkun_theory_usage.json").read_text(encoding="utf-8"))
    form_data = json.loads((DATA / "form_data.json").read_text(encoding="utf-8"))
    reverse_nature = {value: key for key, value in NATURE_JA.items()}
    reverse_item = {value: key for key, value in ITEM_JA.items()}
    reverse_move = {value: key for key, value in MOVE_JA.items()}
    reverse_ability = {value: key for key, value in ABILITY_JA.items()}
    stat_keys = {"HP": "hp", "攻撃": "atk", "防御": "def", "特攻": "spa", "特防": "spd", "素早": "spe"}
    move_display = {MOVE_JA.get(key, key.removeprefix("ja:")): key for key in repo.moves}
    output = {}

    for row in usage:
        if not row.get("nature") or not row.get("sp"):
            continue
        key = row["key"]
        roster_key = next((family for family, forms in repo.regulation_forms.items() if any(form["key"] == key for form in forms)), key)
        legal = {entry["move"] for entry in repo.move_options(roster_key, attacks_only=True)}
        moves = []
        move_rates = {}
        for entry in row.get("moves", []):
            move = reverse_move.get(entry["name"]) or move_display.get(entry["name"]) or f"ja:{entry['name']}"
            if move in legal and move not in moves:
                moves.append(move)
                move_rates[move] = entry["rate"]
            if len(moves) == 4:
                break
        # Keep the first supported offensive item for player-side convenience.
        item = ""
        item_rate = 0
        for entry in row.get("items", []):
            supported = reverse_item.get(entry["name"], "")
            if supported in OFFENSIVE_ITEM_OPTIONS:
                item, item_rate = supported, entry["rate"]
                break

        # Opponent defaults must follow rank 1 exactly. If rank 1 is a
        # defensive/utility item, represent it as no offensive item rather
        # than promoting the next item in the list.
        top_item = row.get("items", [{}])[0] if row.get("items") else {}
        candidate = reverse_item.get(top_item.get("name", ""), "")
        opponent_item = candidate if candidate in OFFENSIVE_ITEM_OPTIONS else ""
        abilities = {entry["name_ja"]: entry["key"] for entry in form_data.get(key, {}).get("abilities", [])}
        ability_entry = row.get("ability") or {}
        ability_name = ability_entry.get("name", "")
        ability = abilities.get(ability_name) or reverse_ability.get(ability_name, f"ja:{ability_name}" if ability_name else "")
        if not ability and abilities:
            ability = next(iter(abilities.values()))
        if "メガ" in row.get("name_ja", ""):
            item, opponent_item, item_rate = "Mega Stone", "Mega Stone", 100
        elif not item:
            item = "Life Orb"
        output[key] = {
            "nature": reverse_nature.get(row["nature"]["name"], "hardy"),
            "ability": ability,
            "item": item,
            "opponent_item": opponent_item,
            "sp": {stat_keys[name]: value for name, value in row["sp"].items() if name in stat_keys},
            "moves": moves,
            "source_url": row["theory"],
            "season": row.get("season", ""),
            "data_date": row.get("data_date", ""),
            "rates": {
                "nature": row["nature"]["rate"], "ability": ability_entry.get("rate", 0),
                "item": item_rate, "sp": row.get("sp_rate", 0), "moves": move_rates,
            },
        }

    # X/Y Mega forms have separate theory pages.  Aggregate their individual
    # builds so switching form also switches to that form's actual common set.
    xy_path = WORK / "yakkun_xy_theories.json"
    if xy_path.exists():
        for row in json.loads(xy_path.read_text(encoding="utf-8")):
            key, posts = row["key"], row.get("posts", [])
            if not posts:
                continue
            roster_key = next(
                (family for family, forms in repo.regulation_forms.items() if any(form["key"] == key for form in forms)),
                key,
            )
            legal_order = [entry["move"] for entry in repo.move_options(roster_key, attacks_only=True)]
            legal = set(legal_order)
            seen_order, move_counts = [], Counter()
            for post in posts:
                for entry in post.get("moves", []):
                    move = reverse_move.get(entry["name"]) or move_display.get(entry["name"]) or f"ja:{entry['name']}"
                    if move not in legal:
                        continue
                    if move not in seen_order:
                        seen_order.append(move)
                    move_counts[move] += 1
            moves = sorted(seen_order, key=lambda move: (-move_counts[move], seen_order.index(move)))[:4]
            for move in legal_order:
                if len(moves) == 4:
                    break
                if move not in moves:
                    moves.append(move)

            natures = [post["nature"] for post in posts if post.get("nature")]
            abilities_ja = [post["ability"] for post in posts if post.get("ability")]
            spreads = [tuple(sorted(post.get("sp", {}).items())) for post in posts if post.get("sp")]
            spread = dict(_most_common(spreads)) if spreads else {}
            ability_name = _most_common(abilities_ja) if abilities_ja else ""
            abilities = {entry["name_ja"]: entry["key"] for entry in form_data.get(key, {}).get("abilities", [])}
            ability = abilities.get(ability_name) or reverse_ability.get(ability_name, f"ja:{ability_name}" if ability_name else "")
            output[key] = {
                "nature": reverse_nature.get(_most_common(natures), "hardy") if natures else "hardy",
                "ability": ability,
                "item": "Mega Stone",
                "opponent_item": "Mega Stone",
                "sp": {stat_keys[name]: value for name, value in spread.items() if name in stat_keys},
                "moves": moves,
                "source_url": row["url"],
                "source_kind": "theory_aggregate",
                "sample_size": len(posts),
                "theory_urls": [post["url"] for post in posts],
                "rates": {
                    "nature": Counter(natures).most_common(1)[0][1] if natures else 0,
                    "ability": Counter(abilities_ja).most_common(1)[0][1] if abilities_ja else 0,
                    "item": len(posts),
                    "sp": Counter(spreads).most_common(1)[0][1] if spreads else 0,
                    "moves": dict(move_counts),
                },
            }
    (DATA / "usage_defaults.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(output)} form-specific usage defaults")


if __name__ == "__main__":
    main()
