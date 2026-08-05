from __future__ import annotations

import json
import threading
import webbrowser
from dataclasses import asdict, replace
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .damage import calculate, effective_move_type
from .models import NATURE_MODIFIERS
from .repository import DataRepository
from .party_store import PartyStore


PLAYER_SIZE = 6
OPPONENT_SIZE = 6
DEFAULT_PLAYER = ["Mega Mawile", "Dragonite", "Gardevoir", "Charizard", "Aegislash", "Hydrapple"]
DEFAULT_OPPONENT_FIXED = ["Mega Raichu X", "Charizard", "Aegislash"]
DEFAULT_OPPONENT_JA = ["フシギバナ", "カメックス", "サーフゴー"]

DISPLAY = {
    "Mawile": ("クチート", "303"),
    "Mega Mawile": ("メガクチート", "10052"),
    "Dragonite": ("カイリュー", "149"),
    "Mega Dragonite": ("メガカイリュー", None),
    "Urshifu-Rapid-Strike": ("ウーラオス（れんげき）", "10191"),
    "Mega Raichu X": ("メガライチュウX", None),
    "Raichu": ("ライチュウ", "26"),
    "Mega Raichu Y": ("メガライチュウY", None),
    "Hydrapple": ("カミツオロチ", "1019"),
    "Gardevoir": ("サーナイト", "282"),
    "Mega Gardevoir": ("メガサーナイト", "10051"),
    "Charizard": ("リザードン", "6"),
    "Mega Charizard X": ("メガリザードンX", "10034"),
    "Mega Charizard Y": ("メガリザードンY", "10035"),
    "Aegislash": ("ギルガルド", "681"),
    "Aegislash-Blade": ("ギルガルド（ブレードフォルム）", "10026"),
    "Dondozo": ("ヘイラッシャ", "977"),
}

MOVE_JA = {
    "Play Rough": "じゃれつく", "Iron Head": "アイアンヘッド",
    "Sucker Punch": "ふいうち", "Swords Dance": "つるぎのまい",
    "Extreme Speed": "しんそく", "Earthquake": "じしん",
    "Ice Spinner": "アイススピナー", "Dragon Claw": "ドラゴンクロー",
    "Surging Strikes": "すいりゅうれんだ", "Close Combat": "インファイト",
    "Aqua Jet": "アクアジェット", "U-turn": "とんぼがえり",
    "Volt Tackle": "ボルテッカー", "Wild Charge": "ワイルドボルト",
    "Fake Out": "ねこだまし", "Fickle Beam": "きまぐレーザー",
    "Giga Drain": "ギガドレイン", "Earth Power": "だいちのちから",
    "Recover": "じこさいせい", "Moonblast": "ムーンフォース",
    "Psychic": "サイコキネシス", "Shadow Ball": "シャドーボール",
    "Aura Sphere": "はどうだん", "Flamethrower": "かえんほうしゃ",
    "Air Slash": "エアスラッシュ", "Dragon Pulse": "りゅうのはどう",
    "Focus Blast": "きあいだま", "Flash Cannon": "ラスターカノン",
    "King's Shield": "キングシールド", "Sacred Sword": "せいなるつるぎ",
    "Wave Crash": "ウェーブタックル", "Body Press": "ボディプレス",
    "Rest": "ねむる", "Crunch": "かみくだく", "Knock Off": "はたきおとす",
    "Ice Punch": "れいとうパンチ", "Stone Edge": "ストーンエッジ",
    "Draco Meteor": "りゅうせいぐん", "Brick Break": "かわらわり",
    "Thunder Punch": "かみなりパンチ",
}

TYPE_JA = {
    "Normal": "ノーマル", "Fire": "ほのお", "Water": "みず", "Electric": "でんき",
    "Grass": "くさ", "Ice": "こおり", "Fighting": "かくとう", "Poison": "どく",
    "Ground": "じめん", "Flying": "ひこう", "Psychic": "エスパー", "Bug": "むし",
    "Rock": "いわ", "Ghost": "ゴースト", "Dragon": "ドラゴン", "Dark": "あく",
    "Steel": "はがね", "Fairy": "フェアリー",
}

ABILITY_JA = {
    "Huge Power": "ちからもち", "Multiscale": "マルチスケイル",
    "Unseen Fist": "ふかしのこぶし", "Electric Surge": "エレキメイカー",
    "Regenerator": "さいせいりょく", "Trace": "トレース", "Blaze": "もうか",
    "Stance Change": "バトルスイッチ", "Unaware": "てんねん",
    "Intimidate": "いかく", "Static": "せいでんき", "No Guard": "ノーガード",
    "Pixilate": "フェアリースキン", "Tough Claws": "かたいツメ", "Drought": "ひでり",
    "Aerilate": "スカイスキン", "Refrigerate": "フリーズスキン",
    "Galvanize": "エレキスキン", "Dragonize": "ドラゴンスキン", "Normalize": "ノーマルスキン",
}

ITEM_JA = {
    "Mega Stone": "対応メガストーン",
    "Mawilite": "クチートナイト", "Choice Band": "こだわりハチマキ",
    "Choice Scarf": "こだわりスカーフ", "Raichunite X": "ライチュウナイトX",
    "Assault Vest": "とつげきチョッキ", "Heavy-Duty Boots": "あつぞこブーツ",
    "Leftovers": "たべのこし",
    "Choice Specs": "こだわりメガネ", "Life Orb": "いのちのたま",
    "Expert Belt": "たつじんのおび", "Muscle Band": "ちからのハチマキ",
    "Wise Glasses": "ものしりメガネ", "Silk Scarf": "シルクのスカーフ",
    "Charcoal": "もくたん", "Mystic Water": "しんぴのしずく", "Magnet": "じしゃく",
    "Miracle Seed": "きせきのタネ", "Never-Melt Ice": "とけないこおり",
    "Black Belt": "くろおび", "Poison Barb": "どくバリ", "Soft Sand": "やわらかいすな",
    "Sharp Beak": "するどいくちばし", "Twisted Spoon": "まがったスプーン",
    "Silver Powder": "ぎんのこな", "Hard Stone": "かたいいし", "Spell Tag": "のろいのおふだ",
    "Dragon Fang": "りゅうのキバ", "Black Glasses": "くろいメガネ",
    "Metal Coat": "メタルコート", "Fairy Feather": "ようせいのハネ",
}

ITEM_OPTIONS = [
    "", "Mega Stone", "Choice Band", "Choice Specs", "Life Orb", "Expert Belt", "Assault Vest",
    "Muscle Band", "Wise Glasses", "Silk Scarf", "Charcoal", "Mystic Water", "Magnet",
    "Miracle Seed", "Never-Melt Ice", "Black Belt", "Poison Barb", "Soft Sand",
    "Sharp Beak", "Twisted Spoon", "Silver Powder", "Hard Stone", "Spell Tag",
    "Dragon Fang", "Black Glasses", "Metal Coat", "Fairy Feather",
]

# Items that directly increase outgoing damage. Defensive items remain in the
# manual picker because they affect incoming damage, but are not auto-selected
# for an opponent when their usage rate is highest.
OFFENSIVE_ITEM_OPTIONS = set(ITEM_OPTIONS) - {"", "Assault Vest"}

FORM_OPTIONS = {
    "Mega Mawile": [
        {"key": "Mawile", "name": "クチート", "mode": "off", "ability": "Intimidate"},
        {"key": "Mega Mawile", "name": "メガクチート", "mode": "mega", "ability": "Huge Power"},
    ],
    "Dragonite": [
        {"key": "Dragonite", "name": "カイリュー", "mode": "off", "ability": "Multiscale"},
        {"key": "Mega Dragonite", "name": "メガカイリュー", "mode": "mega", "ability": "Multiscale"},
    ],
    "Mega Raichu X": [
        {"key": "Raichu", "name": "ライチュウ", "mode": "off", "ability": "Static"},
        {"key": "Mega Raichu X", "name": "メガライチュウX", "mode": "x", "ability": "Electric Surge"},
        {"key": "Mega Raichu Y", "name": "メガライチュウY", "mode": "y", "ability": "No Guard"},
    ],
    "Gardevoir": [
        {"key": "Gardevoir", "name": "サーナイト", "mode": "off", "ability": "Trace"},
        {"key": "Mega Gardevoir", "name": "メガサーナイト", "mode": "mega", "ability": "Pixilate"},
    ],
    "Charizard": [
        {"key": "Charizard", "name": "リザードン", "mode": "off", "ability": "Blaze"},
        {"key": "Mega Charizard X", "name": "メガリザードンX", "mode": "x", "ability": "Tough Claws"},
        {"key": "Mega Charizard Y", "name": "メガリザードンY", "mode": "y", "ability": "Drought"},
    ],
    "Aegislash": [
        {"key": "Aegislash", "name": "ギルガルド（シールドフォルム）", "mode": "shield", "ability": "Stance Change"},
        {"key": "Aegislash-Blade", "name": "ギルガルド（ブレードフォルム）", "mode": "blade", "ability": "Stance Change"},
    ],
}

NATURE_JA = {
    "adamant": "いじっぱり", "modest": "ひかえめ", "jolly": "ようき",
    "timid": "おくびょう", "bold": "ずぶとい", "calm": "おだやか",
    "impish": "わんぱく", "careful": "しんちょう", "neutral": "無補正",
    "hardy": "がんばりや", "lonely": "さみしがり", "brave": "ゆうかん",
    "naughty": "やんちゃ", "docile": "すなお", "relaxed": "のんき",
    "lax": "のうてんき", "hasty": "せっかち", "serious": "まじめ",
    "naive": "むじゃき", "mild": "おっとり", "quiet": "れいせい",
    "bashful": "てれや", "rash": "うっかりや", "gentle": "おとなしい",
    "sassy": "なまいき", "quirky": "きまぐれ",
}

NATURE_OPTIONS = [
    "neutral", "lonely", "brave", "adamant", "naughty", "bold", "relaxed",
    "impish", "lax", "timid", "hasty", "jolly", "naive", "modest", "mild",
    "quiet", "rash", "calm", "gentle", "sassy", "careful",
]
NEUTRAL_NATURES = {"neutral", "hardy", "docile", "serious", "bashful", "quirky"}

ROSTER_JA = {
    "Mega Mawile": "クチート", "Dragonite": "カイリュー",
    "Urshifu-Rapid-Strike": "ウーラオス（れんげきのかた）",
    "Mega Raichu X": "ライチュウ", "Hydrapple": "カミツオロチ",
    "Gardevoir": "サーナイト", "Charizard": "リザードン",
    "Aegislash": "ギルガルド", "Dondozo": "ヘイラッシャ",
}


def icon_url(repo: DataRepository, name: str) -> str | None:
    if name == "Mega Raichu X":
        return "/assets/mega-raichu-x.png?v=2"
    form_icon = repo.form_data.get(name, {}).get("icon")
    if form_icon:
        return form_icon
    sprite_id = DISPLAY.get(name, (name, None))[1]
    if not sprite_id:
        return None
    return (
        "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"
        f"other/official-artwork/{sprite_id}.png"
    )


def default_rosters(repo: DataRepository) -> tuple[list[str], list[str]]:
    by_name = {entry["name"]: entry["key"] for entry in repo.regulation_catalog}
    opponent = list(DEFAULT_OPPONENT_FIXED)
    opponent.extend(by_name[name] for name in DEFAULT_OPPONENT_JA)
    return list(DEFAULT_PLAYER), opponent


def build_payload(
    repo: DataRepository,
    player_points: list[dict[str, int]] | None = None,
    opponent_points: list[dict[str, int]] | None = None,
    player_hp: list[int] | None = None,
    opponent_hp: list[int] | None = None,
    player_move_names: list[list[str]] | None = None,
    opponent_move_names: list[list[str]] | None = None,
    player_items: list[str] | None = None,
    opponent_items: list[str] | None = None,
    player_forms: list[str] | None = None,
    opponent_forms: list[str] | None = None,
    player_natures: list[str] | None = None,
    opponent_natures: list[str] | None = None,
    player_stat_stages: list[dict[str, int]] | None = None,
    opponent_stat_stages: list[dict[str, int]] | None = None,
    player_abilities: list[str] | None = None,
    opponent_abilities: list[str] | None = None,
    player_type_overrides: list[str | None] | None = None,
    opponent_type_overrides: list[str | None] | None = None,
    player_roster: list[str] | None = None,
    opponent_roster: list[str] | None = None,
    weather: str = "none",
    field: str = "none",
    player_reflect: bool = False,
    player_light_screen: bool = False,
    opponent_reflect: bool = False,
    opponent_light_screen: bool = False,
) -> dict:
    if weather not in {"none", "sun", "rain", "sandstorm", "snow"}:
        raise ValueError("天候の指定が不正です")
    if field not in {"none", "electric", "grassy", "psychic", "misty"}:
        raise ValueError("フィールドの指定が不正です")
    if not all(isinstance(value, bool) for value in (
        player_reflect, player_light_screen, opponent_reflect, opponent_light_screen
    )):
        raise ValueError("壁の指定が不正です")
    default_player, default_opponent = default_rosters(repo)
    player_roster = player_roster or default_player
    opponent_roster = opponent_roster or default_opponent
    roster_catalog = []
    seen_roster_keys = set()
    for entry in repo.regulation_catalog:
        if entry["key"] not in seen_roster_keys:
            roster_catalog.append(entry)
            seen_roster_keys.add(entry["key"])
    catalog_keys = {entry["key"] for entry in roster_catalog}
    if len(player_roster) != PLAYER_SIZE or len(opponent_roster) != OPPONENT_SIZE:
        raise ValueError("パーティの登録数が一致しません")
    selectable_roster = catalog_keys
    if any(name not in selectable_roster for name in player_roster + opponent_roster):
        raise ValueError("登録できないポケモンが含まれています")
    player = [repo.build(name) for name in player_roster]
    opponent = [repo.build(name) for name in opponent_roster]
    for roster, builds, requested_forms in (
        (player_roster, player, player_forms), (opponent_roster, opponent, opponent_forms)
    ):
        if requested_forms is not None and len(requested_forms) != len(builds):
            raise ValueError("パーティのメガ進化状態数が一致しません")
        for index, (roster_name, build) in enumerate(zip(roster, builds, strict=True)):
            # Keep legacy MVP keys while adding the complete regulation form
            # set (including regional forms). Some saved parties still use the
            # former keys, whereas image recognition returns the latter.
            options = []
            seen_form_keys = set()
            for option in [*FORM_OPTIONS.get(roster_name, []), *repo.regulation_forms.get(roster_name, [])]:
                if option["key"] not in seen_form_keys:
                    options.append(option)
                    seen_form_keys.add(option["key"])
            selected = requested_forms[index] if requested_forms is not None else build.species.name
            if options:
                form = next((option for option in options if option["key"] == selected), None)
                if form is None:
                    raise ValueError(f"{roster_name}のフォーム指定が不正です")
                build.species = repo.species[form["key"]]
                repo.apply_default_preset(build, form["key"])
                if not build.ability:
                    build.ability = form["ability"]
    for builds, abilities in ((player, player_abilities), (opponent, opponent_abilities)):
        if abilities is not None and len(abilities) != len(builds):
            raise ValueError("パーティの特性数が一致しません")
        for index, build in enumerate(builds):
            options = repo.form_data.get(build.species.name, {}).get("abilities", [])
            valid = {entry["key"] for entry in options}
            if build.ability:
                valid.add(build.ability)
            selected = abilities[index] if abilities is not None else build.ability
            if selected in valid:
                build.ability = selected
            elif abilities is not None and selected:
                raise ValueError(f"{build.species.name}が持たない特性です")

    valid_types = set(TYPE_JA)
    for builds, overrides in ((player, player_type_overrides), (opponent, opponent_type_overrides)):
        if overrides is None:
            continue
        if len(overrides) != len(builds):
            raise ValueError("タイプ変更数が一致しません")
        for build, selected_type in zip(builds, overrides, strict=True):
            if selected_type in (None, ""):
                continue
            if selected_type not in valid_types:
                raise ValueError("変更後のタイプが不正です")
            build.species = replace(build.species, types=(selected_type,))
    for side, builds, items in (
        ("player", player, player_items), ("opponent", opponent, opponent_items)
    ):
        if items is not None and len(items) != len(builds):
            raise ValueError("パーティの持ち物数が一致しません")
        for index, build in enumerate(builds):
            item = items[index] if items is not None else build.item
            uses_default = items is None or item is None
            if item is None:
                item = build.item
            if side == "opponent" and uses_default:
                preset = repo.usage_defaults.get(build.species.name, {})
                # Only an item explicitly derived from the usage-rate data may
                # be auto-equipped on an opponent. A generated fallback build
                # often carries Life Orb, but that is not evidence that Life
                # Orb is this form's most-used item.
                item = preset.get("opponent_item", "")
                if item not in OFFENSIVE_ITEM_OPTIONS:
                    item = ""
            build.item = item if item in ITEM_OPTIONS else ""
    for builds, natures in ((player, player_natures), (opponent, opponent_natures)):
        if natures is not None and len(natures) != len(builds):
            raise ValueError("パーティの性格数が一致しません")
        for index, build in enumerate(builds):
            nature = natures[index] if natures is not None else build.nature.lower()
            if nature is None:
                nature = build.nature.lower()
            if nature in NEUTRAL_NATURES:
                nature = "neutral"
            if nature not in NATURE_OPTIONS:
                raise ValueError("候補にない性格が指定されました")
            build.nature = nature

    for builds, stages in ((player, player_stat_stages), (opponent, opponent_stat_stages)):
        if stages is None:
            continue
        if len(stages) != len(builds):
            raise ValueError("パーティの能力ランク数が一致しません")
        for build, values in zip(builds, stages, strict=True):
            if values is not None:
                build.set_stat_stages(values)

    # 初期構成に含まれていた変化技を除き、攻撃技4枠へ補完する。
    for roster, builds in ((player_roster, player), (opponent_roster, opponent)):
        for roster_name, build in zip(roster, builds, strict=True):
            learnset_name = (build.species.name
                             if repo.move_options(build.species.name, attacks_only=True)
                             else roster_name)
            legal = repo.move_options(learnset_name, attacks_only=True)
            legal_names = {entry["move"] for entry in legal}
            # A base-form preset may still be attached before a regional or
            # Mega form is selected. Do not carry its illegal moves into the
            # selected form's four-move set.
            selected = [move.name for move in build.moves
                        if move.category != "status" and move.name in legal_names]
            for entry in legal:
                if len(selected) >= 4:
                    break
                if entry["move"] not in selected:
                    selected.append(entry["move"])
            repo.select_moves(build, selected[:4], learnset_name=learnset_name)
    for builds, overrides in ((player, player_points), (opponent, opponent_points)):
        if overrides is None:
            continue
        if len(overrides) != len(builds):
            raise ValueError("パーティの能力ポイント数が一致しません")
        for build, points in zip(builds, overrides, strict=True):
            if points is None:
                continue
            build.set_stat_points(points)
    for builds, hp_values in ((player, player_hp), (opponent, opponent_hp)):
        if hp_values is None:
            continue
        if len(hp_values) != len(builds):
            raise ValueError("パーティの残存HP数が一致しません")
        for build, hp_percent in zip(builds, hp_values, strict=True):
            if not isinstance(hp_percent, int) or not 0 <= hp_percent <= 100:
                raise ValueError("残存HPは0～100%で指定してください")
            build.hp_percent = hp_percent
    for builds, selections in (
        (player, player_move_names), (opponent, opponent_move_names)
    ):
        if selections is None:
            continue
        if len(selections) != len(builds):
            raise ValueError("パーティの技構成数が一致しません")
        roster = player_roster if builds is player else opponent_roster
        for roster_name, build, move_names in zip(roster, builds, selections, strict=True):
            if move_names is None:
                continue
            learnset_name = (build.species.name
                             if repo.move_options(build.species.name, attacks_only=True)
                             else roster_name)
            repo.select_moves(build, [name for name in move_names if name], learnset_name=learnset_name)

    def pokemon(build, roster_name: str, side: str, index: int) -> dict:
        metadata = repo.species_metadata[build.species.name]
        learnset_name = (build.species.name
                         if repo.move_options(build.species.name, attacks_only=True)
                         else roster_name)
        ability_options = repo.form_data.get(build.species.name, {}).get("abilities", [])
        ja_name = metadata.get("name_ja") or DISPLAY.get(
            build.species.name, (build.species.name, None)
        )[0]
        return {
            "id": f"{side}-{index}", "key": build.species.name, "name": ja_name,
            "rosterKey": roster_name,
            "icon": icon_url(repo, build.species.name) or (
                "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"
                f"other/official-artwork/{metadata['national_dex']}.png"
                if metadata.get("national_dex") else None
            ),
            "types": [{"key": t.lower(), "name": TYPE_JA.get(t, t)} for t in build.species.types],
            "originalTypes": [{"key": t.lower(), "name": TYPE_JA.get(t, t)} for t in repo.species[build.species.name].types],
            "typeOverride": (build.species.types[0] if build.species.types != repo.species[build.species.name].types else None),
            "typeChangeEnabled": build.ability in {"Protean", "ja:へんげんじざい"},
            "nature": NATURE_JA.get("neutral" if build.nature.lower() in NEUTRAL_NATURES else build.nature.lower(), build.nature),
            "natureKey": "neutral" if build.nature.lower() in NEUTRAL_NATURES else build.nature.lower(),
            "natureOptions": [
                {"key": nature, "name": NATURE_JA[nature]} for nature in NATURE_OPTIONS
            ],
            "natureUp": (NATURE_MODIFIERS.get(build.nature.lower()) or (None, None))[0],
            "natureDown": (NATURE_MODIFIERS.get(build.nature.lower()) or (None, None))[1],
            "ability": (
                ABILITY_JA.get(build.ability, build.ability.removeprefix("ja:"))
                if build.ability else "未設定"
            ),
            "abilityKey": build.ability,
            "abilityOptions": ability_options or ([{
                "key": build.ability,
                "name_ja": ABILITY_JA.get(build.ability, build.ability.removeprefix("ja:")),
            }] if build.ability else []),
            "item": ITEM_JA.get(build.item, build.item) if build.item else "なし",
            "itemKey": build.item,
            "itemName": ITEM_JA.get(build.item, build.item) if build.item else "なし",
            "itemOptions": [
                {"key": item, "name": ITEM_JA.get(item, item) if item else "なし"}
                for item in ITEM_OPTIONS
            ],
            "hp": build.stat("hp"), "hpPercent": build.hp_percent,
            "stats": {
                key: {"value": build.stat(key), "point": build.sp.get(key, 0), "stage": build.stat_stages.get(key, 0)}
                for key in ("hp", "atk", "def", "spa", "spd", "spe")
            },
            "statPointTotal": sum(build.sp.values()),
            "selectedMoves": [move.name for move in build.moves],
            "moveOptions": [{
                "key": "", "name": "なし", "type": "", "typeName": "",
                "status": "none", "sources": [],
            }] + [
                {
                    "key": entry["move"],
                    "name": MOVE_JA.get(entry["move"], entry["move"].removeprefix("ja:")),
                    "type": repo.moves[entry["move"]].move_type.lower(),
                    "typeName": TYPE_JA.get(repo.moves[entry["move"]].move_type, repo.moves[entry["move"]].move_type),
                    "status": entry.get("status", "verified"),
                    "sources": entry.get("sources", []),
                }
                for entry in repo.move_options(learnset_name, attacks_only=True)
            ],
            "learnsetSource": repo.learnset_sources.get(learnset_name, {}),
            "form": build.species.name,
            "formOptions": FORM_OPTIONS.get(roster_name) or repo.regulation_forms.get(roster_name, []),
        }

    player_json = [pokemon(p, player_roster[i], "player", i) for i, p in enumerate(player)]
    opponent_json = [pokemon(p, opponent_roster[i], "opponent", i) for i, p in enumerate(opponent)]
    def move_payload(active) -> list[dict]:
        moves = []
        for move in active.moves:
            display_type = effective_move_type(active, move)
            results = [
                asdict(calculate(
                    active, target, move, weather=weather, field=field,
                    reflect=opponent_reflect, light_screen=opponent_light_screen,
                ))
                for target in opponent
            ]
            moves.append({
                "key": move.name, "name": MOVE_JA.get(move.name, move.name.removeprefix("ja:")),
                "type": display_type.lower(),
                "typeName": TYPE_JA.get(display_type, display_type),
                "originalType": move.move_type.lower(),
                "category": "物理" if move.category == "physical" else "特殊" if move.category == "special" else "変化",
                "power": move.power, "results": results,
            })
        return moves

    player_moves = [move_payload(build) for build in player]
    opponent_moves = []
    for active in opponent:
        moves = []
        for move in active.moves:
            display_type = effective_move_type(active, move)
            results = [
                asdict(calculate(
                    active, target, move, weather=weather, field=field,
                    reflect=player_reflect, light_screen=player_light_screen,
                ))
                for target in player
            ]
            moves.append({
                "key": move.name, "name": MOVE_JA.get(move.name, move.name.removeprefix("ja:")),
                "type": display_type.lower(),
                "typeName": TYPE_JA.get(display_type, display_type),
                "originalType": move.move_type.lower(),
                "category": "物理" if move.category == "physical" else "特殊" if move.category == "special" else "変化",
                "power": move.power, "results": results,
            })
        opponent_moves.append(moves)
    return {
        "app": {"name": "DAMEKEI", "subtitle": "CHAMPIONS DAMAGE DESK", "version": "0.4.0"},
        "session": {"capture": "待機", "ocr": "待機", "log": "待機"},
        "player": player_json, "opponent": opponent_json,
        "moves": player_moves[0], "playerMoves": player_moves,
        "opponentMoves": opponent_moves,
        "activePlayer": 0, "activeOpponent": 0,
        "rosterOptions": [
            {
                "key": entry["key"], "name": entry["name"],
                "defaultForm": (FORM_OPTIONS.get(entry["key"]) or repo.regulation_forms.get(entry["key"], [{"key": entry["key"]}]))[0]["key"],
                "dex": entry["dex"],
                "eligible": entry.get("eligible", True),
            }
            for entry in roster_catalog
        ],
        "regulation": repo.regulation_metadata,
        "battle": {
            "weather": weather, "field": field,
            "playerReflect": player_reflect, "playerLightScreen": player_light_screen,
            "opponentReflect": opponent_reflect, "opponentLightScreen": opponent_light_screen,
        },
    }


class AppHandler(SimpleHTTPRequestHandler):
    repo = DataRepository()
    web_root = Path(str(files("champions_calc").joinpath("web")))
    selection_reader = None
    party_store = PartyStore()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.web_root), **kwargs)

    def end_headers(self):
        # This is a local development app whose UI changes frequently. Prevent
        # an older app.js from surviving a server restart in the browser cache.
        if not urlparse(self.path).path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/cameras":
            try:
                if self.selection_reader is None:
                    from .selection_reader import SelectionScreenReader
                    type(self).selection_reader = SelectionScreenReader(self.web_root / "assets" / "recognition")
                body = json.dumps({"cameras": self.selection_reader.available_cameras()}, ensure_ascii=False).encode("utf-8")
                self._send_json(200, body)
            except ImportError:
                body = json.dumps({"error": "カメラ検出にはOpenCVが必要です"}, ensure_ascii=False).encode("utf-8")
                self._send_json(400, body)
            return
        if path == "/api/parties":
            body = json.dumps({"parties": self.party_store.load()}, ensure_ascii=False).encode("utf-8")
            self._send_json(200, body)
            return
        if path == "/api/pokemon-options":
            try:
                query = parse_qs(urlparse(self.path).query)
                roster_key = query.get("rosterKey", [""])[0]
                form_key = query.get("formKey", [""])[0]
                kwargs = {"player_roster": [roster_key] * PLAYER_SIZE}
                if form_key:
                    kwargs["player_forms"] = [form_key] * PLAYER_SIZE
                pokemon = build_payload(self.repo, **kwargs)["player"][0]
                body = json.dumps({"pokemon": pokemon}, ensure_ascii=False).encode("utf-8")
                self._send_json(200, body)
            except (ValueError, TypeError) as exc:
                self._send_json(400, json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8"))
            return
        if path == "/api/state":
            body = json.dumps(build_payload(self.repo), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/calculate", "/api/capture/scan", "/api/capture/image", "/api/parties/save", "/api/parties/delete"):
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            max_length = 8_000_000 if path == "/api/capture/image" else 64_000
            if length <= 0 or length > max_length:
                raise ValueError("リクエストサイズが不正です")
            request = json.loads(self.rfile.read(length).decode("utf-8"))
            if path in ("/api/parties/save", "/api/parties/delete"):
                if path.endswith("save"):
                    party = request.get("party", {})
                    pokemon = party.get("pokemon", [])
                    if not isinstance(pokemon, list) or len(pokemon) != PLAYER_SIZE:
                        raise ValueError("パーティは6体登録してください")
                    build_payload(
                        self.repo,
                        player_roster=[p.get("rosterKey", "") for p in pokemon],
                        player_forms=[p.get("form", "") for p in pokemon],
                        player_abilities=[p.get("abilityKey", "") for p in pokemon],
                        player_items=[p.get("itemKey", "") for p in pokemon],
                        player_natures=[p.get("natureKey", "") for p in pokemon],
                        player_move_names=[p.get("selectedMoves", []) for p in pokemon],
                        player_points=[p.get("statPoints", {}) for p in pokemon],
                    )
                    parties = self.party_store.save(party)
                else:
                    parties = self.party_store.delete(str(request.get("name", "")))
                self._send_json(200, json.dumps({"parties": parties}, ensure_ascii=False).encode("utf-8"))
                return
            if path in ("/api/capture/scan", "/api/capture/image"):
                if self.selection_reader is None:
                    from .selection_reader import SelectionScreenReader
                    type(self).selection_reader = SelectionScreenReader(self.web_root / "assets" / "recognition")
                camera_index = int(request.get("cameraIndex", 0))
                if not 0 <= camera_index <= 9:
                    raise ValueError("カメラ番号は0～9で指定してください")
                result = (self.selection_reader.scan_data_url(request.get("image", ""))
                          if path == "/api/capture/image"
                          else self.selection_reader.scan_camera(camera_index))
                body = json.dumps(result, ensure_ascii=False).encode("utf-8")
                status = 200
                self._send_json(status, body)
                return
            payload = build_payload(
                self.repo,
                player_points=request.get("player"),
                opponent_points=request.get("opponent"),
                player_hp=request.get("playerHp"),
                opponent_hp=request.get("opponentHp"),
                player_move_names=request.get("playerMoves"),
                opponent_move_names=request.get("opponentMoves"),
                player_items=request.get("playerItems"),
                opponent_items=request.get("opponentItems"),
                player_forms=request.get("playerForms"),
                opponent_forms=request.get("opponentForms"),
                player_natures=request.get("playerNatures"),
                opponent_natures=request.get("opponentNatures"),
                player_stat_stages=request.get("playerStatStages"),
                opponent_stat_stages=request.get("opponentStatStages"),
                player_abilities=request.get("playerAbilities"),
                opponent_abilities=request.get("opponentAbilities"),
                player_type_overrides=request.get("playerTypes"),
                opponent_type_overrides=request.get("opponentTypes"),
                player_roster=request.get("playerRoster"),
                opponent_roster=request.get("opponentRoster"),
                weather=request.get("weather", "none"),
                field=request.get("field", "none"),
                player_reflect=request.get("playerReflect", False),
                player_light_screen=request.get("playerLightScreen", False),
                opponent_reflect=request.get("opponentReflect", False),
                opponent_light_screen=request.get("opponentLightScreen", False),
            )
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            status = 200
        except ImportError:
            body = json.dumps({"error": "映像認識にはOpenCVが必要です。pip install -e . を実行してください"}, ensure_ascii=False).encode("utf-8")
            status = 400
        except (ValueError, TypeError, RuntimeError, json.JSONDecodeError) as exc:
            body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
            status = 400
        self._send_json(status, body)

    def _send_json(self, status: int, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def main(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True):
    server = ThreadingHTTPServer((host, port), AppHandler)
    url = f"http://{host}:{port}"
    print(f"Champions Damage Desk: {url}")
    if open_browser:
        threading.Timer(.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
