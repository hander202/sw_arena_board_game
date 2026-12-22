"""Деплой: квадраты 4×4 в углах пластины 32×32."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

WIDTH = 32
HEIGHT = 32
EDGE_DEPTH = 4
BASE_SIZE = 4


class DeployLayout(StrEnum):
    CORNERS = "corners_4"


@dataclass
class DeploySpec:
    layout: DeployLayout = DeployLayout.CORNERS


DEPLOY_LABELS = {DeployLayout.CORNERS: "Квадраты 4×4 в углах"}


def spawn_cells(_spec: DeploySpec | None = None) -> list[tuple[int, int]]:
    cells: list[tuple[int, int]] = []
    for y0 in (0, HEIGHT - BASE_SIZE):
        for x0 in (0, WIDTH - BASE_SIZE):
            for y in range(y0, y0 + BASE_SIZE):
                for x in range(x0, x0 + BASE_SIZE):
                    cells.append((x, y))
    return cells


def pick_deploy(_seed: int) -> DeploySpec:
    return DeploySpec()


def spawn_anchor_unit(_spec: DeploySpec) -> tuple[int, int, int, int]:
    return 1, 1, WIDTH - 2, 1
