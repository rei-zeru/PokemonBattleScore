import json

from champions_calc.party_store import PartyStore


def test_party_store_persists_and_overwrites_by_name(tmp_path):
    path = tmp_path / "parties.json"
    store = PartyStore(path)
    party = {"name": "テストPT", "pokemon": [{"rosterKey": str(i)} for i in range(6)]}
    store.save(party)
    assert PartyStore(path).load() == [party]
    party["pokemon"][0]["rosterKey"] = "changed"
    store.save(party)
    assert len(json.loads(path.read_text(encoding="utf-8"))) == 1
    assert store.load()[0]["pokemon"][0]["rosterKey"] == "changed"


def test_party_store_delete_is_persistent(tmp_path):
    store = PartyStore(tmp_path / "parties.json")
    store.save({"name": "削除対象", "pokemon": [{} for _ in range(6)]})
    store.delete("削除対象")
    assert store.load() == []
