"""Публичный API генератора — пластина 32×32 (v2)."""
from mapgen.plate_deploy import DeployLayout, DeploySpec, pick_deploy
from mapgen.plate_engine import (
    ARENA_THEMES,
    BASE_SIZE,
    DEFAULT_WALL_BUDGET,
    EXPORT_CELL_PX,
    HEIGHT,
    MAP_DISPLAY,
    WIDTH,
    Budget,
    GenerationConfig,
    MapAnalysis,
    MapResult,
    MapType,
    Tile,
    analyze_map,
    generate_map,
    pick_theme,
    resolve_deploy_spec,
)

BASE_W = BASE_SIZE
BASE_H = BASE_SIZE