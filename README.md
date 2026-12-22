# sw_arena_board_game

Настольный скирмиш на пластине LEGO 32×32: правила (`game.html`), генератор карт (`map-generator.html`) со стенами 2×1 и сеткой stud, движок Python (`mapgen/`).

Папка проекта на диске должна называться `sw_arena_board_game` (см. `scripts/rename-project-folder.ps1`, если ещё `lego_star_wars`).

## Быстрый старт

- Открыть `map-generator.html` в браузере (сид по умолчанию **31111**).
- Правила: `game.html`.
- Тесты: `python -m pytest mapgen/tests -q`