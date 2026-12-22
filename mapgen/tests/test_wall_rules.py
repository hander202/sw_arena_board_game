"""Стены 2×1 на пластине 32×32: плитка из деталей, толщина 1 stud."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mapgen.engine import GenerationConfig, MapType, generate_map, resolve_deploy_spec
from mapgen.wall_rules_2x1 import (
    enforce_walls,
    validate_walls,
    walls_are_one_thick,
    walls_tile_as_2x1,
)

from conftest import BRICK_LAW_SMOKE

FLOOR, WALL = 0, 1


def _empty():
    return [[FLOOR] * 32 for _ in range(32)]


def test_single_cell_is_not_2x1():
    grid = _empty()
    grid[4][4] = WALL
    assert not walls_tile_as_2x1(grid)


def test_horizontal_pair_is_2x1():
    grid = _empty()
    grid[4][4] = WALL
    grid[4][5] = WALL
    assert walls_tile_as_2x1(grid)
    assert walls_are_one_thick(grid)


def test_vertical_pair_is_2x1():
    grid = _empty()
    grid[4][4] = WALL
    grid[5][4] = WALL
    assert walls_tile_as_2x1(grid)
    assert walls_are_one_thick(grid)


def test_2x2_block_is_too_thick():
    grid = _empty()
    for y in (4, 5):
        for x in (4, 5):
            grid[y][x] = WALL
    assert walls_tile_as_2x1(grid)
    assert not walls_are_one_thick(grid)


def test_enforce_clears_orphan_cell():
    grid = _empty()
    grid[4][4] = WALL
    enforce_walls(grid, set())
    assert grid[4][4] == FLOOR


def test_generated_walls_are_2x1_and_thin():
    failures = []
    for seed in BRICK_LAW_SMOKE:
        cfg = GenerationConfig(map_type=MapType.ARENA, seed=seed)
        res = generate_map(cfg)
        g = [[int(res.grid[y][x]) for x in range(32)] for y in range(32)]
        issues = validate_walls(g, resolve_deploy_spec(cfg))
        if issues:
            failures.append(f"{seed} {issues}")
        if not walls_tile_as_2x1(g):
            failures.append(f"{seed} not_2x1")
        if not walls_are_one_thick(g):
            failures.append(f"{seed} thick")
    assert not failures
