"""Контракт генератора 32×32."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mapgen.engine import (
    BASE_H,
    BASE_W,
    DEFAULT_WALL_BUDGET,
    HEIGHT,
    MAP_DISPLAY,
    WIDTH,
    DeployLayout,
    GenerationConfig,
    MapType,
    generate_map,
    pick_deploy,
)

from conftest import SMOKE_SEEDS, VISUAL_ARENA_SEED


def test_dimensions():
    assert WIDTH == HEIGHT == 32
    assert (BASE_W, BASE_H) == (4, 4)


def test_default_budget():
    assert DEFAULT_WALL_BUDGET == 280


def test_deploy_corners_only():
    assert pick_deploy(1).layout == DeployLayout.CORNERS


def test_map_display():
    assert MAP_DISPLAY[MapType.ARENA] == "Арена"


def test_connectivity_smoke():
    for seed in SMOKE_SEEDS:
        res = generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed + 1000))
        assert res.analysis.base_connected, seed


def test_visual_arena_seed():
    res = generate_map(GenerationConfig(map_type=MapType.ARENA, seed=VISUAL_ARENA_SEED))
    assert res.analysis.base_connected
    assert res.walls_used <= res.wall_budget