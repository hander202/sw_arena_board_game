"""Генератор одной пластины 32×32: арена, 4×4, стены 2×1."""
from __future__ import annotations

import enum
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, List, Optional, Sequence, Set, Tuple

from mapgen.plate_deploy import (
    DEPLOY_LABELS,
    DeployLayout,
    DeploySpec,
    HEIGHT,
    WIDTH,
    pick_deploy,
    spawn_anchor_unit,
    spawn_cells,
)
from mapgen.wall_rules_2x1 import enforce_walls, validate_walls, walls_are_one_thick, walls_tile_as_2x1

EXPORT_CELL_PX = 24
DEFAULT_WALL_BUDGET = 280
BASE_SIZE = 4
PLAY_X0 = 4
PLAY_X1 = 27

ARENA_THEMES = (
    ("Коридоры", (0,)),
    ("Карманы", (1,)),
    ("Ступени", (2,)),
)


class Tile(enum.IntEnum):
    FLOOR = 0
    WALL = 1
    CONNECTOR = 2
    SPAWN = 3
    SEAM = 4


class MapType(enum.StrEnum):
    ARENA = "arena"


MAP_DISPLAY = {MapType.ARENA: "Арена"}


@dataclass
class GenerationConfig:
    map_type: MapType = MapType.ARENA
    wall_budget: int = DEFAULT_WALL_BUDGET
    seed: int = 0
    deploy_spec: Optional[DeploySpec] = None


@dataclass
class Budget:
    left: int


@dataclass
class MapAnalysis:
    connected: bool
    path_length: int
    base_connected: bool
    base_path_steps: int
    choke_near_seam: int
    cover_clusters: int
    flank_routes: int
    center_routes: int = 0
    play_notes: List[str] = field(default_factory=list)


@dataclass
class MapResult:
    grid: List[List[Tile]]
    seed: int
    map_type: str
    map_label: str
    walls_used: int
    wall_budget: int
    deploy: str
    deploy_label: str
    theme_label: str
    analysis: MapAnalysis
    defender_on_left: bool = False


def resolve_deploy_spec(cfg: GenerationConfig) -> DeploySpec:
    return cfg.deploy_spec or pick_deploy(cfg.seed)


def pick_theme(seed: int, _map_type: MapType) -> Tuple[str, Tuple[int, ...]]:
    t = seed % 3
    return ARENA_THEMES[t]


def _rng(seed: int) -> Callable[[], float]:
    t = seed & 0xFFFFFFFF

    def next_float() -> float:
        nonlocal t
        t = (t + 0x6D2B79F5) & 0xFFFFFFFF
        r = ((t ^ (t >> 15)) * (1 | t)) & 0xFFFFFFFF
        r ^= (r + ((r ^ (r >> 7)) * (61 | r)) & 0xFFFFFFFF) & 0xFFFFFFFF
        return ((r ^ (r >> 14)) & 0xFFFFFFFF) / 4294967296.0

    return next_float


def empty_grid() -> List[List[Tile]]:
    return [[Tile.FLOOR] * WIDTH for _ in range(HEIGHT)]


def in_bounds(x: int, y: int) -> bool:
    return 0 <= x < WIDTH and 0 <= y < HEIGHT


def is_blocked(grid: Sequence[Sequence[Tile]], x: int, y: int) -> bool:
    return grid[y][x] == Tile.WALL


def is_passable(grid: Sequence[Sequence[Tile]], x: int, y: int) -> bool:
    return grid[y][x] in (Tile.FLOOR, Tile.SPAWN)


def brick_cells(x: int, y: int, horizontal: bool) -> Tuple[Tuple[int, int], Tuple[int, int]]:
    if horizontal:
        return (x, y), (x + 1, y)
    return (x, y), (x, y + 1)


def _would_thicken(grid: Sequence[Sequence[Tile]], cells: Sequence[Tuple[int, int]]) -> bool:
    marked = set(cells)
    for x, y in cells:
        for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
            x0, y0 = x + dx, y + dy
            block = ((x0, y0), (x0 + 1, y0), (x0, y0 + 1), (x0 + 1, y0 + 1))
            if not all(in_bounds(cx, cy) for cx, cy in block):
                continue
            if all((cx, cy) in marked or grid[cy][cx] == Tile.WALL for cx, cy in block):
                return True
    return False


def place_wall_2x1(
    grid: List[List[Tile]],
    x: int,
    y: int,
    horizontal: bool,
    budget: Budget,
    zone: Set[Tuple[int, int]],
) -> bool:
    cells = brick_cells(x, y, horizontal)
    if not all(in_bounds(cx, cy) for cx, cy in cells):
        return False
    if any(c in zone for c in cells):
        return False
    if any(cx < PLAY_X0 or cx > PLAY_X1 for cx, _cy in cells):
        return False
    if any(grid[cy][cx] == Tile.WALL for cx, cy in cells):
        return False
    if _would_thicken(grid, cells):
        return False
    if budget.left < 2:
        return False
    budget.left -= 2
    for cx, cy in cells:
        grid[cy][cx] = Tile.WALL
    return True


def place_mirror(
    grid: List[List[Tile]],
    x: int,
    y: int,
    horizontal: bool,
    budget: Budget,
    zone: Set[Tuple[int, int]],
) -> None:
    place_wall_2x1(grid, x, y, horizontal, budget, zone)
    mx = WIDTH - 2 - x if horizontal else WIDTH - 1 - x
    if mx != x:
        place_wall_2x1(grid, mx, y, horizontal, budget, zone)


def place_run(
    grid: List[List[Tile]],
    x: int,
    y: int,
    bricks: int,
    horizontal: bool,
    budget: Budget,
    zone: Set[Tuple[int, int]],
) -> None:
    for i in range(bricks):
        if horizontal:
            place_mirror(grid, x + i * 2, y, True, budget, zone)
        else:
            place_mirror(grid, x, y + i * 2, False, budget, zone)


def place_separator(
    grid: List[List[Tile]],
    y: int,
    gaps: Sequence[Tuple[int, int]],
    budget: Budget,
    zone: Set[Tuple[int, int]],
) -> None:
    blocked = set()
    for start, width in gaps:
        for i in range(width):
            blocked.add(start + i)
            blocked.add(WIDTH - 1 - (start + i))
    x = PLAY_X0
    while x <= PLAY_X1 - 1:
        if x in blocked or (x + 1) in blocked:
            x += 1
            continue
        if place_wall_2x1(grid, x, y, True, budget, zone):
            mx = WIDTH - 2 - x
            if mx != x:
                place_wall_2x1(grid, mx, y, True, budget, zone)
            x += 2
        else:
            x += 1


def _divider(grid: List[List[Tile]], budget: Budget, zone: Set[Tuple[int, int]], gap: int) -> None:
    """Одна перегородка толщиной 1: щели шириной 8, фигурка 4×4 проходит в дверь."""
    place_separator(grid, 15, ((gap, 8),), budget, zone)


def _pillar(
    grid: List[List[Tile]], budget: Budget, zone: Set[Tuple[int, int]], x: int, y: int, bricks: int
) -> None:
    place_run(grid, x, y, bricks, False, budget, zone)


def _rails(
    grid: List[List[Tile]], budget: Budget, zone: Set[Tuple[int, int]], bricks: int
) -> None:
    """Борта по краю пластины: плотность без горизонтальных преград в проходах."""
    place_run(grid, 4, 0, bricks, True, budget, zone)
    place_run(grid, 4, 31, bricks, True, budget, zone)


def _pick(rng: Callable[[], float], options: Sequence[int]) -> int:
    return options[min(len(options) - 1, int(rng() * len(options)))]


def _columns(rng: Callable[[], float], outer_shift: int = 0) -> Tuple[int, int]:
    outer = _pick(rng, (5, 6, 7, 8)) + outer_shift
    inner = outer + _pick(rng, (5, 6))
    if inner > 13:
        inner = 13
    if inner < outer + 5:
        inner = outer + 5
    return outer, inner


def _weave(
    grid: List[List[Tile]],
    budget: Budget,
    zone: Set[Tuple[int, int]],
    outer_x: int,
    inner_x: int,
    outer_top: int = 1,
    outer_bot: int = 23,
) -> None:
    """Вертикальные стойки: фигурка 4×4 обходит их сверху или снизу прохода."""
    _pillar(grid, budget, zone, outer_x, outer_top, 4)
    _pillar(grid, budget, zone, inner_x, 6, 3)
    _pillar(grid, budget, zone, inner_x, 16, 2)
    _pillar(grid, budget, zone, inner_x, 20, 3)
    _pillar(grid, budget, zone, outer_x, outer_bot, 4)


def _covers_corridors(
    grid: List[List[Tile]], rng: Callable[[], float], budget: Budget, zone: Set[Tuple[int, int]]
) -> None:
    outer, inner = _columns(rng)
    _divider(grid, budget, zone, _pick(rng, (8, 10)))
    _weave(grid, budget, zone, outer, inner)
    _rails(grid, budget, zone, 6)


def _covers_pockets(
    grid: List[List[Tile]], rng: Callable[[], float], budget: Budget, zone: Set[Tuple[int, int]]
) -> None:
    # Карман проверен на стойке x=12: соседняя стойка и щель перегородки не смыкаются.
    outer = _pick(rng, (6, 7))
    _divider(grid, budget, zone, 8)
    _pillar(grid, budget, zone, outer, 1, 4)
    _pillar(grid, budget, zone, 12, 6, 3)
    _pillar(grid, budget, zone, 13, 12, 2)
    _pillar(grid, budget, zone, 13, 16, 2)
    _pillar(grid, budget, zone, 12, 20, 3)
    _pillar(grid, budget, zone, outer, 23, 4)
    _rails(grid, budget, zone, 6)


def _covers_steps(
    grid: List[List[Tile]], rng: Callable[[], float], budget: Budget, zone: Set[Tuple[int, int]]
) -> None:
    outer, inner = _columns(rng, outer_shift=0)
    _divider(grid, budget, zone, _pick(rng, (8, 10)))
    if rng() > 0.5:
        _weave(grid, budget, zone, outer, inner, outer_top=1, outer_bot=23)
    else:
        outer2 = min(outer + 1, 8)
        inner2 = min(max(inner, outer2 + 5), 13)
        _weave(grid, budget, zone, outer2, inner2, outer_top=1, outer_bot=23)
    _rails(grid, budget, zone, 6)


def _wall_count(grid: Sequence[Sequence[Tile]]) -> int:
    return sum(1 for row in grid for cell in row if cell == Tile.WALL)


def _narrow_gaps(grid: Sequence[Sequence[Tile]]) -> bool:
    def scan(cells: Sequence[Tile]) -> bool:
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
                if 1 <= i - start <= 3:
                    return True
        return False

    return any(scan(row) for row in grid) or any(
        scan([grid[y][x] for y in range(HEIGHT)]) for x in range(WIDTH)
    )


def _corner_route(grid: Sequence[Sequence[Tile]], start: Tuple[int, int], goal: Tuple[int, int], y0: int, y1: int) -> bool:
    if not can_place_unit(grid, start[0], start[1]) or not can_place_unit(grid, goal[0], goal[1]):
        return False
    q: Deque[Tuple[int, int]] = deque([start])
    seen = {start}
    while q:
        ax, ay = q.popleft()
        if (ax, ay) == goal:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ax + dx, ay + dy
            if (nx, ny) in seen or ny < y0 or ny + BASE_SIZE - 1 > y1:
                continue
            if not can_place_unit(grid, nx, ny):
                continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return False


def _center_ok(grid: Sequence[Sequence[Tile]]) -> bool:
    walls = 0
    seen: Set[Tuple[int, int]] = set()
    clusters = 0
    for y in range(10, 22):
        run = 0
        for x in range(10, 22):
            if grid[y][x] != Tile.WALL:
                run = 0
                continue
            walls += 1
            if y != 15:
                run += 1
                if run > 1:
                    return False
            if (x, y) in seen:
                continue
            clusters += 1
            q: Deque[Tuple[int, int]] = deque([(x, y)])
            seen.add((x, y))
            while q:
                cx, cy = q.popleft()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 10 <= nx < 22 and 10 <= ny < 22 and (nx, ny) not in seen and grid[ny][nx] == Tile.WALL:
                        seen.add((nx, ny))
                        q.append((nx, ny))
    ratio = walls / 144
    return 0.06 <= ratio <= 0.40 and 2 <= clusters <= 8


def _small_component(grid: Sequence[Sequence[Tile]]) -> bool:
    seen: Set[Tuple[int, int]] = set()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if grid[y][x] != Tile.WALL or (x, y) in seen:
                continue
            q: Deque[Tuple[int, int]] = deque([(x, y)])
            seen.add((x, y))
            size = 0
            while q:
                cx, cy = q.popleft()
                size += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < WIDTH and 0 <= ny < HEIGHT and (nx, ny) not in seen and grid[ny][nx] == Tile.WALL:
                        seen.add((nx, ny))
                        q.append((nx, ny))
            if size < 4:
                return True
    return False


def _straight_open(grid: Sequence[Sequence[Tile]]) -> bool:
    for ay in range(HEIGHT - BASE_SIZE + 1):
        if can_place_unit(grid, 0, ay) and all(can_place_unit(grid, ax, ay) for ax in range(WIDTH - BASE_SIZE + 1)):
            return True
    return False


def _floor_sealed(grid: Sequence[Sequence[Tile]], zone: Set[Tuple[int, int]]) -> bool:
    seen: Set[Tuple[int, int]] = set()
    q: Deque[Tuple[int, int]] = deque()
    for x, y in zone:
        if grid[y][x] != Tile.WALL:
            seen.add((x, y))
            q.append((x, y))
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if in_bounds(nx, ny) and (nx, ny) not in seen and grid[ny][nx] != Tile.WALL:
                seen.add((nx, ny))
                q.append((nx, ny))
    return any(grid[y][x] != Tile.WALL and (x, y) not in seen for y in range(HEIGHT) for x in range(WIDTH))


def _unit_unreachable(grid: Sequence[Sequence[Tile]]) -> bool:
    starts = [
        (ax, ay)
        for ay in (0, HEIGHT - BASE_SIZE)
        for ax in (0, WIDTH - BASE_SIZE)
        if can_place_unit(grid, ax, ay)
    ]
    seen = set(starts)
    q: Deque[Tuple[int, int]] = deque(starts)
    while q:
        ax, ay = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ax + dx, ay + dy
            if (nx, ny) not in seen and can_place_unit(grid, nx, ny):
                seen.add((nx, ny))
                q.append((nx, ny))
    return any(
        can_place_unit(grid, ax, ay) and (ax, ay) not in seen
        for ay in range(HEIGHT - BASE_SIZE + 1)
        for ax in range(WIDTH - BASE_SIZE + 1)
    )


def _layout_ok(grid: Sequence[Sequence[Tile]], zone: Set[Tuple[int, int]]) -> bool:
    raw = [[1 if grid[y][x] == Tile.WALL else 0 for x in range(WIDTH)] for y in range(HEIGHT)]
    if any(grid[y][x] == Tile.WALL for x, y in zone):
        return False
    if not walls_tile_as_2x1(raw) or not walls_are_one_thick(raw):
        return False
    if _narrow_gaps(grid) or _small_component(grid) or _straight_open(grid) or not _center_ok(grid):
        return False
    if _floor_sealed(grid, zone) or _unit_unreachable(grid):
        return False
    return _corner_route(grid, (0, 0), (WIDTH - BASE_SIZE, 0), 0, 13) and _corner_route(
        grid, (0, HEIGHT - BASE_SIZE), (WIDTH - BASE_SIZE, HEIGHT - BASE_SIZE), 18, 31
    )


def _side_touch(grid: Sequence[Sequence[Tile]], cells: Sequence[Tuple[int, int]]) -> bool:
    marked = set(cells)
    for x, y in cells:
        for dx in (-1, 1):
            nx = x + dx
            if 0 <= nx < WIDTH and grid[y][nx] == Tile.WALL and (nx, y) not in marked:
                return True
    return False


def _try_brick(
    grid: List[List[Tile]], zone: Set[Tuple[int, int]], cells: Sequence[Tuple[int, int]], clean: bool
) -> bool:
    uniq = list(dict.fromkeys(cells))
    if any(
        (x, y) in zone or not in_bounds(x, y) or grid[y][x] == Tile.WALL
        for x, y in uniq
    ):
        return False
    if clean and _side_touch(grid, uniq):
        return False
    for x, y in uniq:
        grid[y][x] = Tile.WALL
    if _layout_ok(grid, zone) and _wall_count(grid) <= 180:
        return True
    for x, y in uniq:
        grid[y][x] = Tile.FLOOR
    return False


def _shuffle(rng: Callable[[], float], items: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    out = list(items)
    for i in range(len(out) - 1, 0, -1):
        j = int(rng() * (i + 1))
        out[i], out[j] = out[j], out[i]
    return out


def _clone_grid(grid: Sequence[Sequence[Tile]]) -> List[List[Tile]]:
    return [list(row) for row in grid]


def _densify(
    grid: List[List[Tile]], zone: Set[Tuple[int, int]], seed: int, target: int = 152, salt: int = 123
) -> None:
    """Добирает зеркальные стойки 2×1, сохраняя проходы и щели."""
    rng = _rng(seed + salt)
    vertical = _shuffle(rng, [(x, y) for y in range(1, HEIGHT - 2) for x in range(PLAY_X0, 14)])
    for clean in (True, False):
        for x, y in vertical:
            if _wall_count(grid) >= target:
                return
            _try_brick(grid, zone, ((x, y), (x, y + 1), (WIDTH - 1 - x, y), (WIDTH - 1 - x, y + 1)), clean)
    horizontal = _shuffle(rng, [(x, y) for y in range(1, HEIGHT - 1) for x in range(PLAY_X0, 15)])
    for clean in (True, False):
        for x, y in horizontal:
            if _wall_count(grid) >= target:
                return
            _try_brick(grid, zone, ((x, y), (x + 1, y), (WIDTH - 2 - x, y), (WIDTH - 1 - x, y)), clean)


def build_arena_layout(
    grid: List[List[Tile]],
    rng: Callable[[], float],
    budget: Budget,
    zone: Set[Tuple[int, int]],
    theme_label: str,
) -> None:
    if theme_label == "Карманы":
        _covers_pockets(grid, rng, budget, zone)
    elif theme_label == "Ступени":
        _covers_steps(grid, rng, budget, zone)
    else:
        _covers_corridors(grid, rng, budget, zone)


def foot_print(ax: int, ay: int) -> List[Tuple[int, int]]:
    return [(ax + dx, ay + dy) for dy in range(BASE_SIZE) for dx in range(BASE_SIZE)]


def can_place_unit(grid: Sequence[Sequence[Tile]], ax: int, ay: int) -> bool:
    return all(in_bounds(x, y) and is_passable(grid, x, y) for x, y in foot_print(ax, ay))


def spawn_starts(grid: Sequence[Sequence[Tile]], spec: DeploySpec, side: str) -> List[Tuple[int, int]]:
    zone = set(spawn_cells(spec))
    xs = range(0, WIDTH // 2) if side == "left" else range(WIDTH // 2, WIDTH)
    out: List[Tuple[int, int]] = []
    for ay in range(HEIGHT - BASE_SIZE + 1):
        for ax in xs:
            if not all((cx, cy) in zone for cx, cy in foot_print(ax, ay)):
                continue
            if can_place_unit(grid, ax, ay):
                out.append((ax, ay))
    return out


def bfs_unit_path(grid: Sequence[Sequence[Tile]], spec: DeploySpec) -> int | None:
    starts = spawn_starts(grid, spec, "left")
    goals = {(ax, ay) for ax, ay in spawn_starts(grid, spec, "right")}
    q: Deque[Tuple[int, int, int]] = deque()
    seen: Set[Tuple[int, int]] = set()
    for ax, ay in starts:
        seen.add((ax, ay))
        q.append((ax, ay, 0))
    while q:
        ax, ay, d = q.popleft()
        if (ax, ay) in goals:
            return d
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nax, nay = ax + dx, ay + dy
            if not can_place_unit(grid, nax, nay):
                continue
            if (nax, nay) in seen:
                continue
            seen.add((nax, nay))
            q.append((nax, nay, d + 1))
    return None


def bfs_point(grid: Sequence[Sequence[Tile]], sx: int, sy: int, gx: int, gy: int) -> int | None:
    if is_blocked(grid, sx, sy) or is_blocked(grid, gx, gy):
        return None
    q: Deque[Tuple[int, int, int]] = deque([(sx, sy, 0)])
    seen = {(sx, sy)}
    while q:
        x, y, d = q.popleft()
        if x == gx and y == gy:
            return d
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not in_bounds(nx, ny) or (nx, ny) in seen or is_blocked(grid, nx, ny):
                continue
            seen.add((nx, ny))
            q.append((nx, ny, d + 1))
    return None


def count_walls(grid: Sequence[Sequence[Tile]]) -> int:
    return sum(1 for row in grid for c in row if c == Tile.WALL)


def analyze_map(grid: Sequence[Sequence[Tile]], spec: DeploySpec) -> MapAnalysis:
    sx, sy, gx, gy = spawn_anchor_unit(spec)
    path = bfs_point(grid, sx, sy, gx, gy)
    base_steps = bfs_unit_path(grid, spec)
    notes = [
        "Арена 32×32: два прохода с преградами, зеркало лево/право, стены 2×1.",
        "Фигурка 4×4 stud, деплой в угловых квадратах 4×4.",
    ]
    if base_steps is not None:
        notes.append(f"Путь 4×4: ~{base_steps} шагов якоря.")
    else:
        notes.append("Нет пути 4×4 — перегенерируйте.")
    return MapAnalysis(
        connected=path is not None,
        path_length=path or -1,
        base_connected=base_steps is not None,
        base_path_steps=base_steps or -1,
        choke_near_seam=0,
        cover_clusters=0,
        flank_routes=3 if base_steps is not None else 0,
        play_notes=notes,
    )


def mark_spawn(grid: List[List[Tile]], spec: DeploySpec) -> None:
    for x, y in spawn_cells(spec):
        if grid[y][x] == Tile.FLOOR:
            grid[y][x] = Tile.SPAWN


def _int_grid(grid: Sequence[Sequence[Tile]]) -> List[List[int]]:
    return [[int(grid[y][x]) for x in range(WIDTH)] for y in range(HEIGHT)]


def _build_once(
    cfg: GenerationConfig, spec: DeploySpec, seed: int, theme_label: str
) -> MapResult:
    rng = _rng(seed)
    grid = empty_grid()
    budget = Budget(left=cfg.wall_budget)
    zone = set(spawn_cells(spec))
    build_arena_layout(grid, rng, budget, zone, theme_label)
    raw = _int_grid(grid)
    enforce_walls(raw, zone)
    for y in range(HEIGHT):
        for x in range(WIDTH):
            grid[y][x] = Tile(raw[y][x])
    base = _clone_grid(grid)
    chosen = grid
    for salt in (123, 0, 14, 21, 84, 182):
        grid = _clone_grid(base)
        _densify(grid, zone, seed, salt=salt)
        if _layout_ok(grid, zone) and _wall_count(grid) >= 150:
            chosen = grid
            break
        if _wall_count(grid) > _wall_count(chosen):
            chosen = grid
    grid = chosen
    mark_spawn(grid, spec)
    analysis = analyze_map(grid, spec)
    return MapResult(
        grid=grid,
        seed=seed,
        map_type=cfg.map_type.value,
        map_label=MAP_DISPLAY[cfg.map_type],
        walls_used=count_walls(grid),
        wall_budget=cfg.wall_budget,
        deploy=spec.layout.value,
        deploy_label=DEPLOY_LABELS[spec.layout],
        theme_label=theme_label,
        analysis=analysis,
    )


def generate_map(cfg: GenerationConfig) -> MapResult:
    spec = resolve_deploy_spec(cfg)
    theme_label, _palette = pick_theme(cfg.seed, cfg.map_type)
    best: MapResult | None = None
    for attempt in range(8):
        s = (cfg.seed + attempt * 991) & 0xFFFFFFFF
        res = _build_once(cfg, spec, s, theme_label)
        if not res.analysis.base_connected:
            continue
        if validate_walls(_int_grid(res.grid), spec):
            continue
        best = res
        break
    if best is None:
        best = _build_once(cfg, spec, cfg.seed, theme_label)
    best.seed = cfg.seed
    return best
