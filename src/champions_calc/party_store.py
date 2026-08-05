from __future__ import annotations

import json
from pathlib import Path


class PartyStore:
    def __init__(self, path: Path | None = None):
        project_data = Path(__file__).resolve().parents[2] / "data"
        self.path = path or project_data / "user_parties.json"

    def load(self) -> list[dict]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def save(self, party: dict) -> list[dict]:
        name = str(party.get("name", "")).strip()
        pokemon = party.get("pokemon")
        if not name or len(name) > 40:
            raise ValueError("PT名は1～40文字で入力してください")
        if not isinstance(pokemon, list) or len(pokemon) != 6:
            raise ValueError("パーティは6体登録してください")
        parties = [entry for entry in self.load() if entry.get("name") != name]
        parties.append({"name": name, "pokemon": pokemon})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(parties, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)
        return parties

    def delete(self, name: str) -> list[dict]:
        parties = [entry for entry in self.load() if entry.get("name") != name]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(parties, ensure_ascii=False, indent=2), encoding="utf-8")
        return parties
