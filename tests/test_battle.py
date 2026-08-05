from champions_calc.battle import BattleState
from champions_calc.models import OpponentSlot, RosterState
from champions_calc.repository import DataRepository


def test_seen_pokemon_moves_previous_active_to_bench():
    repo = DataRepository()
    state = BattleState(opponent=[OpponentSlot(repo.build("Gardevoir")), OpponentSlot(repo.build("Dondozo"))])
    assert state.mark_seen("Gardevoir")
    assert state.mark_seen("Dondozo")
    assert state.opponent[0].state == RosterState.BENCH
    assert state.opponent[1].state == RosterState.ACTIVE

