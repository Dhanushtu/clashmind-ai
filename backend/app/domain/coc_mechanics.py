"""Versioned Clash of Clans Home Village game-mechanics reference data.

All building ranges, blind spots, and housing spaces are derived from documented
Home Village mechanics (Clash of Clans Wiki / coc.guide). Ranges are stored in
game tiles and converted into normalized canvas radii using an explicit estimated
playfield scale (labeled clearly as an estimated coordinate projection).
"""

from __future__ import annotations

from dataclasses import dataclass

MECHANICS_VERSION = "coc_home_village_2026.1"
MECHANICS_SOURCE = "Clash of Clans Wiki & coc.guide Home Village building/troop specifications"
DEFAULT_VILLAGE_PLAYFIELD_TILES = 44.0


@dataclass(frozen=True)
class BuildingMechanicSpec:
    """Verified structural and defensive properties for a Clash of Clans building."""

    building_class: str
    display_name: str
    category: str  # defense | core | utility | wall | storage | unclassified
    footprint_tiles: tuple[int, int]
    min_range_tiles: float
    max_range_tiles: float
    target_type: str  # ground | air | ground_and_air | trigger_only | none
    threat_weight: float
    notes: str


BUILDING_SPECS: dict[str, BuildingMechanicSpec] = {
    "scattershot": BuildingMechanicSpec(
        building_class="scattershot",
        display_name="Scattershot",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=3.0,
        max_range_tiles=10.0,
        target_type="ground_and_air",
        threat_weight=9.5,
        notes="3-10 tile range with 3-tile blind spot; high cone splash against ground & air.",
    ),
    "inferno_tower": BuildingMechanicSpec(
        building_class="inferno_tower",
        display_name="Inferno Tower",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=10.0,
        target_type="ground_and_air",
        threat_weight=9.2,
        notes="9 tiles in Single-Target mode or 10 tiles in Multi-Target mode; Ground & Air.",
    ),
    "air_defense": BuildingMechanicSpec(
        building_class="air_defense",
        display_name="Air Defense",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=10.0,
        target_type="air",
        threat_weight=8.5,
        notes="10-tile air-only coverage; critical anchor threat for Air and LavaLoon/Dragon plans.",
    ),
    "x_bow": BuildingMechanicSpec(
        building_class="x_bow",
        display_name="X-Bow",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=14.0,
        target_type="ground_and_air",
        threat_weight=7.8,
        notes="14-tile range in Ground mode; 11.5-tile range in Ground & Air mode.",
    ),
    "eagle_artillery": BuildingMechanicSpec(
        building_class="eagle_artillery",
        display_name="Eagle Artillery",
        category="defense",
        footprint_tiles=(4, 4),
        min_range_tiles=7.0,
        max_range_tiles=50.0,
        target_type="ground_and_air",
        threat_weight=9.8,
        notes="7-50 tile global range (7-tile blind spot) once troop housing activation threshold is met.",
    ),
    "monolith": BuildingMechanicSpec(
        building_class="monolith",
        display_name="Monolith",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=11.0,
        target_type="ground_and_air",
        threat_weight=9.6,
        notes="11-tile single-target Dark Elixir defense dealing percentage-based max-HP damage.",
    ),
    "spell_tower": BuildingMechanicSpec(
        building_class="spell_tower",
        display_name="Spell Tower",
        category="defense",
        footprint_tiles=(2, 2),
        min_range_tiles=0.0,
        max_range_tiles=9.0,
        target_type="ground_and_air",
        threat_weight=8.0,
        notes="9-tile activation trigger; deploys Rage, Poison, or Invisibility within 5-tile spell radius.",
    ),
    "wizard_tower": BuildingMechanicSpec(
        building_class="wizard_tower",
        display_name="Wizard Tower",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=7.0,
        target_type="ground_and_air",
        threat_weight=5.8,
        notes="7-tile Ground & Air splash defense threatening clustered balloons, hogs, or miners.",
    ),
    "archer_tower": BuildingMechanicSpec(
        building_class="archer_tower",
        display_name="Archer Tower",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=10.0,
        target_type="ground_and_air",
        threat_weight=4.5,
        notes="10-tile standard Ground & Air perimeter point defense (8 tiles in Fast Attack gear-up).",
    ),
    "cannon": BuildingMechanicSpec(
        building_class="cannon",
        display_name="Cannon",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=9.0,
        target_type="ground",
        threat_weight=4.0,
        notes="9-tile Ground-only point defense (7 tiles in Burst gear-up mode).",
    ),
    "bomb_tower": BuildingMechanicSpec(
        building_class="bomb_tower",
        display_name="Bomb Tower",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=6.0,
        target_type="ground",
        threat_weight=5.4,
        notes="6-tile Ground splash defense plus 2.75-tile death-damage blast.",
    ),
    "hidden_tesla": BuildingMechanicSpec(
        building_class="hidden_tesla",
        display_name="Hidden Tesla",
        category="defense",
        footprint_tiles=(2, 2),
        min_range_tiles=0.0,
        max_range_tiles=7.0,
        target_type="ground_and_air",
        threat_weight=5.0,
        notes="Pop-up at 6 tiles, 7-tile Ground & Air attack range when revealed or confirmed.",
    ),
    "mortar": BuildingMechanicSpec(
        building_class="mortar",
        display_name="Mortar",
        category="defense",
        footprint_tiles=(3, 3),
        min_range_tiles=4.0,
        max_range_tiles=11.0,
        target_type="ground",
        threat_weight=3.8,
        notes="4-11 tile Ground splash defense with 4-tile blind spot.",
    ),
    "air_sweeper": BuildingMechanicSpec(
        building_class="air_sweeper",
        display_name="Air Sweeper",
        category="defense",
        footprint_tiles=(2, 2),
        min_range_tiles=1.0,
        max_range_tiles=15.0,
        target_type="air",
        threat_weight=6.2,
        notes="1-15 tile directional air knockback cone.",
    ),
    "town_hall": BuildingMechanicSpec(
        building_class="town_hall",
        display_name="Town Hall",
        category="core",
        footprint_tiles=(4, 4),
        min_range_tiles=0.0,
        max_range_tiles=10.0,
        target_type="ground_and_air",
        threat_weight=10.0,
        notes="Primary 1-star anchor; TH12+ becomes an active Giga weapon (~10-tile range).",
    ),
    "clan_castle": BuildingMechanicSpec(
        building_class="clan_castle",
        display_name="Clan Castle",
        category="core",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=12.0,
        target_type="trigger_only",
        threat_weight=8.8,
        notes="12-tile guard trigger radius; defending CC troops remain unknown until scouted/lured.",
    ),
    "builder_hut": BuildingMechanicSpec(
        building_class="builder_hut",
        display_name="Builder's Hut",
        category="utility",
        footprint_tiles=(2, 2),
        min_range_tiles=0.0,
        max_range_tiles=7.0,
        target_type="ground_and_air",
        threat_weight=2.0,
        notes="Utility hut (Battle Builder Hut TH14+ repairs defenses and defends ~7 tiles).",
    ),
    "wall": BuildingMechanicSpec(
        building_class="wall",
        display_name="Walls",
        category="wall",
        footprint_tiles=(1, 1),
        min_range_tiles=0.0,
        max_range_tiles=0.0,
        target_type="none",
        threat_weight=1.0,
        notes="Compartment barrier shaping ground pathing; bypassed by Air, Jump, Root Rider, or Siege.",
    ),
    "storage": BuildingMechanicSpec(
        building_class="storage",
        display_name="Storage Building",
        category="storage",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=0.0,
        target_type="none",
        threat_weight=1.2,
        notes="High-HP funnel/tank absorber that slows DPS troops under nearby defense fire.",
    ),
    "unclassified_structure": BuildingMechanicSpec(
        building_class="unclassified_structure",
        display_name="Unclassified Structure (Provisional)",
        category="unclassified",
        footprint_tiles=(3, 3),
        min_range_tiles=0.0,
        max_range_tiles=0.0,
        target_type="none",
        threat_weight=0.0,
        notes="Unverified salient region awaiting human classification before threat coverage applies.",
    ),
}

SUPPORTED_BUILDING_CLASSES: tuple[str, ...] = tuple(BUILDING_SPECS.keys())

# Housing spaces / categories for Battle Tactician & Strategy Validator checks.
TROOP_HOUSING_SPACE: dict[str, tuple[int, str]] = {
    "barbarian": (1, "ground"),
    "archer": (1, "ground"),
    "giant": (5, "ground"),
    "goblin": (1, "ground"),
    "wall breaker": (2, "ground"),
    "balloon": (5, "air"),
    "wizard": (4, "ground"),
    "healer": (14, "air"),
    "dragon": (20, "air"),
    "pekka": (25, "ground"),
    "baby dragon": (10, "air"),
    "miner": (6, "ground"),
    "electro dragon": (30, "air"),
    "yeti": (18, "ground"),
    "dragon rider": (25, "air"),
    "electro titan": (32, "ground"),
    "root rider": (20, "ground"),
    "minion": (2, "air"),
    "hog rider": (5, "ground"),
    "valkyrie": (8, "ground"),
    "golem": (30, "ground"),
    "witch": (12, "ground"),
    "lava hound": (30, "air"),
    "bowler": (6, "ground"),
    "ice golem": (15, "ground"),
    "headhunter": (6, "ground"),
    "apprentice warden": (20, "ground"),
    "super barbarian": (5, "ground"),
    "super archer": (12, "ground"),
    "super wall breaker": (8, "ground"),
    "sneaky goblin": (3, "ground"),
    "super wizard": (10, "ground"),
    "super balloon": (8, "air"),
    "super minion": (12, "air"),
    "super hog rider": (12, "ground"),
}

SPELL_HOUSING_SPACE: dict[str, int] = {
    "lightning": 1,
    "healing": 2,
    "heal": 2,
    "rage": 2,
    "jump": 2,
    "freeze": 1,
    "clone": 3,
    "invisibility": 1,
    "recall": 2,
    "overgrowth": 2,
    "poison": 1,
    "earthquake": 1,
    "haste": 1,
    "skeleton": 1,
    "bat": 1,
}

SUPPORTED_HEROES: tuple[str, ...] = (
    "Barbarian King",
    "Archer Queen",
    "Grand Warden",
    "Royal Champion",
    "Minion Prince",
)

SUPPORTED_SIEGE_MACHINES: tuple[str, ...] = (
    "Wall Wrecker",
    "Battle Blimp",
    "Stone Slammer",
    "Siege Barracks",
    "Log Launcher",
    "Flame Flinger",
    "Battle Drill",
    "Troop Launcher",
)

HERO_EQUIPMENT_OPTIONS: dict[str, tuple[str, ...]] = {
    "Barbarian King": (
        "Barbarian Puppet",
        "Rage Vial",
        "Earthquake Boots",
        "Vampstache",
        "Giant Gauntlet",
        "Spiky Ball",
    ),
    "Archer Queen": (
        "Archer Puppet",
        "Invisibility Vial",
        "Giant Arrow",
        "Healer Puppet",
        "Frozen Arrow",
        "Magic Mirror",
    ),
    "Grand Warden": (
        "Eternal Tome",
        "Life Gem",
        "Rage Gem",
        "Healing Tome",
        "Fireball",
        "Lavaloon Puppet",
    ),
    "Royal Champion": (
        "Royal Gem",
        "Seeking Shield",
        "Hog Rider Puppet",
        "Haste Vial",
        "Rocket Spear",
        "Electro Boots",
    ),
    "Minion Prince": (
        "Henchmen Puppet",
        "Dark Orb",
    ),
}

ATTACK_OBJECTIVES: tuple[str, ...] = (
    "3_star_push",
    "safe_2_star",
    "th_snipe_blimp",
    "anti_time_fail",
)


def tile_radius_to_normalized(
    range_tiles: float,
    *,
    playfield_tiles: float = DEFAULT_VILLAGE_PLAYFIELD_TILES,
) -> float:
    """Project a Clash of Clans tile radius onto normalized [0, 1] image coordinates."""
    if range_tiles <= 0 or playfield_tiles <= 0:
        return 0.0
    # Cap visualization radius at 0.55 so Eagle Artillery covers map without NaN.
    return round(min(0.55, float(range_tiles) / float(playfield_tiles)), 4)
