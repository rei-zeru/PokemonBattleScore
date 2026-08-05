from __future__ import annotations

from dataclasses import dataclass, field

from .models import OpponentSlot, PokemonBuild, RosterState


@dataclass
class BattleState:
    player_team: list[PokemonBuild] = field(default_factory=list)
    opponent: list[OpponentSlot] = field(default_factory=list)
    player_active: int = 0

    def mark_seen(self, species_name: str) -> bool:
        found = False
        for slot in self.opponent:
            if slot.build.species.name == species_name:
                slot.state = RosterState.ACTIVE
                found = True
            elif slot.state == RosterState.ACTIVE:
                slot.state = RosterState.BENCH
        return found

    def finalize_selection(self) -> None:
        for slot in self.opponent:
            if slot.state == RosterState.UNKNOWN:
                slot.state = RosterState.NOT_SELECTED

