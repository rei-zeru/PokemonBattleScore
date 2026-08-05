from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from math import floor


STATS = ("hp", "atk", "def", "spa", "spd", "spe")

NATURE_MODIFIERS = {
    "lonely": ("atk", "def"), "brave": ("atk", "spe"), "adamant": ("atk", "spa"),
    "naughty": ("atk", "spd"), "bold": ("def", "atk"), "relaxed": ("def", "spe"),
    "impish": ("def", "spa"), "lax": ("def", "spd"), "timid": ("spe", "atk"),
    "hasty": ("spe", "def"), "jolly": ("spe", "spa"), "naive": ("spe", "spd"),
    "modest": ("spa", "atk"), "mild": ("spa", "def"), "quiet": ("spa", "spe"),
    "rash": ("spa", "spd"), "calm": ("spd", "atk"), "gentle": ("spd", "def"),
    "sassy": ("spd", "spe"), "careful": ("spd", "spa"),
}


class RosterState(StrEnum):
    UNKNOWN = "未確認"
    SELECTED = "選出"
    ACTIVE = "場"
    BENCH = "控え"
    FAINTED = "ひんし"
    NOT_SELECTED = "未選出"


@dataclass(frozen=True)
class Move:
    name: str
    move_type: str
    category: str
    power: int
    hits: int = 1
    critical: bool = False
    attack_stat: str | None = None
    name_ja: str | None = None
    source_power: str | None = None
    accuracy: str | None = None
    pp: str | None = None


@dataclass(frozen=True)
class Species:
    name: str
    types: tuple[str, ...]
    base_stats: dict[str, int]


@dataclass
class PokemonBuild:
    species: Species
    moves: list[Move] = field(default_factory=list)
    nature: str = "neutral"
    sp: dict[str, int] = field(default_factory=dict)
    item: str = ""
    ability: str = ""
    level: int = 50
    iv: dict[str, int] = field(default_factory=dict)
    stat_stages: dict[str, int] = field(default_factory=dict)
    hp_percent: int = 100

    def __post_init__(self) -> None:
        self.validate_stat_points(self.sp)

    @staticmethod
    def validate_stat_points(points: dict[str, int]) -> None:
        if any(not isinstance(value, int) or not 0 <= value <= 32 for value in points.values()):
            raise ValueError("能力ポイントは各ステータス0～32で指定してください")

    def set_stat_points(self, points: dict[str, int]) -> None:
        normalized = {key: int(points.get(key, 0)) for key in STATS}
        self.validate_stat_points(normalized)
        self.sp = normalized

    def set_stat_stages(self, stages: dict[str, int]) -> None:
        normalized = {key: int(stages.get(key, 0)) for key in STATS if key != "hp"}
        if any(value < -6 or value > 6 for value in normalized.values()):
            raise ValueError("能力ランクは-6～+6で指定してください")
        self.stat_stages = normalized

    def battle_stat(self, key: str) -> int:
        """Return a non-HP stat after applying its current battle stage."""
        value = self.stat(key)
        stage = self.stat_stages.get(key, 0)
        if stage >= 0:
            return floor(value * (2 + stage) / 2)
        return floor(value * 2 / (2 - stage))

    def stat(self, key: str) -> int:
        """Calculate a stat and floor once, after all modifiers are applied."""
        base = self.species.base_stats[key]
        stat_point = self.sp.get(key, 0)
        individual = max(0, min(31, self.iv.get(key, 31)))
        scaled = floor((base * 2 + individual) * self.level / 100)
        if key == "hp":
            return scaled + 10 + self.level + stat_point
        raw = scaled + 5 + stat_point
        up_down = NATURE_MODIFIERS.get(self.nature.lower())
        if up_down and key == up_down[0]:
            return floor(raw * 1.1)
        if up_down and key == up_down[1]:
            return floor(raw * 0.9)
        return floor(raw)


@dataclass
class OpponentSlot:
    build: PokemonBuild
    state: RosterState = RosterState.UNKNOWN
