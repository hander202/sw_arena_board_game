"""Играбельная арена: два прохода с преградами, зеркало."""
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mapgen.engine import (
    BASE_W,
    HEIGHT,
    WIDTH,
    GenerationConfig,
    MapType,
    Tile,
    generate_map,
)
from mapgen.plate_engine import can_place_unit

from conftest import SMOKE_SEEDS, VISUAL_ARENA_SEED

PLAY_SEEDS = SMOKE_SEEDS + (VISUAL_ARENA_SEED, 42, 100, 777, 2899774525)
PASSAGES = {
    "upper": (0, 13),
    "lower": (18, 31),
}
CORNER_ROUTES = {
    "upper": ((0, 0), (WIDTH - BASE_W, 0)),
    "lower": ((0, HEIGHT - BASE_W), (WIDTH - BASE_W, HEIGHT - BASE_W)),
}
CENTER = (10, 10, 12, 12)  # x, y, w, h — зона удержания 12×12
THEMES = {"Коридоры", "Карманы", "Ступени"}


def _grid(res):
    return res.grid


def _is_wall(grid, x, y):
    return grid[y][x] == Tile.WALL


def _unit_reaches_across(grid, y0, y1):
    """4×4 проходит слева направо, оставаясь якорем в полосе [y0, y1]."""
    starts = []
    goals = set()
    for ay in range(y0, y1 - BASE_W + 2):
        if ay < 0 or ay + BASE_W - 1 > y1:
            continue
        if can_place_unit(grid, 0, ay):
            starts.append((0, ay))
        rx = WIDTH - BASE_W
        if can_place_unit(grid, rx, ay):
            goals.add((rx, ay))
    if not starts or not goals:
        return False
    q = deque(starts)
    seen = set(starts)
    while q:
        ax, ay = q.popleft()
        if (ax, ay) in goals:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ax + dx, ay + dy
            if (nx, ny) in seen:
                continue
            if ny < y0 or ny + BASE_W - 1 > y1:
                continue
            if not can_place_unit(grid, nx, ny):
                continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return False


def _center_wall_ratio(grid):
    x0, y0, w, h = CENTER
    walls = 0
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if _is_wall(grid, x, y):
                walls += 1
    return walls / (w * h)


def _center_cover_clusters(grid):
    x0, y0, w, h = CENTER
    seen = set()
    clusters = 0
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if not _is_wall(grid, x, y) or (x, y) in seen:
                continue
            clusters += 1
            q = deque([(x, y)])
            seen.add((x, y))
            while q:
                cx, cy = q.popleft()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if not (x0 <= nx < x0 + w and y0 <= ny < y0 + h):
                        continue
                    if (nx, ny) in seen or not _is_wall(grid, nx, ny):
                        continue
                    seen.add((nx, ny))
                    q.append((nx, ny))
    return clusters


def test_maps_are_left_right_mirrors():
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        for y in range(HEIGHT):
            for x in range(WIDTH):
                assert _is_wall(grid, x, y) == _is_wall(grid, WIDTH - 1 - x, y), seed


def _straight_crossing(grid, ay):
    """4×4 проходит слева направо, не меняя вертикаль якоря."""
    if not can_place_unit(grid, 0, ay):
        return False
    for ax in range(0, WIDTH - BASE_W + 1):
        if not can_place_unit(grid, ax, ay):
            return False
    return True


def _passage_wall_count(grid, y0, y1):
    walls = 0
    for y in range(y0, y1 + 1):
        for x in range(4, WIDTH - 4):
            if _is_wall(grid, x, y):
                walls += 1
    return walls


def _corner_route_open(grid, start, goal, y0, y1):
    if not can_place_unit(grid, start[0], start[1]) or not can_place_unit(grid, goal[0], goal[1]):
        return False
    q = deque([start])
    seen = {start}
    while q:
        ax, ay = q.popleft()
        if (ax, ay) == goal:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ax + dx, ay + dy
            if (nx, ny) in seen:
                continue
            if ny < y0 or ny + BASE_W - 1 > y1:
                continue
            if not can_place_unit(grid, nx, ny):
                continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return False


def test_two_passages_are_traversable_by_4x4():
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        for name, (y0, y1) in PASSAGES.items():
            start, goal = CORNER_ROUTES[name]
            assert _corner_route_open(grid, start, goal, y0, y1), f"seed={seed} passage={name}"


def test_passages_have_obstacles_and_no_straight_crossing():
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        for name, (y0, y1) in PASSAGES.items():
            assert _passage_wall_count(grid, y0, y1) >= 8, f"seed={seed} passage={name}"
        assert not any(
            _straight_crossing(grid, ay) for ay in range(HEIGHT - BASE_W + 1)
        ), seed


def test_center_has_cover_without_sealing():
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        ratio = _center_wall_ratio(grid)
        clusters = _center_cover_clusters(grid)
        assert 0.06 <= ratio <= 0.40, f"seed={seed} mid_ratio={ratio:.3f}"
        assert 2 <= clusters <= 8, f"seed={seed} clusters={clusters}"


def test_medium_wall_density():
    for seed in range(36):
        res = generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed))
        assert 150 <= res.walls_used <= 180, f"seed={seed} walls={res.walls_used}"
        assert res.walls_used <= res.wall_budget


def test_themes_vary_and_layouts_differ():
    labels = set()
    layouts = {}
    unique = set()
    for seed in range(36):
        res = generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed))
        labels.add(res.theme_label)
        key = tuple(tuple(int(c) for c in row) for row in res.grid)
        layouts.setdefault(res.theme_label, set()).add(key)
        unique.add(key)
    assert labels <= THEMES
    assert len(labels) == 3
    assert len(unique) >= 18
    assert all(len(v) >= 4 for v in layouts.values())


def test_deploy_is_four_corner_squares():
    from mapgen.plate_deploy import spawn_cells

    cells = set(spawn_cells())
    expected = set()
    for y0 in (0, HEIGHT - 4):
        for x0 in (0, WIDTH - 4):
            for y in range(y0, y0 + 4):
                for x in range(x0, x0 + 4):
                    expected.add((x, y))
    assert cells == expected


def test_no_walls_in_deploy_corners():
    from mapgen.plate_deploy import spawn_cells

    corners = set(spawn_cells())
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        for x, y in corners:
            assert grid[y][x] != Tile.WALL, seed


def _narrow_wall_gaps(grid):
    """Щели 1–3 stud между стенами: фигурка 4×4 туда не проходит."""
    gaps = []

    def scan_line(cells, axis, index):
        n = len(cells)
        i = 0
        while i < n:
            if cells[i] == Tile.WALL:
                i += 1
                continue
            start = i
            while i < n and cells[i] != Tile.WALL:
                i += 1
            if start > 0 and i < n and cells[start - 1] == Tile.WALL and cells[i] == Tile.WALL:
                length = i - start
                if 1 <= length <= 3:
                    gaps.append((axis, index, start, length))

    for y in range(HEIGHT):
        scan_line([grid[y][x] for x in range(WIDTH)], "row", y)
    for x in range(WIDTH):
        scan_line([grid[y][x] for y in range(HEIGHT)], "col", x)
    return gaps


def test_no_narrow_wall_holes():
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        gaps = _narrow_wall_gaps(grid)
        assert gaps == [], f"seed={seed} gaps={gaps}"


def _walk_reachable(grid):
    seen = set()
    q = deque()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if grid[y][x] == Tile.SPAWN:
                seen.add((x, y))
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < WIDTH and 0 <= ny < HEIGHT and (nx, ny) not in seen and grid[ny][nx] != Tile.WALL:
                seen.add((nx, ny))
                q.append((nx, ny))
    return seen


def _unit_reachable(grid):
    starts = [
        (ax, ay)
        for ay in (0, HEIGHT - BASE_W)
        for ax in (0, WIDTH - BASE_W)
        if can_place_unit(grid, ax, ay)
    ]
    seen = set(starts)
    q = deque(starts)
    while q:
        ax, ay = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ax + dx, ay + dy
            if (nx, ny) in seen or not can_place_unit(grid, nx, ny):
                continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return seen


def test_implied_rooms_have_real_passages():
    """Комната или карман с полом должны быть достижимы, в том числе фигуркой 4×4."""
    for seed in range(36):
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        walked = _walk_reachable(grid)
        sealed = [
            (x, y)
            for y in range(HEIGHT)
            for x in range(WIDTH)
            if grid[y][x] != Tile.WALL and (x, y) not in walked
        ]
        assert sealed == [], f"seed={seed} sealed={sealed[:8]}"
        reached = _unit_reachable(grid)
        blocked = [
            (ax, ay)
            for ay in range(HEIGHT - BASE_W + 1)
            for ax in range(WIDTH - BASE_W + 1)
            if can_place_unit(grid, ax, ay) and (ax, ay) not in reached
        ]
        assert blocked == [], f"seed={seed} unreachable_4x4={blocked[:8]}"


def _wall_components(grid):
    seen = set()
    comps = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if not _is_wall(grid, x, y) or (x, y) in seen:
                continue
            q = deque([(x, y)])
            seen.add((x, y))
            cells = []
            while q:
                cx, cy = q.popleft()
                cells.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < WIDTH and 0 <= ny < HEIGHT and (nx, ny) not in seen and _is_wall(grid, nx, ny):
                        seen.add((nx, ny))
                        q.append((nx, ny))
            comps.append(cells)
    return comps


def test_no_isolated_two_stud_blocks():
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        small = [cells for cells in _wall_components(grid) if len(cells) < 4]
        assert small == [], f"seed={seed} small={small}"


def test_center_obstacles_are_vertical():
    x0, y0, w, h = CENTER
    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        for y in range(y0, y0 + h):
            if y == 15:
                continue
            x = x0
            while x < x0 + w:
                if not _is_wall(grid, x, y):
                    x += 1
                    continue
                start = x
                while x < x0 + w and _is_wall(grid, x, y):
                    x += 1
                assert x - start == 1, f"seed={seed} horizontal center run y={y} x={start} len={x-start}"


def test_walls_are_2x1_bricks_one_stud_thick():
    from mapgen.wall_rules_2x1 import walls_are_one_thick, walls_tile_as_2x1

    for seed in PLAY_SEEDS:
        grid = _grid(generate_map(GenerationConfig(map_type=MapType.ARENA, seed=seed)))
        raw = [[int(grid[y][x]) for x in range(WIDTH)] for y in range(HEIGHT)]
        assert walls_tile_as_2x1(raw), seed
        assert walls_are_one_thick(raw), seed
