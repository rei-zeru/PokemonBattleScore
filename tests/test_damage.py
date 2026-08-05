from champions_calc.damage import (
    _single_hit_damage,
    calculate,
    effectiveness,
    round_half_down,
    effective_move_type,
)
from champions_calc.models import Move, PokemonBuild, Species
from champions_calc.repository import DataRepository


def test_type_chart_combines_dual_types():
    assert effectiveness("Ice", ("Dragon", "Flying")) == 4
    assert effectiveness("Ground", ("Electric", "Flying")) == 0


def test_damage_range_is_ordered_and_percent_based():
    repo = DataRepository()
    attacker = repo.build("Dragonite")
    defender = repo.build("Dondozo")
    result = calculate(attacker, defender, repo.moves["Earthquake"])
    assert 0 < result.low <= result.high
    assert result.low_percent < result.high_percent


def test_status_move_deals_no_damage():
    repo = DataRepository()
    build = repo.build("Mega Mawile")
    assert calculate(build, build, repo.moves["Swords Dance"]).high == 0


def test_wiki_reference_example_is_37_to_44():
    low = _single_hit_damage(
        50, 100, 182, 189, 85,
        stab_modifier=4096, type_modifier=1,
    )
    high = _single_hit_damage(
        50, 100, 182, 189, 100,
        stab_modifier=4096, type_modifier=1,
    )
    assert (low, high) == (37, 44)


def test_fixed_point_rounding_uses_round_half_down():
    assert round_half_down(2048) == 0
    assert round_half_down(2049) == 1


def test_registered_ability_and_item_modifiers_affect_damage():
    repo = DataRepository()
    mawile = repo.build("Mega Mawile")
    dondozo = repo.build("Dondozo")
    with_huge_power = calculate(mawile, dondozo, repo.moves["Play Rough"])
    mawile.ability = ""
    without_huge_power = calculate(mawile, dondozo, repo.moves["Play Rough"])
    assert with_huge_power.high > without_huge_power.high


def test_life_orb_and_expert_belt_modify_damage():
    repo = DataRepository()
    attacker = repo.build("Dragonite")
    defender = repo.build("Dondozo")
    move = repo.moves["Thunder Punch"]
    attacker.item = ""
    plain = calculate(attacker, defender, move)
    attacker.item = "Life Orb"
    life_orb = calculate(attacker, defender, move)
    attacker.item = "Expert Belt"
    expert_belt = calculate(attacker, defender, move)
    assert life_orb.high > expert_belt.high > plain.high


def test_level_50_stats_include_level_scaling():
    repo = DataRepository()
    raichu = repo.build("Mega Raichu X")
    assert raichu.stat("hp") == 137
    assert raichu.stat("atk") == 187
    assert raichu.stat("spa") == 99
    assert raichu.stat("spe") == 178


def test_champions_stat_points_are_added_before_nature_modifier():
    species = Species("Test", ("Normal",), {"hp": 80, "atk": 100, "def": 100, "spa": 100, "spd": 100, "spe": 100})
    build = PokemonBuild(species=species, nature="adamant", sp={"atk": 5}, level=50, iv={"atk": 31})
    # floor((floor((100*2 + 31) * 50/100) + 5 + 5) * 1.1) = 137
    assert build.stat("atk") == 137


def test_battle_stat_applies_positive_and_negative_stages():
    species = Species("Test", ("Normal",), {"hp": 80, "atk": 100, "def": 100, "spa": 100, "spd": 100, "spe": 100})
    build = PokemonBuild(species=species, nature="neutral")
    build.set_stat_stages({"atk": 2, "def": -2})
    assert build.battle_stat("atk") == build.stat("atk") * 2
    assert build.battle_stat("def") == build.stat("def") // 2


def test_per_stat_point_limit_is_enforced_but_total_is_unrestricted():
    species = Species("Test", ("Normal",), {key: 100 for key in ("hp", "atk", "def", "spa", "spd", "spe")})
    try:
        PokemonBuild(species=species, sp={"hp": 33})
    except ValueError:
        pass
    else:
        raise AssertionError("33 points in one stat must be rejected")
    build = PokemonBuild(species=species, sp={"hp": 32, "atk": 32, "def": 3})
    assert sum(build.sp.values()) == 67


def test_all_non_neutral_natures_apply_their_up_and_down_stats():
    species = Species("Test", ("Normal",), {key: 100 for key in ("hp", "atk", "def", "spa", "spd", "spe")})
    quiet = PokemonBuild(species=species, nature="quiet")
    neutral = PokemonBuild(species=species, nature="hardy")
    assert quiet.stat("spa") > neutral.stat("spa")
    assert quiet.stat("spe") < neutral.stat("spe")


def test_skin_abilities_convert_normal_moves_and_boost_power():
    species = Species("Skin User", ("Fairy",), {key: 100 for key in ("hp", "atk", "def", "spa", "spd", "spe")})
    target_species = Species("Target", ("Dragon",), {key: 100 for key in ("hp", "atk", "def", "spa", "spd", "spe")})
    move = Move("Test Voice", "Normal", "special", 90)
    attacker = PokemonBuild(species=species, nature="hardy", ability="Pixilate")
    target = PokemonBuild(species=target_species, nature="hardy")
    converted = calculate(attacker, target, move)
    attacker.ability = ""
    plain = calculate(attacker, target, move)
    assert effective_move_type(PokemonBuild(species=species, ability="Pixilate"), move) == "Fairy"
    assert converted.effectiveness == 2
    assert converted.high > plain.high


def test_technician_boosts_moves_with_power_60_or_less_only():
    species = Species("Technician User", ("Normal",), {key: 100 for key in ("hp", "atk", "def", "spa", "spd", "spe")})
    target = PokemonBuild(Species("Target", ("Normal",), {key: 100 for key in ("hp", "atk", "def", "spa", "spd", "spe")}))
    attacker = PokemonBuild(species, ability="ja:テクニシャン")
    weak = Move("Weak", "Normal", "physical", 60)
    strong = Move("Strong", "Normal", "physical", 61)
    boosted_weak = calculate(attacker, target, weak)
    boosted_strong = calculate(attacker, target, strong)
    attacker.ability = ""
    assert boosted_weak.high > calculate(attacker, target, weak).high
    assert boosted_strong.high == calculate(attacker, target, strong).high


def test_weather_field_and_screens_modify_damage():
    repo = DataRepository()
    charizard = repo.build("Charizard")
    dondozo = repo.build("Dondozo")
    fire = repo.moves["Flamethrower"]
    water = repo.moves["Wave Crash"]
    plain_fire = calculate(charizard, dondozo, fire)
    assert calculate(charizard, dondozo, fire, weather="sun").high > plain_fire.high
    assert calculate(charizard, dondozo, fire, weather="rain").high < plain_fire.high
    plain_water = calculate(dondozo, charizard, water)
    assert calculate(dondozo, charizard, water, weather="rain").high > plain_water.high
    psychic_user = repo.build("Gardevoir")
    psychic = repo.moves["Psychic"]
    assert calculate(psychic_user, dondozo, psychic, field="psychic").high > calculate(psychic_user, dondozo, psychic).high
    assert calculate(charizard, dondozo, fire, light_screen=True).high < plain_fire.high
    assert calculate(dondozo, charizard, water, reflect=True).high < plain_water.high
