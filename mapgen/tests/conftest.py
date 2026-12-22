"""Общие наборы сидов: smoke — быстрый прогон, slow — полный в test_engine/test_wall_rules."""

SMOKE_SEEDS = (0, 7, 13, 19)
SLOW_SEEDS = tuple(range(28))
BRICK_LAW_SMOKE = (11, 22, 33, 44)
BRICK_LAW_SLOW = tuple(range(12))
VISUAL_ARENA_SEED = 31111