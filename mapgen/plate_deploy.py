"""Деплой: полосы 4 stud у левого и правого края (32×32)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

WIDTH = 32
HEIGHT = 32
EDGE_DEPTH = 4
BASE_SIZE = 4


class DeployLayout(StrEnum):
    EDGES = "edges_4"


@dataclass
class DeploySpec:
    layout: DeployLayout = DeployLayout.EDGES


DEPLOY_LABELS = {DeployLayout.EDGES: "Полосы 4 stud у краёв"}


def spawn_cells(_spec: DeploySpec | None = None) -> list[tuple[int, int]]:
    cells: list[tuple[int, int]] = []
    for y in range(HEIGHT):
        for x in range(EDGE_DEPTH):
            cells.append((x, y))
        for x in range(WIDTH - EDGE_DEPTH, WIDTH):
            cells.append((x, y))
    return cells


def pick_deploy(_seed: int) -> DeploySpec:
    return DeploySpec()


def spawn_anchor_unit(_spec: DeploySpec) -> tuple[int, int, int, int]:
    return 2, HEIGHT // 2, WIDTH - 3, HEIGHT // 2