from champions_calc.web_server import build_payload
from champions_calc.repository import DataRepository


def test_web_payload_is_japanese_and_has_matrix_results():
    payload = build_payload(DataRepository())
    assert payload["player"][0]["name"] == "メガクチート"
    assert payload["opponent"][1]["name"] == "リザードン"
    assert payload["player"][0]["ability"] == "ちからもち"
    assert payload["player"][0]["item"] == "対応メガストーン"
    assert payload["player"][0]["nature"] == "いじっぱり"
    assert payload["player"][0]["stats"]["hp"] == {"value": 157, "point": 32, "stage": 0}
    assert payload["player"][0]["stats"]["atk"] == {"value": 172, "point": 32, "stage": 0}
    assert payload["player"][0]["stats"]["def"] == {"value": 147, "point": 2, "stage": 0}
    assert payload["player"][0]["moveOptions"][0]["type"]
    assert payload["player"][0]["moveOptions"][0]["typeName"]
    assert payload["player"][0]["statPointTotal"] == 66
    assert len(payload["moves"][0]["results"]) == len(payload["opponent"])
    assert len(payload["playerMoves"]) == len(payload["player"])
    assert [len(moves) for moves in payload["playerMoves"]] == [4, 4, 4, 4, 4, 4]
    assert len(payload["opponentMoves"]) == len(payload["opponent"])
    assert all(len(moves) == 4 for moves in payload["opponentMoves"])
    assert len(payload["opponentMoves"][0][0]["results"]) == len(payload["player"])
    assert payload["player"][0]["moveOptions"]


def test_verified_base_stats_are_loaded_for_mega_raichu_x():
    repo = DataRepository()
    raichu = repo.species["Mega Raichu X"]
    assert raichu.types == ("Electric",)
    assert raichu.base_stats == {"hp": 60, "atk": 135, "def": 95, "spa": 90, "spd": 95, "spe": 110}
    assert repo.species_metadata["Mega Raichu X"]["verified_at"] == "2026-07-19"


def test_manual_stat_points_recalculate_stats_and_damage():
    repo = DataRepository()
    original = build_payload(repo)
    player_points = [
        {key: stat["point"] for key, stat in pokemon["stats"].items()}
        for pokemon in original["player"]
    ]
    opponent_points = [
        {key: stat["point"] for key, stat in pokemon["stats"].items()}
        for pokemon in original["opponent"]
    ]
    player_points[0] = {"hp": 2, "atk": 32, "def": 32, "spa": 0, "spd": 0, "spe": 0}
    changed = build_payload(repo, player_points, opponent_points)
    assert changed["player"][0]["statPointTotal"] == 66
    assert changed["player"][0]["stats"]["hp"]["value"] < original["player"][0]["stats"]["hp"]["value"]
    assert changed["player"][0]["stats"]["def"]["value"] > original["player"][0]["stats"]["def"]["value"]


def test_hp_and_legal_move_overrides_are_applied():
    repo = DataRepository()
    original = build_payload(repo)
    player_hp = [45, 100, 100, 100, 100, 100]
    opponent_hp = [70, 100, 100, 100, 100, 100]
    player_moves = [pokemon["selectedMoves"] for pokemon in original["player"]]
    opponent_moves = [pokemon["selectedMoves"] for pokemon in original["opponent"]]
    player_moves[0] = ["Knock Off", "Ice Punch", "Stone Edge", "Thunder Punch"]
    changed = build_payload(
        repo,
        player_hp=player_hp,
        opponent_hp=opponent_hp,
        player_move_names=player_moves,
        opponent_move_names=opponent_moves,
    )
    assert changed["player"][0]["hpPercent"] == 45
    assert changed["opponent"][0]["hpPercent"] == 70
    assert [move["key"] for move in changed["playerMoves"][0]] == player_moves[0]


def test_imported_yakkun_learnset_is_verified_and_selectable():
    repo = DataRepository()
    original = build_payload(repo)
    mawile = original["player"][0]
    giga_impact = next(option for option in mawile["moveOptions"] if option["key"] == "ja:ギガインパクト")
    assert giga_impact["status"] == "verified"
    assert mawile["learnsetSource"]["source_url"] == "https://yakkun.com/ch/zukan/n303"

    player_moves = [pokemon["selectedMoves"] for pokemon in original["player"]]
    player_moves[0] = [
        "ja:ギガインパクト",
        *[move for move in player_moves[0] if move != "ja:ギガインパクト"][:3],
    ]
    changed = build_payload(repo, player_move_names=player_moves)
    assert changed["playerMoves"][0][0]["name"] == "ギガインパクト"
    assert changed["playerMoves"][0][0]["power"] == 150


def test_only_attacking_moves_are_suggested():
    repo = DataRepository()
    payload = build_payload(repo)
    for pokemon in payload["player"] + payload["opponent"]:
        assert pokemon["moveOptions"]
        assert all(repo.moves[option["key"]].category != "status" for option in pokemon["moveOptions"])
        assert all(repo.moves[name].category != "status" for name in pokemon["selectedMoves"])


def test_item_and_mega_form_overrides_recalculate_damage():
    repo = DataRepository()
    original = build_payload(repo)
    items = [pokemon["itemKey"] for pokemon in original["player"]]
    items[0] = "Life Orb"
    forms = [pokemon["form"] for pokemon in original["opponent"]]
    forms[0] = "Mega Raichu Y"
    changed = build_payload(repo, player_items=items, opponent_forms=forms)
    assert changed["player"][0]["item"] == "いのちのたま"
    assert changed["opponent"][0]["name"] == "メガライチュウY"
    assert changed["opponent"][0]["stats"]["spa"]["value"] > original["opponent"][0]["stats"]["spa"]["value"]
    assert changed["playerMoves"][0][0]["results"][0]["high"] > original["playerMoves"][0][0]["results"][0]["high"]


def test_nature_and_roster_slots_can_be_changed():
    repo = DataRepository()
    changed = build_payload(
        repo,
        player_roster=["Gardevoir", "Dragonite", "Charizard", "Aegislash", "Hydrapple", "Mega Mawile"],
        player_forms=["Mega Gardevoir", "Mega Dragonite", "Charizard", "Aegislash", "Hydrapple", "Mega Mawile"],
        player_natures=["modest", "quiet", "careful", "neutral", "impish", "adamant"],
    )
    assert [pokemon["rosterKey"] for pokemon in changed["player"]] == [
        "Gardevoir", "Dragonite", "Charizard", "Aegislash", "Hydrapple", "Mega Mawile"
    ]
    assert changed["player"][0]["name"] == "メガサーナイト"
    assert changed["player"][1]["name"] == "メガカイリュー"
    assert changed["player"][1]["nature"] == "れいせい"
    assert len(changed["player"][0]["natureOptions"]) == 21
    assert changed["player"][0]["natureOptions"][0] == {"key": "neutral", "name": "無補正"}


def test_neutral_natures_are_exposed_as_one_option():
    repo = DataRepository()
    payload = build_payload(repo, player_natures=["hardy", "serious", "quirky", "neutral", "docile", "bashful"])
    assert all(pokemon["natureKey"] == "neutral" for pokemon in payload["player"])
    assert all(pokemon["nature"] == "無補正" for pokemon in payload["player"])


def test_stat_point_total_over_66_is_allowed_and_reported():
    repo = DataRepository()
    points = [{"hp": 32, "atk": 32, "def": 32, "spa": 0, "spd": 0, "spe": 0}] * 6
    payload = build_payload(repo, player_points=points)
    assert payload["player"][0]["statPointTotal"] == 96


def test_stat_stages_are_returned_and_change_damage():
    repo = DataRepository()
    plain = build_payload(repo)
    stages = [{"atk": 2, "def": 0, "spa": 0, "spd": 0, "spe": 0}] + [
        {"atk": 0, "def": 0, "spa": 0, "spd": 0, "spe": 0}
    ] * 5
    boosted = build_payload(repo, player_stat_stages=stages)
    assert boosted["player"][0]["stats"]["atk"]["stage"] == 2
    assert boosted["moves"][0]["results"][0]["high"] > plain["moves"][0]["results"][0]["high"]


def test_mega_controls_exist_for_every_registered_species_with_a_mega_form():
    payload = build_payload(DataRepository())
    by_roster = {pokemon["rosterKey"]: pokemon for pokemon in payload["player"] + payload["opponent"]}
    for name in ("Mega Mawile", "Dragonite", "Mega Raichu X", "Gardevoir", "Charizard"):
        assert len(by_roster[name]["formOptions"]) >= 2


def test_regulation_mb_roster_candidates_are_loaded():
    payload = build_payload(DataRepository())
    eligible = [option for option in payload["rosterOptions"] if option["eligible"]]
    assert payload["regulation"]["regulation"] == "M-B"
    assert len(eligible) == 239
    assert len(eligible) == len(payload["rosterOptions"])
    assert all("M-B対象外" not in option["name"] for option in payload["rosterOptions"])
    assert any(option["name"] == "フシギバナ" for option in eligible)
    assert any(option["name"] == "サーフゴー" for option in eligible)


def test_every_mb_roster_candidate_has_an_offline_learnset():
    repo = DataRepository()
    assert len(repo.regulation_catalog) == 240
    assert all(option["key"] in repo.learnsets for option in repo.regulation_catalog)
    # メタモンは攻撃技を持たず「へんしん」のみ。それ以外は攻撃技候補がある。
    without_attacks = [
        option for option in repo.regulation_catalog
        if not repo.move_options(option["key"], attacks_only=True)
    ]
    assert len(without_attacks) == 1
    assert int(without_attacks[0]["dex"]) == 132


def test_all_mb_mega_forms_have_dedicated_images():
    repo = DataRepository()
    mega_keys = {
        form["key"]
        for forms in repo.regulation_forms.values()
        for form in forms
        if form["mode"] in {"mega", "x", "y"}
    }
    assert len(mega_keys) == 76
    assert all(repo.form_data[key]["icon"] for key in mega_keys)


def test_regional_forms_use_form_specific_images():
    repo = DataRepository()
    regional = {
        meta["name_ja"]: repo.form_data[key]["icon"]
        for key, meta in repo.species_metadata.items()
        if meta["name_ja"] in {"Aライチュウ", "Aキュウコン", "Hウインディ", "Gヤドラン"}
    }
    assert regional["Aライチュウ"].endswith("/n26a.png")
    assert regional["Aキュウコン"].endswith("/n38a.png")
    assert regional["Hウインディ"].endswith("/n59h.png")
    assert regional["Gヤドラン"].endswith("/n80g.png")


def test_regional_forms_can_be_switched_within_the_same_slot():
    repo = DataRepository()
    raichu = next(entry for entry in repo.regulation_catalog if entry["dex"] == "0026")
    modes = {form["mode"] for form in repo.regulation_forms[raichu["key"]]}
    assert {"off", "a"} <= modes
    samurott = next(entry for entry in repo.regulation_catalog if entry["dex"] == "0503")
    assert {"off", "h"} <= {form["mode"] for form in repo.regulation_forms[samurott["key"]]}


def test_regional_form_switch_refreshes_its_learnset_and_defaults():
    repo = DataRepository()
    original = build_payload(repo)
    roster = [pokemon["rosterKey"] for pokemon in original["player"]]
    roster[0] = "mb:0503:155"
    base = build_payload(repo, player_roster=roster)
    forms = [pokemon["form"] for pokemon in base["player"]]
    forms[0] = "mb:0503:275"
    hisui = build_payload(repo, player_roster=roster, player_forms=forms)
    assert hisui["player"][0]["name"] != base["player"][0]["name"]
    base_moves = {move["key"] for move in base["player"][0]["moveOptions"]}
    hisui_moves = {move["key"] for move in hisui["player"][0]["moveOptions"]}
    assert "Sucker Punch" in hisui_moves
    assert "Sucker Punch" not in base_moves


def test_protean_type_override_changes_current_types_and_damage():
    repo = DataRepository()
    original = build_payload(repo)
    abilities = [pokemon["abilityKey"] for pokemon in original["player"]]
    # UI表示とは独立に、APIの一時タイプ指定が計算へ渡ることを確認する。
    types = [None] * len(original["player"])
    types[0] = "Fire"
    changed = build_payload(repo, player_abilities=abilities, player_type_overrides=types)
    assert changed["player"][0]["types"] == [{"key": "fire", "name": "ほのお"}]
    assert changed["player"][0]["typeOverride"] == "Fire"


def test_matrix_ui_contains_remaining_hp_bars():
    from pathlib import Path

    app_js = Path(__file__).parents[1] / "src" / "champions_calc" / "web" / "app.js"
    source = app_js.read_text(encoding="utf-8")
    assert "matrixDamageCell" in source
    assert "matrix-hp-track" in source


def test_skin_converted_type_is_exposed_to_the_ui():
    repo = DataRepository()
    original = build_payload(repo)
    forms = [pokemon["form"] for pokemon in original["player"]]
    forms[2] = "Mega Gardevoir"
    moves = [pokemon["selectedMoves"] for pokemon in original["player"]]
    moves[2] = ["ja:ハイパーボイス", *[move for move in moves[2] if move != "ja:ハイパーボイス"][:3]]
    changed = build_payload(repo, player_forms=forms, player_move_names=moves)
    converted = changed["playerMoves"][2][0]
    assert converted["typeName"] == "フェアリー"
    assert converted["originalType"] == "normal"


def test_opponent_move_override_updates_incoming_damage():
    repo = DataRepository()
    original = build_payload(repo)
    moves = [pokemon["selectedMoves"] for pokemon in original["opponent"]]
    replacement = next(
        option["key"] for option in original["opponent"][0]["moveOptions"]
        if option["key"] not in moves[0]
    )
    moves[0] = [replacement, *moves[0][1:]]
    changed = build_payload(repo, opponent_move_names=moves)
    assert changed["opponentMoves"][0][0]["key"] == replacement
    assert changed["opponentMoves"][0][0]["results"] != original["opponentMoves"][0][0]["results"]


def test_battle_conditions_are_directional_and_exposed():
    repo = DataRepository()
    original = build_payload(repo)
    changed = build_payload(
        repo, weather="rain", field="electric",
        player_reflect=True, player_light_screen=True, opponent_light_screen=True,
    )
    assert changed["battle"] == {
        "weather": "rain", "field": "electric",
        "playerReflect": True, "playerLightScreen": True,
        "opponentReflect": False, "opponentLightScreen": True,
    }
    assert changed["opponentMoves"][0][0]["results"][0]["high"] < original["opponentMoves"][0][0]["results"][0]["high"]


def test_aegislash_blade_form_can_be_selected():
    repo = DataRepository()
    forms = [pokemon["form"] for pokemon in build_payload(repo)["opponent"]]
    forms[2] = "Aegislash-Blade"
    changed = build_payload(repo, opponent_forms=forms)
    aegislash = changed["opponent"][2]
    assert aegislash["name"] == "ギルガルド（ブレードフォルム）"
    assert aegislash["stats"]["atk"]["value"] > aegislash["stats"]["def"]["value"]
    assert {option["mode"] for option in aegislash["formOptions"]} == {"shield", "blade"}


def test_multiple_abilities_can_be_selected():
    repo = DataRepository()
    original = build_payload(repo)
    charizard = original["opponent"][1]
    assert {entry["name_ja"] for entry in charizard["abilityOptions"]} >= {"もうか", "サンパワー"}
    abilities = [pokemon["abilityKey"] for pokemon in original["opponent"]]
    abilities[1] = "ja:サンパワー"
    changed = build_payload(repo, opponent_abilities=abilities)
    assert changed["opponent"][1]["ability"] == "サンパワー"


def test_unknown_ability_for_form_is_rejected():
    repo = DataRepository()
    original = build_payload(repo)
    abilities = [pokemon["abilityKey"] for pokemon in original["opponent"]]
    abilities[1] = "Huge Power"
    try:
        build_payload(repo, opponent_abilities=abilities)
    except ValueError as error:
        assert "持たない特性" in str(error)
    else:
        raise AssertionError("候補外の特性が受理されました")


def test_x_and_y_forms_apply_their_own_usage_defaults():
    repo = DataRepository()
    original = build_payload(repo)
    forms = [pokemon["form"] for pokemon in original["opponent"]]
    forms[1] = "Mega Charizard X"
    mega_x = build_payload(repo, opponent_forms=forms)["opponent"][1]
    assert mega_x["abilityKey"] == "Tough Claws"
    assert repo.usage_defaults["Mega Charizard X"]["source_url"].endswith("/p6x")
    forms[1] = "Mega Charizard Y"
    mega_y = build_payload(repo, opponent_forms=forms)["opponent"][1]
    assert mega_y["abilityKey"] == "Drought"
    assert repo.usage_defaults["Mega Charizard Y"]["source_url"].endswith("/p6y")


def test_x_and_y_forms_use_aggregated_theory_moves_and_stat_points():
    repo = DataRepository()
    original = build_payload(repo)
    forms = [pokemon["form"] for pokemon in original["opponent"]]

    forms[1] = "Mega Charizard X"
    mega_x = build_payload(repo, opponent_forms=forms)["opponent"][1]
    assert mega_x["natureKey"] == "adamant"
    assert [mega_x["stats"][key]["point"] for key in ("hp", "atk", "def", "spa", "spd", "spe")] == [26, 16, 0, 0, 0, 24]
    assert mega_x["selectedMoves"] == ["ja:げきりん", "ja:ニトロチャージ", "Thunder Punch", "ja:フレアドライブ"]

    forms[1] = "Mega Charizard Y"
    mega_y = build_payload(repo, opponent_forms=forms)["opponent"][1]
    assert mega_y["natureKey"] == "modest"
    assert [mega_y["stats"][key]["point"] for key in ("hp", "atk", "def", "spa", "spd", "spe")] == [2, 0, 0, 32, 0, 32]
    assert mega_y["selectedMoves"] == ["ja:ソーラービーム", "ja:ニトロチャージ", "Flamethrower", "Dragon Pulse"]


def test_mega_raichu_x_and_y_use_separate_theory_defaults():
    repo = DataRepository()
    x = repo.usage_defaults["Mega Raichu X"]
    y = repo.usage_defaults["Mega Raichu Y"]
    assert (x["nature"], x["sp"], x["moves"]) == (
        "jolly", {"hp": 2, "atk": 32, "spe": 32},
        ["Volt Tackle", "ja:くさわけ", "Fake Out", "ja:ボルトチェンジ"],
    )
    assert (y["nature"], y["sp"], y["moves"]) == (
        "timid", {"hp": 2, "spa": 32, "spe": 32},
        ["ja:でんじほう", "Focus Blast", "ja:くさむすび", "ja:くさわけ"],
    )


def test_form_button_resets_manual_build_to_form_defaults():
    from pathlib import Path
    source = (Path(__file__).parents[1] / "src" / "champions_calc" / "web" / "app.js").read_text(encoding="utf-8")
    assert "pokemon.resetBuild=true" in source


def test_non_preset_roster_gets_the_usage_default_build():
    repo = DataRepository()
    original = build_payload(repo)
    roster = [pokemon["rosterKey"] for pokemon in original["opponent"]]
    roster[5] = next(entry["key"] for entry in original["rosterOptions"] if entry["name"] == "ブースター")
    changed = build_payload(repo, opponent_roster=roster)
    build = changed["opponent"][5]
    assert build["statPointTotal"] == 66
    assert build["itemKey"] == "Charcoal"
    assert build["natureKey"] == "adamant"
    assert build["abilityKey"]
