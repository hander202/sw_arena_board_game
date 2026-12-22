"""Стены из деталей 2×1: плитка домино и толщина 1 stud."""
from __future__ import annotations

from typing import List, Sequence, Set, Tuple

from mapgen.plate_deploy import HEIGHT, WIDTH, DeploySpec, spawn_cells

FLOOR, WALL, SPAWN = 0, 1, 3


def in_bounds(x: int, y: int) -> bool:
    return 0 <= x < WIDTH and 0 <= y < HEIGHT


def iter_wall_cells(grid: Sequence[Sequence[int]]) -> Set[Tuple[int, int]]:
    return {(x, y) for y in range(HEIGHT) for x in range(WIDTH) if grid[y][x] == WALL}


def _can_tile(remaining: Set[Tuple[int, int]]) -> bool:
    if not remaining:
        return True
    x, y = min(remaining, key=lambda p: (p[1], p[0]))
    for nx, ny in ((x + 1, y), (x, y + 1)):
        if (nx, ny) in remaining:
            nxt = set(remaining)
            nxt.remove((x, y))
            nxt.remove((nx, ny))
            if _can_tile(nxt):
                return True
    return False


def walls_tile_as_2x1(grid: Sequence[Sequence[int]]) -> bool:
    return _can_tile(iter_wall_cells(grid))


def walls_are_one_thick(grid: Sequence[Sequence[int]]) -> bool:
    for y in range(HEIGHT - 1):
        for x in range(WIDTH - 1):
            if (
                grid[y][x] == WALL
                and grid[y][x + 1] == WALL
                and grid[y + 1][x] == WALL
                and grid[y + 1][x + 1] == WALL
            ):
                return False
    return True


def spawn_not_sealed(grid: Sequence[Sequence[int]], spec: DeploySpec) -> List[Tuple[int, int]]:
    from collections import deque

    ext: Set[Tuple[int, int]] = set()
    for y in range(HEIGHT):
        for x in (0, WIDTH - 1):
            if grid[y][x] != WALL:
                ext.add((x, y))
    for x in range(WIDTH):
        for y in (0, HEIGHT - 1):
            if grid[y][x] != WALL:
                ext.add((x, y))
    reachable: Set[Tuple[int, int]] = set()
    for start in ext:
        if start in reachable:
            continue
        q = deque([start])
        while q:
            x, y = q.popleft()
            if (x, y) in reachable:
                continue
            if grid[y][x] == WALL:
                continue
            reachable.add((x, y))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if in_bounds(nx, ny) and (nx, ny) not in reachable and grid[ny][nx] != WALL:
                    q.append((nx, ny))
    return [(x, y) for x, y in spawn_cells(spec) if (x, y) not in reachable]


def validate_walls(grid: Sequence[Sequence[int]], spec: DeploySpec) -> List[str]:
    issues: List[str] = []
    if not walls_tile_as_2x1(grid):
        issues.append("walls_not_2x1_bricks")
    if not walls_are_one_thick(grid):
        issues.append("walls_thicker_than_1")
    sealed = spawn_not_sealed(grid, spec)
    if sealed:
        issues.append(f"spawn_sealed:{len(sealed)}")
    return issues


def enforce_walls(grid: List[List[int]], zone: Set[Tuple[int, int]]) -> None:
    for x, y in zone:
        if in_bounds(x, y) and grid[y][x] == WALL:
            grid[y][x] = FLOOR
    changed = True
    while changed:
        changed = False
        walls = iter_wall_cells(grid)
        for x, y in list(walls):
            paired = ((x + 1, y) in walls) or ((x - 1, y) in walls) or ((x, y + 1) in walls) or ((x, y - 1) in walls)
            if not paired:
                grid[y][x] = FLOOR
                changed = True
        if not walls_are_one_thick(grid):
            for y in range(HEIGHT - 1):
                for x in range(WIDTH - 1):
                    cells = ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))
                    if all(grid[cy][cx] == WALL for cx, cy in cells):
                        grid[y][x] = FLOOR
                        changed = True
        if not walls_tile_as_2x1(grid):
            walls = iter_wall_cells(grid)
            if walls:
                x, y = min(walls, key=lambda p: (p[1], p[0]))
                grid[y][x] = FLOOR
                changed = True
