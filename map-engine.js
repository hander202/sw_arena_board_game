/** Порт mapgen/plate_engine.py — пластина 32×32, 4×4, стены 2×1. */
(() => {
  const WIDTH = 32;
  const HEIGHT = 32;
  const BASE_SIZE = 4;
  const EDGE_DEPTH = 4;
  const PLAY_X0 = 4;
  const PLAY_X1 = 27;
  const EXPORT_CELL_PX = 24;
  const DEFAULT_WALL_BUDGET = 280;

  const TILE = { FLOOR: 0, WALL: 1, CONNECTOR: 2, SPAWN: 3, SEAM: 4 };
  const MapType = { ARENA: "arena" };
  const MAP_LABEL = { arena: "Арена" };
  const DeployLayout = { CORNERS: "corners_4" };
  const DEPLOY_LABELS = { corners_4: "Квадраты 4×4 в углах" };

  const ARENA_THEMES = [
    ["Коридоры", [0]],
    ["Карманы", [1]],
    ["Ступени", [2]],
  ];

  function makeRng(seed) {
    let t = seed >>> 0;
    return () => {
      t = (t + 0x6d2b79f5) >>> 0;
      let r = Math.imul(t ^ (t >>> 15), 1 | t) >>> 0;
      r = (r ^ (r + Math.imul(r ^ (r >>> 7), 61 | r))) >>> 0;
      return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
  }

  function parseSeedInput(raw) {
    if (raw == null || String(raw).trim() === "") {
      return (Date.now() ^ (Math.random() * 1e9)) >>> 0;
    }
    const n = Number(raw);
    if (!Number.isNaN(n)) return n >>> 0;
    let h = 2166136261;
    for (const ch of String(raw)) {
      h ^= ch.charCodeAt(0);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function spawnCells() {
    const cells = [];
    for (const y0 of [0, HEIGHT - BASE_SIZE]) {
      for (const x0 of [0, WIDTH - BASE_SIZE]) {
        for (let y = y0; y < y0 + BASE_SIZE; y++) {
          for (let x = x0; x < x0 + BASE_SIZE; x++) cells.push([x, y]);
        }
      }
    }
    return cells;
  }

  function spawnSet() {
    return new Set(spawnCells().map(([x, y]) => `${x},${y}`));
  }

  function emptyGrid() {
    return Array.from({ length: HEIGHT }, () => new Uint8Array(WIDTH));
  }

  function inBounds(x, y) {
    return x >= 0 && x < WIDTH && y >= 0 && y < HEIGHT;
  }

  function brickCells(x, y, horizontal) {
    return horizontal
      ? [
          [x, y],
          [x + 1, y],
        ]
      : [
          [x, y],
          [x, y + 1],
        ];
  }

  function wouldThicken(grid, cells) {
    const marked = new Set(cells.map(([x, y]) => `${x},${y}`));
    for (const [x, y] of cells) {
      for (const [dx, dy] of [
        [0, 0],
        [-1, 0],
        [0, -1],
        [-1, -1],
      ]) {
        const x0 = x + dx;
        const y0 = y + dy;
        const block = [
          [x0, y0],
          [x0 + 1, y0],
          [x0, y0 + 1],
          [x0 + 1, y0 + 1],
        ];
        if (!block.every(([cx, cy]) => inBounds(cx, cy))) continue;
        if (block.every(([cx, cy]) => marked.has(`${cx},${cy}`) || grid[cy][cx] === TILE.WALL)) return true;
      }
    }
    return false;
  }

  function placeWall2x1(grid, x, y, horizontal, budget, zone) {
    const cells = brickCells(x, y, horizontal);
    if (!cells.every(([cx, cy]) => inBounds(cx, cy))) return false;
    if (cells.some(([cx, cy]) => zone.has(`${cx},${cy}`))) return false;
    if (cells.some(([cx]) => cx < PLAY_X0 || cx > PLAY_X1)) return false;
    if (cells.some(([cx, cy]) => grid[cy][cx] === TILE.WALL)) return false;
    if (wouldThicken(grid, cells)) return false;
    if (budget.left < 2) return false;
    budget.left -= 2;
    for (const [cx, cy] of cells) grid[cy][cx] = TILE.WALL;
    return true;
  }

  function placeMirror(grid, x, y, horizontal, budget, zone) {
    placeWall2x1(grid, x, y, horizontal, budget, zone);
    const mx = horizontal ? WIDTH - 2 - x : WIDTH - 1 - x;
    if (mx !== x) placeWall2x1(grid, mx, y, horizontal, budget, zone);
  }

  function placeRun(grid, x, y, bricks, horizontal, budget, zone) {
    for (let i = 0; i < bricks; i++) {
      if (horizontal) placeMirror(grid, x + i * 2, y, true, budget, zone);
      else placeMirror(grid, x, y + i * 2, false, budget, zone);
    }
  }

  function placeSeparator(grid, y, gaps, budget, zone) {
    const blocked = new Set();
    for (const [start, width] of gaps) {
      for (let i = 0; i < width; i++) {
        blocked.add(start + i);
        blocked.add(WIDTH - 1 - (start + i));
      }
    }
    let x = PLAY_X0;
    while (x <= PLAY_X1 - 1) {
      if (blocked.has(x) || blocked.has(x + 1)) {
        x += 1;
        continue;
      }
      if (placeWall2x1(grid, x, y, true, budget, zone)) {
        const mx = WIDTH - 2 - x;
        if (mx !== x) placeWall2x1(grid, mx, y, true, budget, zone);
        x += 2;
      } else {
        x += 1;
      }
    }
  }

  function divider(grid, budget, zone, gap) {
    placeSeparator(grid, 15, [[gap, 8]], budget, zone);
  }

  function pillar(grid, budget, zone, x, y, bricks) {
    placeRun(grid, x, y, bricks, false, budget, zone);
  }

  function rails(grid, budget, zone, bricks) {
    placeRun(grid, 4, 0, bricks, true, budget, zone);
    placeRun(grid, 4, 31, bricks, true, budget, zone);
  }

  function pick(rng, options) {
    return options[Math.min(options.length - 1, Math.floor(rng() * options.length))];
  }

  function columns(rng) {
    const outer = pick(rng, [5, 6, 7, 8]);
    let inner = outer + pick(rng, [5, 6]);
    if (inner > 13) inner = 13;
    if (inner < outer + 5) inner = outer + 5;
    return [outer, inner];
  }

  function weave(grid, budget, zone, outerX, innerX, outerTop = 1, outerBot = 23) {
    pillar(grid, budget, zone, outerX, outerTop, 4);
    pillar(grid, budget, zone, innerX, 6, 3);
    pillar(grid, budget, zone, innerX, 16, 2);
    pillar(grid, budget, zone, innerX, 20, 3);
    pillar(grid, budget, zone, outerX, outerBot, 4);
  }

  function coversCorridors(grid, rng, budget, zone) {
    const [outer, inner] = columns(rng);
    divider(grid, budget, zone, pick(rng, [8, 10]));
    weave(grid, budget, zone, outer, inner);
    rails(grid, budget, zone, 6);
  }

  function coversPockets(grid, rng, budget, zone) {
    const outer = pick(rng, [6, 7]);
    divider(grid, budget, zone, 8);
    pillar(grid, budget, zone, outer, 1, 4);
    pillar(grid, budget, zone, 12, 6, 3);
    pillar(grid, budget, zone, 13, 12, 2);
    pillar(grid, budget, zone, 13, 16, 2);
    pillar(grid, budget, zone, 12, 20, 3);
    pillar(grid, budget, zone, outer, 23, 4);
    rails(grid, budget, zone, 6);
  }

  function coversSteps(grid, rng, budget, zone) {
    const [outer, inner] = columns(rng);
    divider(grid, budget, zone, pick(rng, [8, 10]));
    if (rng() > 0.5) weave(grid, budget, zone, outer, inner, 1, 23);
    else {
      const outer2 = Math.min(outer + 1, 8);
      const inner2 = Math.min(Math.max(inner, outer2 + 5), 13);
      weave(grid, budget, zone, outer2, inner2, 1, 23);
    }
    rails(grid, budget, zone, 6);
  }

  function wallCount(grid) {
    return countWalls(grid);
  }

  function narrowGaps(grid) {
    const scan = (cells) => {
      const n = cells.length;
      let i = 0;
      while (i < n) {
        if (cells[i] === TILE.WALL) {
          i += 1;
          continue;
        }
        const start = i;
        while (i < n && cells[i] !== TILE.WALL) i += 1;
        if (start > 0 && i < n && cells[start - 1] === TILE.WALL && cells[i] === TILE.WALL && i - start >= 1 && i - start <= 3) {
          return true;
        }
      }
      return false;
    };
    for (let y = 0; y < HEIGHT; y++) if (scan(Array.from(grid[y]))) return true;
    for (let x = 0; x < WIDTH; x++) {
      const col = [];
      for (let y = 0; y < HEIGHT; y++) col.push(grid[y][x]);
      if (scan(col)) return true;
    }
    return false;
  }

  function cornerRoute(grid, start, goal, y0, y1) {
    if (!canPlace(grid, start[0], start[1]) || !canPlace(grid, goal[0], goal[1])) return false;
    const q = [start];
    const seen = new Set([start.join(",")]);
    while (q.length) {
      const [ax, ay] = q.shift();
      if (ax === goal[0] && ay === goal[1]) return true;
      for (const [dx, dy] of [
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1],
      ]) {
        const nx = ax + dx;
        const ny = ay + dy;
        const key = `${nx},${ny}`;
        if (seen.has(key) || ny < y0 || ny + BASE_SIZE - 1 > y1 || !canPlace(grid, nx, ny)) continue;
        seen.add(key);
        q.push([nx, ny]);
      }
    }
    return false;
  }

  function centerOk(grid) {
    let walls = 0;
    const seen = new Set();
    let clusters = 0;
    for (let y = 10; y < 22; y++) {
      let run = 0;
      for (let x = 10; x < 22; x++) {
        if (grid[y][x] !== TILE.WALL) {
          run = 0;
          continue;
        }
        walls += 1;
        if (y !== 15) {
          run += 1;
          if (run > 1) return false;
        }
        const key = `${x},${y}`;
        if (seen.has(key)) continue;
        clusters += 1;
        const q = [[x, y]];
        seen.add(key);
        while (q.length) {
          const [cx, cy] = q.pop();
          for (const [dx, dy] of [
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
          ]) {
            const nx = cx + dx;
            const ny = cy + dy;
            const nk = `${nx},${ny}`;
            if (nx >= 10 && nx < 22 && ny >= 10 && ny < 22 && !seen.has(nk) && grid[ny][nx] === TILE.WALL) {
              seen.add(nk);
              q.push([nx, ny]);
            }
          }
        }
      }
    }
    const ratio = walls / 144;
    return ratio >= 0.06 && ratio <= 0.4 && clusters >= 2 && clusters <= 8;
  }

  function smallComponent(grid) {
    const seen = new Set();
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) {
        const key = `${x},${y}`;
        if (grid[y][x] !== TILE.WALL || seen.has(key)) continue;
        const q = [[x, y]];
        seen.add(key);
        let size = 0;
        while (q.length) {
          const [cx, cy] = q.pop();
          size += 1;
          for (const [dx, dy] of [
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
          ]) {
            const nx = cx + dx;
            const ny = cy + dy;
            const nk = `${nx},${ny}`;
            if (inBounds(nx, ny) && !seen.has(nk) && grid[ny][nx] === TILE.WALL) {
              seen.add(nk);
              q.push([nx, ny]);
            }
          }
        }
        if (size < 4) return true;
      }
    }
    return false;
  }

  function straightOpen(grid) {
    for (let ay = 0; ay <= HEIGHT - BASE_SIZE; ay++) {
      if (canPlace(grid, 0, ay) && Array.from({ length: WIDTH - BASE_SIZE + 1 }, (_, ax) => canPlace(grid, ax, ay)).every(Boolean)) {
        return true;
      }
    }
    return false;
  }

  function floorSealed(grid, zone) {
    const seen = new Set();
    const q = [];
    for (const key of zone) {
      const [x, y] = key.split(",").map(Number);
      if (grid[y][x] !== TILE.WALL) {
        seen.add(key);
        q.push([x, y]);
      }
    }
    while (q.length) {
      const [x, y] = q.pop();
      for (const [dx, dy] of [
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1],
      ]) {
        const nx = x + dx;
        const ny = y + dy;
        const nk = `${nx},${ny}`;
        if (inBounds(nx, ny) && !seen.has(nk) && grid[ny][nx] !== TILE.WALL) {
          seen.add(nk);
          q.push([nx, ny]);
        }
      }
    }
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) {
        if (grid[y][x] !== TILE.WALL && !seen.has(`${x},${y}`)) return true;
      }
    }
    return false;
  }

  function unitUnreachable(grid) {
    const starts = [];
    for (const ay of [0, HEIGHT - BASE_SIZE]) {
      for (const ax of [0, WIDTH - BASE_SIZE]) {
        if (canPlace(grid, ax, ay)) starts.push([ax, ay]);
      }
    }
    const seen = new Set(starts.map(([ax, ay]) => `${ax},${ay}`));
    const q = starts.slice();
    while (q.length) {
      const [ax, ay] = q.pop();
      for (const [dx, dy] of [
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1],
      ]) {
        const nx = ax + dx;
        const ny = ay + dy;
        const nk = `${nx},${ny}`;
        if (!seen.has(nk) && canPlace(grid, nx, ny)) {
          seen.add(nk);
          q.push([nx, ny]);
        }
      }
    }
    for (let ay = 0; ay <= HEIGHT - BASE_SIZE; ay++) {
      for (let ax = 0; ax <= WIDTH - BASE_SIZE; ax++) {
        if (canPlace(grid, ax, ay) && !seen.has(`${ax},${ay}`)) return true;
      }
    }
    return false;
  }

  function layoutOk(grid, zone) {
    for (const key of zone) {
      const [x, y] = key.split(",").map(Number);
      if (grid[y][x] === TILE.WALL) return false;
    }
    if (!wallsTileAs2x1(grid) || !wallsAreOneThick(grid)) return false;
    if (narrowGaps(grid) || smallComponent(grid) || straightOpen(grid) || !centerOk(grid)) return false;
    if (floorSealed(grid, zone) || unitUnreachable(grid)) return false;
    return cornerRoute(grid, [0, 0], [WIDTH - BASE_SIZE, 0], 0, 13) && cornerRoute(grid, [0, HEIGHT - BASE_SIZE], [WIDTH - BASE_SIZE, HEIGHT - BASE_SIZE], 18, 31);
  }

  function sideTouch(grid, cells) {
    const marked = new Set(cells.map(([x, y]) => `${x},${y}`));
    for (const [x, y] of cells) {
      for (const dx of [-1, 1]) {
        const nx = x + dx;
        if (nx >= 0 && nx < WIDTH && grid[y][nx] === TILE.WALL && !marked.has(`${nx},${y}`)) return true;
      }
    }
    return false;
  }

  function tryBrick(grid, zone, cells, clean) {
    const uniq = [];
    const seen = new Set();
    for (const cell of cells) {
      const key = cell.join(",");
      if (!seen.has(key)) {
        seen.add(key);
        uniq.push(cell);
      }
    }
    if (uniq.some(([x, y]) => zone.has(`${x},${y}`) || !inBounds(x, y) || grid[y][x] === TILE.WALL)) return false;
    if (clean && sideTouch(grid, uniq)) return false;
    for (const [x, y] of uniq) grid[y][x] = TILE.WALL;
    if (layoutOk(grid, zone) && wallCount(grid) <= 180) return true;
    for (const [x, y] of uniq) grid[y][x] = TILE.FLOOR;
    return false;
  }

  function shuffle(rng, items) {
    const out = items.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rng() * (i + 1));
      const tmp = out[i];
      out[i] = out[j];
      out[j] = tmp;
    }
    return out;
  }

  function cloneGrid(grid) {
    return grid.map((row) => Uint8Array.from(row));
  }

  function densify(grid, zone, seed, target = 152, salt = 123) {
    const rng = makeRng((seed + salt) >>> 0);
    const vertical = [];
    for (let y = 1; y < HEIGHT - 2; y++) for (let x = PLAY_X0; x < 14; x++) vertical.push([x, y]);
    const shuffledVertical = shuffle(rng, vertical);
    for (const clean of [true, false]) {
      for (const [x, y] of shuffledVertical) {
        if (wallCount(grid) >= target) return;
        tryBrick(grid, zone, [
          [x, y],
          [x, y + 1],
          [WIDTH - 1 - x, y],
          [WIDTH - 1 - x, y + 1],
        ], clean);
      }
    }
    const horizontal = [];
    for (let y = 1; y < HEIGHT - 1; y++) for (let x = PLAY_X0; x < 15; x++) horizontal.push([x, y]);
    const shuffledHorizontal = shuffle(rng, horizontal);
    for (const clean of [true, false]) {
      for (const [x, y] of shuffledHorizontal) {
        if (wallCount(grid) >= target) return;
        tryBrick(grid, zone, [
          [x, y],
          [x + 1, y],
          [WIDTH - 2 - x, y],
          [WIDTH - 1 - x, y],
        ], clean);
      }
    }
  }

  function buildArena(grid, rng, budget, zone, themeLabel) {
    if (themeLabel === "Карманы") coversPockets(grid, rng, budget, zone);
    else if (themeLabel === "Ступени") coversSteps(grid, rng, budget, zone);
    else coversCorridors(grid, rng, budget, zone);
  }

  function wallCells(grid) {
    const walls = [];
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) if (grid[y][x] === TILE.WALL) walls.push([x, y]);
    }
    return walls;
  }

  function canTile(remaining) {
    if (remaining.size === 0) return true;
    const first = [...remaining]
      .map((key) => key.split(",").map(Number))
      .sort((a, b) => a[1] - b[1] || a[0] - b[0])[0];
    const [x, y] = first;
    for (const [nx, ny] of [
      [x + 1, y],
      [x, y + 1],
    ]) {
      const key = `${nx},${ny}`;
      if (!remaining.has(key)) continue;
      const nxt = new Set(remaining);
      nxt.delete(`${x},${y}`);
      nxt.delete(key);
      if (canTile(nxt)) return true;
    }
    return false;
  }

  function wallsTileAs2x1(grid) {
    return canTile(new Set(wallCells(grid).map(([x, y]) => `${x},${y}`)));
  }

  function wallsAreOneThick(grid) {
    for (let y = 0; y < HEIGHT - 1; y++) {
      for (let x = 0; x < WIDTH - 1; x++) {
        if (
          grid[y][x] === TILE.WALL &&
          grid[y][x + 1] === TILE.WALL &&
          grid[y + 1][x] === TILE.WALL &&
          grid[y + 1][x + 1] === TILE.WALL
        ) {
          return false;
        }
      }
    }
    return true;
  }

  function enforceWalls(grid, zone) {
    for (const key of zone) {
      const [x, y] = key.split(",").map(Number);
      if (inBounds(x, y) && grid[y][x] === TILE.WALL) grid[y][x] = TILE.FLOOR;
    }
    let changed = true;
    while (changed) {
      changed = false;
      const walls = wallCells(grid);
      const set = new Set(walls.map(([x, y]) => `${x},${y}`));
      for (const [x, y] of walls) {
        const paired =
          set.has(`${x + 1},${y}`) || set.has(`${x - 1},${y}`) || set.has(`${x},${y + 1}`) || set.has(`${x},${y - 1}`);
        if (!paired) {
          grid[y][x] = TILE.FLOOR;
          changed = true;
        }
      }
      if (!wallsAreOneThick(grid)) {
        for (let y = 0; y < HEIGHT - 1; y++) {
          for (let x = 0; x < WIDTH - 1; x++) {
            if (
              grid[y][x] === TILE.WALL &&
              grid[y][x + 1] === TILE.WALL &&
              grid[y + 1][x] === TILE.WALL &&
              grid[y + 1][x + 1] === TILE.WALL
            ) {
              grid[y][x] = TILE.FLOOR;
              changed = true;
            }
          }
        }
      }
      if (!wallsTileAs2x1(grid)) {
        const left = wallCells(grid);
        if (left.length) {
          left.sort((a, b) => a[1] - b[1] || a[0] - b[0]);
          const [x, y] = left[0];
          grid[y][x] = TILE.FLOOR;
          changed = true;
        }
      }
    }
  }

  function footPrint(ax, ay) {
    const out = [];
    for (let dy = 0; dy < BASE_SIZE; dy++) {
      for (let dx = 0; dx < BASE_SIZE; dx++) out.push([ax + dx, ay + dy]);
    }
    return out;
  }

  function canPlace(grid, ax, ay) {
    return footPrint(ax, ay).every(([x, y]) => inBounds(x, y) && (grid[y][x] === TILE.FLOOR || grid[y][x] === TILE.SPAWN));
  }

  function spawnStarts(grid, side) {
    const zone = spawnSet();
    const xs =
      side === "left"
        ? Array.from({ length: WIDTH >> 1 }, (_, i) => i)
        : Array.from({ length: WIDTH >> 1 }, (_, i) => (WIDTH >> 1) + i);
    const out = [];
    for (let ay = 0; ay <= HEIGHT - BASE_SIZE; ay++) {
      for (const ax of xs) {
        if (!footPrint(ax, ay).every(([cx, cy]) => zone.has(`${cx},${cy}`))) continue;
        if (canPlace(grid, ax, ay)) out.push([ax, ay]);
      }
    }
    return out;
  }

  function bfsUnit(grid) {
    const starts = spawnStarts(grid, "left");
    const goals = new Set(spawnStarts(grid, "right").map((p) => p.join(",")));
    const q = [];
    const seen = new Set();
    for (const [ax, ay] of starts) {
      seen.add(`${ax},${ay}`);
      q.push([ax, ay, 0]);
    }
    let qi = 0;
    while (qi < q.length) {
      const [ax, ay, d] = q[qi++];
      if (goals.has(`${ax},${ay}`)) return d;
      for (const [dx, dy] of [
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1],
      ]) {
        const nax = ax + dx;
        const nay = ay + dy;
        if (!canPlace(grid, nax, nay)) continue;
        const k = `${nax},${nay}`;
        if (seen.has(k)) continue;
        seen.add(k);
        q.push([nax, nay, d + 1]);
      }
    }
    return null;
  }

  function countWalls(grid) {
    let n = 0;
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) if (grid[y][x] === TILE.WALL) n++;
    }
    return n;
  }

  function pickTheme(seed) {
    return ARENA_THEMES[seed % 3] ?? ARENA_THEMES[0];
  }

  function markSpawn(grid) {
    for (const [x, y] of spawnCells()) {
      if (grid[y][x] === TILE.FLOOR) grid[y][x] = TILE.SPAWN;
    }
  }

  function validateWalls(grid, zone) {
    const issues = [];
    if (!wallsTileAs2x1(grid)) issues.push("walls_not_2x1_bricks");
    if (!wallsAreOneThick(grid)) issues.push("walls_thicker_than_1");
    return issues;
  }

  function buildOnce(wallBudget, seed, themeLabel) {
    const rng = makeRng(seed);
    const grid = emptyGrid();
    const budget = { left: wallBudget };
    const zone = spawnSet();
    buildArena(grid, rng, budget, zone, themeLabel);
    enforceWalls(grid, zone);
    const base = cloneGrid(grid);
    let chosen = grid;
    for (const salt of [123, 0, 14, 21, 84, 182]) {
      const next = cloneGrid(base);
      densify(next, zone, seed, 152, salt);
      if (layoutOk(next, zone) && wallCount(next) >= 150) {
        chosen = next;
        break;
      }
      if (wallCount(next) > wallCount(chosen)) chosen = next;
    }
    grid.splice(0, grid.length, ...chosen);
    markSpawn(grid);
    const baseSteps = bfsUnit(grid);
    return {
      grid,
      seed,
      mapType: MapType.ARENA,
      mapLabel: MAP_LABEL.arena,
      wallsUsed: countWalls(grid),
      wallBudget,
      deploy: DeployLayout.CORNERS,
      deployLabel: DEPLOY_LABELS.corners_4,
      themeLabel,
      analysis: {
        baseConnected: baseSteps != null,
        basePathSteps: baseSteps ?? -1,
        playNotes: [
          "Арена 32×32: два прохода с преградами, зеркало лево/право, стены 2×1.",
          baseSteps != null ? `Путь 4×4: ~${baseSteps} шагов.` : "Нет пути 4×4.",
        ],
      },
    };
  }

  function generateMap({ mapType, wallBudget = DEFAULT_WALL_BUDGET, seed = 0 }) {
    const themeLabel = pickTheme(seed >>> 0)[0];
    let best = null;
    for (let attempt = 0; attempt < 8; attempt++) {
      const s = (seed + attempt * 991) >>> 0;
      const res = buildOnce(wallBudget, s, themeLabel);
      if (res.analysis.baseConnected && validateWalls(res.grid, spawnSet()).length === 0) {
        best = res;
        break;
      }
    }
    const out = best ?? buildOnce(wallBudget, seed >>> 0, themeLabel);
    out.seed = seed >>> 0;
    return out;
  }

  const COLORS = {
    [TILE.FLOOR]: "#3a3f47",
    [TILE.WALL]: "#a8adb5",
    [TILE.SPAWN]: "#3d6b52",
  };

  function drawStudGrid(ctx, cellPx) {
    const r = Math.max(2, cellPx * 0.17);
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) {
        const px = x * cellPx;
        const py = y * cellPx;
        ctx.strokeStyle = "rgba(0, 0, 0, 0.28)";
        ctx.strokeRect(px + 0.5, py + 0.5, cellPx - 1, cellPx - 1);
        const cx = px + cellPx / 2;
        const cy = py + cellPx / 2;
        ctx.fillStyle = "rgba(15, 17, 20, 0.38)";
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(255, 255, 255, 0.08)";
        ctx.beginPath();
        ctx.arc(cx - 0.4, cy - 0.4, Math.max(1, r * 0.35), 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  function drawMap(canvas, result, cellPx = EXPORT_CELL_PX) {
    const { grid } = result;
    canvas.width = WIDTH * cellPx;
    canvas.height = HEIGHT * cellPx;
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) {
        const t = grid[y][x];
        ctx.fillStyle = COLORS[t] ?? "#3a3f47";
        ctx.fillRect(x * cellPx, y * cellPx, cellPx, cellPx);
      }
    }
    drawStudGrid(ctx, cellPx);
    ctx.strokeStyle = "rgba(231, 195, 90, 0.9)";
    ctx.lineWidth = Math.max(2, cellPx / 6);
    const lw = ctx.lineWidth;
    ctx.strokeRect(lw / 2, lw / 2, WIDTH * cellPx - lw, HEIGHT * cellPx - lw);
  }

  window.LegoMapEngine = {
    TILE,
    MapType,
    WIDTH,
    HEIGHT,
    EXPORT_CELL_PX,
    DEFAULT_WALL_BUDGET,
    parseSeedInput,
    generateMap,
    drawMap,
  };
})();
