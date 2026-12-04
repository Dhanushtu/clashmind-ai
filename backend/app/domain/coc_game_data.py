"""Structured Clash of Clans game data registry powered by MIT clash-of-clans-data snapshot.

Source: https://github.com/chiefpansancolt/clash-of-clans-data (v0.19.1)
License: MIT (Copyright 2026 Christopher Pezza) — structured JSON only.
Supercell binary artwork paths are excluded per Fan Content Policy boundary.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_SNAPSHOT_PATH = Path(__file__).resolve().parent.parent / "data" / "coc_game_data_snapshot.json"

_UNIT_ALIASES: dict[str, str] = {
    "rage": "rage spell",
    "heal": "healing spell",
    "healing": "healing spell",
    "freeze": "freeze spell",
    "poison": "poison spell",
    "jump": "jump spell",
    "haste": "haste spell",
    "clone": "clone spell",
    "invis": "invisibility spell",
    "invisibility": "invisibility spell",
    "eq": "earthquake spell",
    "earthquake": "earthquake spell",
    "bat": "bat spell",
    "skeleton": "skeleton spell",
    "recall": "recall spell",
    "overgrowth": "overgrowth spell",
    "revive": "revive spell",
    "lightning": "lightning spell",
    "edrag": "electro dragon",
    "e drag": "electro dragon",
    "e-drag": "electro dragon",
    "pekka": "p.e.k.k.a",
    "lava": "lava hound",
    "hound": "lava hound",
    "loon": "balloon",
    "loons": "balloon",
    "super wb": "super wall breaker",
    "swb": "super wall breaker",
    "aq": "archer queen",
    "bk": "barbarian king",
    "gw": "grand warden",
    "rc": "royal champion",
    "blimp": "battle blimp",
    "ff": "flame flinger",
    "ll": "log launcher",
    "sb": "siege barracks",
    "ww": "wall wrecker",
    "ss": "stone slammer",
    "bd": "battle drill",
}


def _norm_key(name: str) -> str:
    low = " ".join(name.strip().lower().replace("_", " ").replace("-", " ").split())
    return _UNIT_ALIASES.get(low, low)


def _time_dict_to_hours(time_obj: dict[str, Any] | None) -> float | None:
    if not isinstance(time_obj, dict):
        return None
    days = float(time_obj.get("days", 0) or 0)
    hours = float(time_obj.get("hours", 0) or 0)
    minutes = float(time_obj.get("minutes", 0) or 0)
    seconds = float(time_obj.get("seconds", 0) or 0)
    return round(days * 24.0 + hours + minutes / 60.0 + seconds / 3600.0, 2)


class CocGameDataRegistry:
    """Read-only lookup and deterministic validation interface over versioned MIT game data."""

    def __init__(self, snapshot_path: Path | None = None) -> None:
        path = snapshot_path or _SNAPSHOT_PATH
        if not path.exists():
            raise FileNotFoundError(f"Game data snapshot missing at {path}")
        self._raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        self._metadata: dict[str, Any] = dict(self._raw.get("metadata", {}))
        self._home: dict[str, list[dict[str, Any]]] = dict(self._raw.get("home", {}))
        self._magic_items: list[dict[str, Any]] = list(self._raw.get("magic_items", []))

        self._by_group_and_name: dict[str, dict[str, dict[str, Any]]] = {}
        self._all_by_name: dict[str, dict[str, Any]] = {}
        for group, items in self._home.items():
            gmap: dict[str, dict[str, Any]] = {}
            for item in items:
                k = _norm_key(str(item.get("name", "")))
                id_k = _norm_key(str(item.get("id", "")))
                if k:
                    gmap[k] = item
                    self._all_by_name.setdefault(k, item)
                if id_k:
                    gmap[id_k] = item
                    self._all_by_name.setdefault(id_k, item)
            self._by_group_and_name[group] = gmap

        self._magic_by_name: dict[str, dict[str, Any]] = {}
        for item in self._magic_items:
            k = _norm_key(str(item.get("name", "")))
            if k:
                self._magic_by_name[k] = item

    def get_metadata(self) -> dict[str, Any]:
        counts = {k: len(v) for k, v in self._home.items()}
        counts["magic_items"] = len(self._magic_items)
        return {
            **self._metadata,
            "entity_counts": counts,
        }

    def list_category(self, group: str) -> list[dict[str, Any]]:
        return list(self._home.get(group, []))

    def list_magic_items(self) -> list[dict[str, Any]]:
        return list(self._magic_items)

    def lookup(self, name: str, *, group: str | None = None) -> dict[str, Any] | None:
        key = _norm_key(name)
        if group is not None:
            return self._by_group_and_name.get(group, {}).get(key)
        return self._all_by_name.get(key)

    def lookup_magic_item(self, name: str) -> dict[str, Any] | None:
        return self._magic_by_name.get(_norm_key(name))

    def get_town_hall_limits(self, town_hall: int) -> dict[str, Any]:
        """Compute verified troop housing, spell capacity, hero unlocks, and counts for a Town Hall."""
        supported_range = self._metadata.get("supported_town_hall_range", [1, 18])
        max_supported_th = int(supported_range[1]) if len(supported_range) >= 2 else 18
        if town_hall > max_supported_th:
            return {
                "town_hall": town_hall,
                "supported_in_snapshot": False,
                "max_army_camp_housing": None,
                "max_spell_capacity": None,
                "max_cc_troop_capacity": None,
                "max_cc_spell_capacity": None,
                "max_lab_level": None,
                "max_hero_hall_level": None,
                "missing_data_note": (
                    f"TH{town_hall} exceeds upstream clash-of-clans-data v{self._metadata.get('source_version')} "
                    f"maximum TH{max_supported_th}; no TH{town_hall} capacities invented."
                ),
            }

        def _count_for_th(entity: dict[str, Any]) -> int:
            for row in entity.get("availablePerTownHall", []) or []:
                if int(row.get("townHallLevel", 0)) == town_hall:
                    return int(row.get("count", 0))
            return 0

        def _max_level_for_th(entity: dict[str, Any]) -> dict[str, Any] | None:
            best = None
            for lvl in entity.get("levels", []) or []:
                req = lvl.get("townHallRequired")
                if req is None or int(req) <= town_hall:
                    best = lvl
            return best

        army_camp = self.lookup("Army Camp", group="army-buildings")
        camp_count = _count_for_th(army_camp) if army_camp else 0
        camp_lvl = _max_level_for_th(army_camp) if army_camp else None
        camp_space = int(camp_lvl.get("housingSpace", 0)) if camp_lvl and camp_lvl.get("housingSpace") else None
        max_housing = camp_count * camp_space if camp_count and camp_space else None

        sf = self.lookup("Spell Factory", group="army-buildings")
        dsf = self.lookup("Dark Spell Factory", group="army-buildings")
        sf_count = _count_for_th(sf) if sf else 0
        dsf_count = _count_for_th(dsf) if dsf else 0
        sf_lvl = _max_level_for_th(sf) if sf and sf_count > 0 else None
        dsf_lvl = _max_level_for_th(dsf) if dsf and dsf_count > 0 else None
        spell_cap = (
            (int(sf_lvl.get("spellStorageCapacity", 0)) if sf_lvl else 0)
            + (int(dsf_lvl.get("spellStorageCapacity", 0)) if dsf_lvl else 0)
        )

        lab = self.lookup("Laboratory", group="army-buildings")
        lab_count = _count_for_th(lab) if lab else 0
        lab_lvl = _max_level_for_th(lab) if lab and lab_count > 0 else None

        cc = self.lookup("Clan Castle", group="resource-buildings")
        cc_lvl = _max_level_for_th(cc) if cc else None

        hero_hall = self.lookup("Hero Hall", group="army-buildings")
        hh_lvl = _max_level_for_th(hero_hall) if hero_hall and _count_for_th(hero_hall) > 0 else None

        return {
            "town_hall": town_hall,
            "supported_in_snapshot": True,
            "max_army_camp_housing": max_housing,
            "army_camp_count": camp_count,
            "max_spell_capacity": spell_cap,
            "max_cc_troop_capacity": int(cc_lvl.get("troopCapacity", 0)) if cc_lvl and cc_lvl.get("troopCapacity") is not None else None,
            "max_cc_spell_capacity": int(cc_lvl.get("spellCapacity", 0)) if cc_lvl and cc_lvl.get("spellCapacity") is not None else None,
            "max_lab_level": int(lab_lvl.get("level", 0)) if lab_lvl else 0,
            "max_hero_hall_level": int(hh_lvl.get("level", 0)) if hh_lvl else None,
            "missing_data_note": None,
        }

    def validate_army_composition(
        self,
        *,
        troops: list[dict[str, Any]],
        spells: list[dict[str, Any]],
        sieges: list[dict[str, Any]],
        town_hall: int | None = None,
    ) -> dict[str, Any]:
        """Validate unit existence, housing spaces, and Town Hall unlock bounds via MIT snapshot."""
        troop_housing = 0
        spell_housing = 0
        siege_count = 0
        unknown_units: list[str] = []
        th_warnings: list[str] = []
        verified_units: list[dict[str, Any]] = []

        for t in troops:
            name = str(t.get("name", "")).strip()
            qty = int(t.get("quantity", 0) or 0)
            spec = self.lookup(name, group="troops")
            if spec is None:
                unknown_units.append(f"Troop '{name}' not found in MIT game-data snapshot v{self._metadata.get('source_version')}.")
                continue
            hs = int(spec.get("housingSpace") or 0)
            troop_housing += hs * qty
            first_th = min((int(l.get("townHallRequired", 99)) for l in spec.get("levels", []) if l.get("townHallRequired") is not None), default=None)
            if town_hall is not None and first_th is not None and first_th > town_hall:
                th_warnings.append(f"{spec['name']} unlocks at TH{first_th}, above configured TH{town_hall}.")
            verified_units.append({"name": spec["name"], "category": "troop", "housing_each": hs, "quantity": qty, "unlock_th": first_th})

        for s in spells:
            name = str(s.get("name", "")).strip()
            qty = int(s.get("quantity", 0) or 0)
            spec = self.lookup(name, group="spells")
            if spec is None:
                unknown_units.append(f"Spell '{name}' not found in MIT game-data snapshot.")
                continue
            hs = int(spec.get("housingSpace") or 0)
            spell_housing += hs * qty
            first_th = min((int(l.get("townHallRequired", 99)) for l in spec.get("levels", []) if l.get("townHallRequired") is not None), default=None)
            if town_hall is not None and first_th is not None and first_th > town_hall:
                th_warnings.append(f"{spec['name']} unlocks at TH{first_th}, above configured TH{town_hall}.")
            verified_units.append({"name": spec["name"], "category": "spell", "housing_each": hs, "quantity": qty, "unlock_th": first_th})

        for sg in sieges:
            name = str(sg.get("name", "")).strip()
            qty = int(sg.get("quantity", 1) or 1)
            spec = self.lookup(name, group="siege-machines")
            if spec is None:
                unknown_units.append(f"Siege Machine '{name}' not found in MIT game-data snapshot.")
                continue
            siege_count += qty
            first_th = min((int(l.get("townHallRequired", 99)) for l in spec.get("levels", []) if l.get("townHallRequired") is not None), default=None)
            if town_hall is not None and first_th is not None and first_th > town_hall:
                th_warnings.append(f"{spec['name']} unlocks at TH{first_th}, above configured TH{town_hall}.")
            verified_units.append({"name": spec["name"], "category": "siege", "housing_each": int(spec.get("housingSpace") or 1), "quantity": qty, "unlock_th": first_th})

        th_limits = self.get_town_hall_limits(town_hall) if town_hall is not None else None
        if th_limits and th_limits.get("supported_in_snapshot"):
            max_h = th_limits.get("max_army_camp_housing")
            max_s = th_limits.get("max_spell_capacity")
            if max_h is not None and troop_housing > int(max_h):
                th_warnings.append(f"Total troop housing {troop_housing} exceeds TH{town_hall} Army Camp cap {max_h}.")
            if max_s is not None and spell_housing > int(max_s):
                th_warnings.append(f"Total spell housing {spell_housing} exceeds TH{town_hall} Spell cap {max_s}.")

        return {
            "source_package": f"clash-of-clans-data@{self._metadata.get('source_version')}",
            "license": self._metadata.get("code_data_license"),
            "troop_housing_verified": troop_housing,
            "spell_housing_verified": spell_housing,
            "siege_count_verified": siege_count,
            "town_hall_limits": th_limits,
            "verified_units": verified_units,
            "unknown_units": unknown_units,
            "town_hall_warnings": th_warnings,
        }

    def get_upgrade_spec(self, name: str, to_level: int | None = None) -> dict[str, Any] | None:
        """Return verified upgrade cost, resource type, duration hours, and TH requirement if present."""
        ent = self.lookup(name)
        if ent is None:
            return None
        levels = ent.get("levels") or []
        if not levels:
            return None
        target_lvl = next((l for l in levels if to_level is not None and int(l.get("level", -1)) == to_level), None)
        if target_lvl is None and to_level is None:
            target_lvl = levels[-1]
        if target_lvl is None:
            return None

        cost = (
            target_lvl.get("upgradeCost")
            if target_lvl.get("upgradeCost") is not None
            else (
                target_lvl.get("buildCost")
                if target_lvl.get("buildCost") is not None
                else target_lvl.get("researchCost")
            )
        )
        res = (
            target_lvl.get("upgradeCostResource")
            or target_lvl.get("buildCostResource")
            or target_lvl.get("researchCostResource")
        )
        time_obj = (
            target_lvl.get("upgradeTime")
            or target_lvl.get("buildTime")
            or target_lvl.get("researchTime")
        )
        return {
            "name": ent.get("name"),
            "group": ent.get("group"),
            "level": target_lvl.get("level"),
            "max_level": ent.get("maxLevel"),
            "town_hall_required": target_lvl.get("townHallRequired"),
            "resource_type": str(res).strip().lower().replace(" ", "_") if res else None,
            "cost": int(cost) if cost is not None else None,
            "duration_hours": _time_dict_to_hours(time_obj),
            "source": f"clash-of-clans-data@{self._metadata.get('source_version')} (MIT)",
        }


@lru_cache
def get_game_data_registry() -> CocGameDataRegistry:
    """Cached singleton over MIT game data JSON snapshot."""
    return CocGameDataRegistry()
