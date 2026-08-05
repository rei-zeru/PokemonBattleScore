from __future__ import annotations

from dataclasses import dataclass
from math import floor

from .models import Move, PokemonBuild


TYPE_CHART: dict[str, dict[str, float]] = {
    "Normal": {"Rock": .5, "Ghost": 0, "Steel": .5},
    "Fire": {"Fire": .5, "Water": .5, "Grass": 2, "Ice": 2, "Bug": 2, "Rock": .5, "Dragon": .5, "Steel": 2},
    "Water": {"Fire": 2, "Water": .5, "Grass": .5, "Ground": 2, "Rock": 2, "Dragon": .5},
    "Electric": {"Water": 2, "Electric": .5, "Grass": .5, "Ground": 0, "Flying": 2, "Dragon": .5},
    "Grass": {"Fire": .5, "Water": 2, "Grass": .5, "Poison": .5, "Ground": 2, "Flying": .5, "Bug": .5, "Rock": 2, "Dragon": .5, "Steel": .5},
    "Ice": {"Fire": .5, "Water": .5, "Grass": 2, "Ice": .5, "Ground": 2, "Flying": 2, "Dragon": 2, "Steel": .5},
    "Fighting": {"Normal": 2, "Ice": 2, "Poison": .5, "Flying": .5, "Psychic": .5, "Bug": .5, "Rock": 2, "Ghost": 0, "Dark": 2, "Steel": 2, "Fairy": .5},
    "Poison": {"Grass": 2, "Poison": .5, "Ground": .5, "Rock": .5, "Ghost": .5, "Steel": 0, "Fairy": 2},
    "Ground": {"Fire": 2, "Electric": 2, "Grass": .5, "Poison": 2, "Flying": 0, "Bug": .5, "Rock": 2, "Steel": 2},
    "Flying": {"Electric": .5, "Grass": 2, "Fighting": 2, "Bug": 2, "Rock": .5, "Steel": .5},
    "Psychic": {"Fighting": 2, "Poison": 2, "Psychic": .5, "Dark": 0, "Steel": .5},
    "Bug": {"Fire": .5, "Grass": 2, "Fighting": .5, "Poison": .5, "Flying": .5, "Psychic": 2, "Ghost": .5, "Dark": 2, "Steel": .5, "Fairy": .5},
    "Rock": {"Fire": 2, "Ice": 2, "Fighting": .5, "Ground": .5, "Flying": 2, "Bug": 2, "Steel": .5},
    "Ghost": {"Normal": 0, "Psychic": 2, "Ghost": 2, "Dark": .5},
    "Dragon": {"Dragon": 2, "Steel": .5, "Fairy": 0},
    "Dark": {"Fighting": .5, "Psychic": 2, "Ghost": 2, "Dark": .5, "Fairy": .5},
    "Steel": {"Fire": .5, "Water": .5, "Electric": .5, "Ice": 2, "Rock": 2, "Steel": .5, "Fairy": 2},
    "Fairy": {"Fire": .5, "Fighting": 2, "Poison": .5, "Dragon": 2, "Dark": 2, "Steel": .5},
}


@dataclass(frozen=True)
class DamageResult:
    low: int
    high: int
    low_percent: float
    high_percent: float
    effectiveness: float

    @property
    def label(self) -> str:
        return f"{self.low}–{self.high} ({self.low_percent:.1f}–{self.high_percent:.1f}%)"


def effectiveness(move_type: str, defender_types: tuple[str, ...]) -> float:
    result = 1.0
    for defender_type in defender_types:
        result *= TYPE_CHART.get(move_type, {}).get(defender_type, 1.0)
    return result


FIXED_POINT = 4096
SKIN_ABILITIES = {
    "Pixilate": "Fairy", "Aerilate": "Flying", "Refrigerate": "Ice",
    "Galvanize": "Electric", "Dragonize": "Dragon",
}


def effective_move_type(attacker: PokemonBuild, move: Move) -> str:
    """Return the move type after Normalize / -ate style ability conversion."""
    if attacker.ability == "Normalize":
        return "Normal"
    if move.move_type == "Normal" and attacker.ability in SKIN_ABILITIES:
        return SKIN_ABILITIES[attacker.ability]
    return move.move_type


def round_half_down(numerator: int, denominator: int = FIXED_POINT) -> int:
    """Round to nearest integer, with an exact .5 rounded down (五捨五超入)."""
    return (numerator + denominator // 2 - 1) // denominator


def chain_modifier(current: int, modifier: int) -> int:
    """Apply one 4096-based modifier using the formula's intermediate rounding."""
    return round_half_down(current * modifier)


def _final_attack(attacker: PokemonBuild, physical: bool, attack_stat: str | None = None) -> int:
    attack = attacker.battle_stat(attack_stat or ("atk" if physical else "spa"))
    modifier = FIXED_POINT
    uses_attack = attack_stat in (None, "atk")
    if physical and uses_attack and attacker.ability in {"Huge Power", "Pure Power"}:
        modifier = chain_modifier(modifier, 8192)
    if physical and uses_attack and attacker.item == "Choice Band":
        modifier = chain_modifier(modifier, 6144)
    if not physical and attacker.item == "Choice Specs":
        modifier = chain_modifier(modifier, 6144)
    if physical and attacker.item == "Muscle Band":
        modifier = chain_modifier(modifier, 4506)
    if not physical and attacker.item == "Wise Glasses":
        modifier = chain_modifier(modifier, 4506)
    return max(1, round_half_down(attack * modifier))


def _final_defense(defender: PokemonBuild, physical: bool, weather: str = "none") -> int:
    defense = defender.battle_stat("def" if physical else "spd")
    modifier = FIXED_POINT
    if not physical and defender.item == "Assault Vest":
        modifier = chain_modifier(modifier, 6144)
    if physical and weather == "snow" and "Ice" in defender.species.types:
        modifier = chain_modifier(modifier, 6144)
    if not physical and weather == "sandstorm" and "Rock" in defender.species.types:
        modifier = chain_modifier(modifier, 6144)
    return max(1, round_half_down(defense * modifier))


def _single_hit_damage(
    level: int,
    power: int,
    attack: int,
    defense: int,
    random_percent: int,
    *,
    stab_modifier: int,
    type_modifier: float,
    critical: bool = False,
    final_modifier: int = FIXED_POINT,
) -> int:
    if type_modifier == 0:
        return 0
    damage = floor((floor(level * 2 / 5) + 2) * power * attack / defense)
    damage = floor(damage / 50) + 2
    if critical:
        damage = round_half_down(damage * 6144)
    damage = floor(damage * random_percent / 100)
    damage = round_half_down(damage * stab_modifier)
    damage = floor(damage * type_modifier)
    damage = round_half_down(damage * final_modifier)
    return max(1, damage)


def calculate(
    attacker: PokemonBuild,
    defender: PokemonBuild,
    move: Move,
    *,
    weather: str = "none",
    field: str = "none",
    reflect: bool = False,
    light_screen: bool = False,
) -> DamageResult:
    if move.power <= 0 or move.category.lower() == "status":
        return DamageResult(0, 0, 0, 0, 1)
    physical = move.category.lower() == "physical"
    power = move.power
    if attacker.ability in {"Technician", "ja:テクニシャン"} and power <= 60:
        power = floor(power * 1.5)
    weather_abilities = {
        "Drought": "sun", "ja:ひでり": "sun", "Drizzle": "rain", "ja:あめふらし": "rain",
        "Sand Stream": "sandstorm", "ja:すなおこし": "sandstorm",
        "Snow Warning": "snow", "ja:ゆきふらし": "snow",
    }
    effective_weather = weather_abilities.get(attacker.ability) or weather_abilities.get(defender.ability) or weather
    if attacker.ability in {"Cloud Nine", "ja:ノーてんき", "Air Lock"} or defender.ability in {"Cloud Nine", "ja:ノーてんき", "Air Lock"}:
        effective_weather = "none"
    attack = _final_attack(attacker, physical, move.attack_stat)
    if not physical and attacker.ability in {"Solar Power", "ja:サンパワー"} and effective_weather == "sun":
        attack = floor(attack * 1.5)
    defense = _final_defense(defender, physical, effective_weather)
    move_type = effective_move_type(attacker, move)
    if move_type in attacker.species.types:
        stab_modifier = 8192 if attacker.ability in {"Adaptability", "ja:てきおうりょく"} else 6144
    else:
        stab_modifier = 4096
    type_mod = effectiveness(move_type, defender.species.types)
    final_modifier = 2048 if defender.ability == "Multiscale" and defender.hp_percent == 100 else 4096
    if attacker.item == "Life Orb":
        final_modifier = chain_modifier(final_modifier, 5325)
    if attacker.item == "Expert Belt" and type_mod > 1:
        final_modifier = chain_modifier(final_modifier, 4915)
    type_items = {
        "Normal": "Silk Scarf", "Fire": "Charcoal", "Water": "Mystic Water",
        "Electric": "Magnet", "Grass": "Miracle Seed", "Ice": "Never-Melt Ice",
        "Fighting": "Black Belt", "Poison": "Poison Barb", "Ground": "Soft Sand",
        "Flying": "Sharp Beak", "Psychic": "Twisted Spoon", "Bug": "Silver Powder",
        "Rock": "Hard Stone", "Ghost": "Spell Tag", "Dragon": "Dragon Fang",
        "Dark": "Black Glasses", "Steel": "Metal Coat", "Fairy": "Fairy Feather",
    }
    if attacker.item == type_items.get(move_type):
        final_modifier = chain_modifier(final_modifier, 4915)
    if attacker.ability in SKIN_ABILITIES and move.move_type == "Normal":
        final_modifier = chain_modifier(final_modifier, 4915)
    low_hp_type_abilities = {
        "Blaze": "Fire", "ja:もうか": "Fire", "Torrent": "Water", "ja:げきりゅう": "Water",
        "Overgrow": "Grass", "ja:しんりょく": "Grass", "Swarm": "Bug", "ja:むしのしらせ": "Bug",
    }
    if attacker.hp_percent <= 33 and low_hp_type_abilities.get(attacker.ability) == move_type:
        final_modifier = chain_modifier(final_modifier, 6144)
    if attacker.ability in {"Water Bubble", "ja:すいほう"} and move_type == "Water":
        final_modifier = chain_modifier(final_modifier, 8192)
    if defender.ability in {"Thick Fat", "ja:あついしぼう"} and move_type in {"Fire", "Ice"}:
        final_modifier = chain_modifier(final_modifier, 2048)
    if defender.ability in {"Heatproof", "ja:たいねつ"} and move_type == "Fire":
        final_modifier = chain_modifier(final_modifier, 2048)
    if defender.ability in {"Filter", "ja:フィルター", "Solid Rock", "ja:ハードロック"} and type_mod > 1:
        final_modifier = chain_modifier(final_modifier, 3072)
    if getattr(move, "critical", False) and attacker.ability in {"Sniper", "ja:スナイパー"}:
        final_modifier = chain_modifier(final_modifier, 6144)
    if attacker.ability in {"Fairy Aura", "ja:フェアリーオーラ"} and move_type == "Fairy":
        final_modifier = chain_modifier(final_modifier, 5448)
    if attacker.ability in {"Sand Force", "ja:すなのちから"} and effective_weather == "sandstorm" and move_type in {"Rock", "Ground", "Steel"}:
        final_modifier = chain_modifier(final_modifier, 5325)
    grounded_attacker = "Flying" not in attacker.species.types
    grounded_defender = "Flying" not in defender.species.types
    if (field == "electric" or attacker.ability == "Electric Surge") and move_type == "Electric" and grounded_attacker:
        final_modifier = chain_modifier(final_modifier, 5325)
    if field == "grassy" and move_type == "Grass" and grounded_attacker:
        final_modifier = chain_modifier(final_modifier, 5325)
    if field == "psychic" and move_type == "Psychic" and grounded_attacker:
        final_modifier = chain_modifier(final_modifier, 5325)
    if field == "misty" and move_type == "Dragon" and grounded_defender:
        final_modifier = chain_modifier(final_modifier, 2048)
    if effective_weather == "sun":
        if move_type == "Fire":
            final_modifier = chain_modifier(final_modifier, 6144)
        elif move_type == "Water":
            final_modifier = chain_modifier(final_modifier, 2048)
    elif effective_weather == "rain":
        if move_type == "Water":
            final_modifier = chain_modifier(final_modifier, 6144)
        elif move_type == "Fire":
            final_modifier = chain_modifier(final_modifier, 2048)
    if not getattr(move, "critical", False):
        if physical and reflect:
            final_modifier = chain_modifier(final_modifier, 2048)
        if not physical and light_screen:
            final_modifier = chain_modifier(final_modifier, 2048)
    hits = max(1, getattr(move, "hits", 1))
    critical = getattr(move, "critical", False)
    low = _single_hit_damage(
        attacker.level, power, attack, defense, 85,
        stab_modifier=stab_modifier, type_modifier=type_mod,
        critical=critical, final_modifier=final_modifier,
    ) * hits
    high = _single_hit_damage(
        attacker.level, power, attack, defense, 100,
        stab_modifier=stab_modifier, type_modifier=type_mod,
        critical=critical, final_modifier=final_modifier,
    ) * hits
    hp = defender.stat("hp")
    return DamageResult(low, high, low * 100 / hp, high * 100 / hp, type_mod)
