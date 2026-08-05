from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path

from .models import Move, PokemonBuild, Species


class DataRepository:
    def __init__(self, data_dir: Path | None = None):
        root = data_dir or Path(str(files("champions_calc").joinpath("data")))
        with (root / "species.json").open(encoding="utf-8") as fh:
            species_document = json.load(fh)
        if isinstance(species_document, dict):
            raw_species = species_document.get("pokemon", [])
            self.species_catalog_metadata = {
                key: value for key, value in species_document.items() if key != "pokemon"
            }
        else:  # Backward compatibility with the MVP's original list-only file.
            raw_species = species_document
            self.species_catalog_metadata = {}
        with (root / "moves.json").open(encoding="utf-8") as fh:
            raw_moves = json.load(fh)
        with (root / "meta_sets.json").open(encoding="utf-8") as fh:
            self.meta_sets = json.load(fh)
        usage_path = root / "usage_defaults.json"
        self.usage_defaults = json.loads(usage_path.read_text(encoding="utf-8")) if usage_path.exists() else {}
        form_data_path = root / "form_data.json"
        self.form_data = {}
        if form_data_path.exists():
            with form_data_path.open(encoding="utf-8") as fh:
                self.form_data = json.load(fh)
        regulation_path = root / "regulation_mb.json"
        self.regulation_metadata = {}
        self.regulation_catalog = []
        self.regulation_forms = {}
        if regulation_path.exists():
            with regulation_path.open(encoding="utf-8") as fh:
                regulation_document = json.load(fh)
            self.regulation_metadata = {
                key: value for key, value in regulation_document.items() if key != "pokemon"
            }
            self._raw_regulation_rows = regulation_document.get("pokemon", [])
        else:
            self._raw_regulation_rows = []
        with (root / "learnsets.json").open(encoding="utf-8") as fh:
            learnset_document = json.load(fh)
        if "pokemon" in learnset_document:
            self.learnset_metadata = {
                key: value for key, value in learnset_document.items() if key != "pokemon"
            }
            raw_learnsets = learnset_document["pokemon"]
            self.learnset_entries = {
                species: value.get("moves", []) for species, value in raw_learnsets.items()
            }
            self.learnset_sources = {
                species: {key: value.get(key) for key in ("source_url", "retrieved_at", "note")}
                for species, value in raw_learnsets.items()
            }
            self.learnsets = {
                species: [entry["move"] for entry in entries]
                for species, entries in self.learnset_entries.items()
            }
        else:
            self.learnset_metadata = {}
            self.learnset_sources = {}
            self.learnsets = learnset_document
            self.learnset_entries = {
                species: [{"move": move, "status": "verified"} for move in moves]
                for species, moves in self.learnsets.items()
            }
        self.species_metadata = {}
        self.species = {}
        for row in raw_species:
            self._validate_species_row(row)
            self.species[row["name"]] = Species(
                row["name"], tuple(row["types"]), row["base_stats"]
            )
            self.species_metadata[row["name"]] = {
                "id": row.get("id", row["name"]),
                "name_ja": row.get("name_ja", row["name"]),
                "national_dex": row.get("national_dex"),
                "form": row.get("form", "base"),
                "source": row["source"],
                "secondary_source": row.get("secondary_source"),
                "verified_at": row["verified_at"],
            }
        self._load_regulation_species()
        self.moves = {row["name"]: Move(**row) for row in raw_moves}
        for species_name, move_names in self.learnsets.items():
            missing_moves = set(move_names) - set(self.moves)
            if missing_moves:
                raise ValueError(f"{species_name}: unknown learnset moves {sorted(missing_moves)}")

    def _load_regulation_species(self) -> None:
        type_map = {
            "ノーマル": "Normal", "ほのお": "Fire", "みず": "Water", "でんき": "Electric",
            "くさ": "Grass", "こおり": "Ice", "かくとう": "Fighting", "どく": "Poison",
            "じめん": "Ground", "ひこう": "Flying", "エスパー": "Psychic", "むし": "Bug",
            "いわ": "Rock", "ゴースト": "Ghost", "ドラゴン": "Dragon", "あく": "Dark",
            "はがね": "Steel", "フェアリー": "Fairy",
        }
        existing_by_ja = {
            metadata["name_ja"]: name for name, metadata in self.species_metadata.items()
        }
        family_aliases = {
            "クチート": "Mega Mawile", "ライチュウ": "Mega Raichu X",
            "ライチュウ（RFあり）": "Mega Raichu X",
        }
        dex_aliases = {
            "0303": "Mega Mawile", "0681": "Aegislash",
        }
        row_keys = []
        for index, row in enumerate(self._raw_regulation_rows):
            key = existing_by_ja.get(row["name_ja"])
            if key is None:
                key = f"mb:{row['dex']}:{index}"
                self.species[key] = Species(
                    key, tuple(type_map[t] for t in row["types_ja"]), row["base_stats"]
                )
                self.species_metadata[key] = {
                    "id": key, "name_ja": row["name_ja"],
                    "national_dex": int(row["dex"]),
                    "form": "mega" if row["is_mega"] else "base",
                    "source": self.regulation_metadata.get("data_source", ""),
                    "secondary_source": self.regulation_metadata.get("official_source"),
                    "verified_at": self.regulation_metadata.get("retrieved_at", ""),
                }
            row_keys.append(key)
        for row, key in zip(self._raw_regulation_rows, row_keys, strict=True):
            if row["is_mega"]:
                continue
            family_key = dex_aliases.get(row["dex"], family_aliases.get(row["name_ja"], key))
            self.regulation_catalog.append({
                "key": family_key, "name": row["name_ja"], "dex": row["dex"],
                "introduced": row["introduced"],
            })
            def regional_mode(name: str) -> str:
                if name.startswith("A"):
                    return "a"
                if name.startswith("G"):
                    return "g"
                if name.startswith("H"):
                    return "h"
                return "off"

            sibling_rows = [
                (other, other_key)
                for other, other_key in zip(self._raw_regulation_rows, row_keys, strict=True)
                if not other["is_mega"] and other["dex"] == row["dex"]
            ]
            forms = [
                {
                    "key": sibling_key, "name": sibling["name_ja"],
                    "mode": regional_mode(sibling["name_ja"]),
                    "ability": self.form_data.get(sibling_key, {}).get("ability", ""),
                }
                for sibling, sibling_key in sibling_rows
            ]
            mega_rows = [
                (other, other_key)
                for other, other_key in zip(self._raw_regulation_rows, row_keys, strict=True)
                if other["is_mega"] and other["dex"] == row["dex"]
            ]
            for mega, mega_key in mega_rows:
                suffix = "x" if mega["name_ja"].endswith("X") else "y" if mega["name_ja"].endswith("Y") else "mega"
                forms.append({
                    "key": mega_key, "name": mega["name_ja"], "mode": suffix,
                    "ability": self.form_data.get(mega_key, {}).get("ability", ""),
                })
            self.regulation_forms[family_key] = forms

    def move_options(self, species_name: str, *, attacks_only: bool = False) -> list[dict]:
        """Return display metadata while keeping move legality checks key-based."""
        entries = [dict(entry) for entry in self.learnset_entries.get(species_name, [])]
        if attacks_only:
            entries = [entry for entry in entries if self.moves[entry["move"]].category != "status"]
        return entries

    @staticmethod
    def _validate_species_row(row: dict) -> None:
        required_stats = {"hp", "atk", "def", "spa", "spd", "spe"}
        missing = required_stats - set(row.get("base_stats", {}))
        if missing:
            raise ValueError(f"{row.get('name', 'unknown')}: missing base stats {sorted(missing)}")
        if not row.get("source") or not row.get("verified_at"):
            raise ValueError(f"{row.get('name', 'unknown')}: source and verified_at are required")
        if any(not isinstance(value, int) or not 1 <= value <= 255 for value in row["base_stats"].values()):
            raise ValueError(f"{row.get('name', 'unknown')}: invalid base stat value")
        if not row.get("name") or not row.get("types"):
            raise ValueError("name and types are required")

    def build(self, name: str, *, meta: bool = True) -> PokemonBuild:
        species = self.species[name]
        preset = (self.usage_defaults.get(name) or self.meta_sets.get(name, {})) if meta else {}
        if meta and not preset:
            stats = species.base_stats
            physical = stats["atk"] >= stats["spa"]
            offense = "atk" if physical else "spa"
            offense_value = stats[offense]
            defense = "def" if stats["def"] >= stats["spd"] else "spd"
            defensive = stats[defense] >= offense_value * 1.25 and stats["spe"] < 80
            if defensive:
                nature = "impish" if defense == "def" else "careful"
                points = {"hp": 32, defense: 32, "spd" if defense == "def" else "def": 2}
                item = "Assault Vest"
            else:
                fast = stats["spe"] >= 80
                second = "spe" if fast else "hp"
                nature = ("jolly" if physical else "timid") if fast else ("adamant" if physical else "modest")
                points = {offense: 32, second: 32, "spd": 2}
                item = "Life Orb"
            preset = {"nature": nature, "sp": points, "item": item}
        moves = [self.moves[n] for n in preset.get("moves", []) if n in self.moves]
        return PokemonBuild(
            species=species, moves=moves, nature=preset.get("nature", "hardy"),
            sp=preset.get("sp", {}), item=preset.get("item", ""),
            ability=preset.get("ability", self.form_data.get(name, {}).get("ability", "")),
        )

    def apply_default_preset(self, build: PokemonBuild, name: str) -> None:
        """Apply usage data for a selected form, with legacy/default fallback."""
        preset = self.usage_defaults.get(name) or self.meta_sets.get(name, {})
        if not preset:
            generated = self.build(name)
            build.nature, build.sp, build.item, build.ability = generated.nature, generated.sp, generated.item, generated.ability
            return
        build.nature = preset.get("nature", build.nature)
        build.sp = dict(preset.get("sp", build.sp))
        build.item = preset.get("item", build.item)
        build.ability = preset.get("ability", build.ability)
        build.moves = [self.moves[key] for key in preset.get("moves", []) if key in self.moves]

    def select_moves(
        self, build: PokemonBuild, move_names: list[str], *, learnset_name: str | None = None
    ) -> None:
        legal = {
            entry["move"]
            for entry in self.move_options(
                learnset_name or build.species.name, attacks_only=True
            )
        }
        if len(move_names) > 4 or len(move_names) != len(set(move_names)) or any(name not in legal for name in move_names):
            raise ValueError(f"{build.species.name}が覚えない技が含まれています")
        build.moves = [self.moves[name] for name in move_names]
