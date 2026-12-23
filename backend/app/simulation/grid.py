"""Warehouse grid topology, fixed industrial layout, zones, and obstacle management."""

from __future__ import annotations

from collections import deque
from typing import Optional

from app.models.domain import Obstacle, ObstacleType, Station


DEFAULT_ROWS = 14
DEFAULT_COLS = 16


def build_default_stations() -> list[Station]:
    return [
        Station(
            id="STATION_A",
            name="Packing Station A",
            short_code="A",
            row=12,
            col=2,
            kind="PACKING",
            color="#22c55e",
        ),
        Station(
            id="STATION_B",
            name="Packing Station B",
            short_code="B",
            row=12,
            col=13,
            kind="PACKING",
            color="#3b82f6",
        ),
        Station(
            id="STATION_C",
            name="Zone C · Packing Dock",
            short_code="C",
            row=2,
            col=13,
            kind="ZONE",
            color="#a855f7",
        ),
    ]


def build_named_zones() -> dict[str, tuple[int, int, str]]:
    """Canonical natural-language aliases mapped to (row, col, display_label)."""
    return {
        "station a": (12, 2, "Packing Station A"),
        "packing station a": (12, 2, "Packing Station A"),
        "zone a": (12, 2, "Packing Station A"),
        "dock a": (12, 2, "Packing Station A"),
        "station b": (12, 13, "Packing Station B"),
        "packing station b": (12, 13, "Packing Station B"),
        "zone b": (12, 13, "Packing Station B"),
        "dock b": (12, 13, "Packing Station B"),
        "station c": (2, 13, "Zone C · Packing Dock"),
        "packing station c": (2, 13, "Zone C · Packing Dock"),
        "zone c": (2, 13, "Zone C · Packing Dock"),
        "dock c": (2, 13, "Zone C · Packing Dock"),
        "zone d": (1, 1, "Zone D · North-West Bay"),
        "staging": (1, 1, "Zone D · North-West Bay"),
        "aisle 9": (6, 7, "Aisle 9 Center"),
        "charging": (12, 8, "South Charging Bay"),
    }


def build_aisle_labels() -> list[dict[str, object]]:
    return [
        {"label": "AISLE 1", "row": 4, "col": 2.5},
        {"label": "AISLE 4", "row": 4, "col": 6.5},
        {"label": "AISLE 7", "row": 4, "col": 10.5},
        {"label": "AISLE 9", "row": 6.5, "col": 7.0, "highlight": True},
        {"label": "MAIN CROSSWAY", "row": 5.0, "col": 13.0},
        {"label": "SOUTH DOCK WAY", "row": 11.5, "col": 7.5},
    ]


def build_default_rack_cells() -> list[tuple[int, int, ObstacleType, str]]:
    """
    Industrial double-sided rack layout (14 rows x 16 cols).

    Key design properties:
    - Narrow 1-cell vertical corridor at (row 6..7, col 7) is AISLE 9: creates authentic
      head-on conflict resolution & rerouting around col 4 or col 10 when blocked!
    - Cells (10,4), (5,8), (6,7), (12,2), (12,13), (2,13) are ALL walkable so every
      required NL command works directly out of the box.
    """
    items: list[tuple[int, int, ObstacleType, str]] = []

    rack_groups: list[tuple[list[int], list[int], str]] = [
        ([2, 3], [2, 3], "Rack A"),
        ([2, 3], [6, 7], "Rack B"),
        ([2, 3], [10, 11], "Rack C"),
        ([6, 7], [2, 3], "Rack D"),
        ([6, 7], [5, 6], "Rack A9-W"),
        ([6, 7], [8, 9], "Rack A9-E"),
        ([6, 7], [11, 12], "Rack E"),
        ([9, 10], [6, 7], "Rack F"),
        ([9, 10], [10, 11], "Rack G"),
    ]
    for rows, cols, name in rack_groups:
        for r in rows:
            for c in cols:
                items.append((r, c, ObstacleType.RACK, f"{name} ({r},{c})"))

    # Fixed structural warehouse pillars along non-blocking bays
    items.append((1, 4, ObstacleType.PILLAR, "Steel Pillar N1"))
    items.append((11, 10, ObstacleType.PILLAR, "Steel Pillar S1"))
    return items


class WarehouseGrid:
    """Grid representation supporting static racks and runtime dynamic obstacles."""

    def __init__(self, rows: int = DEFAULT_ROWS, cols: int = DEFAULT_COLS) -> None:
        self.rows = rows
        self.cols = cols
        self.stations: list[Station] = build_default_stations()
        self.station_map: dict[str, Station] = {s.id: s for s in self.stations}
        self.named_zones = build_named_zones()
        self.aisle_labels = build_aisle_labels()
        self.obstacles: dict[tuple[int, int], Obstacle] = {}
        self._obs_seq = 0
        self._load_fixed_obstacles()

    def _load_fixed_obstacles(self) -> None:
        for r, c, obs_type, label in build_default_rack_cells():
            self._obs_seq += 1
            self.obstacles[(r, c)] = Obstacle(
                id=f"OBS-FIX-{self._obs_seq:03d}",
                row=r,
                col=c,
                obstacle_type=obs_type,
                dynamic=False,
                label=label,
            )

    def reset_dynamic_obstacles(self) -> int:
        to_remove = [key for key, obs in self.obstacles.items() if obs.dynamic]
        for key in to_remove:
            del self.obstacles[key]
        return len(to_remove)

    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.rows and 0 <= col < self.cols

    def is_blocked(self, row: int, col: int) -> bool:
        return (row, col) in self.obstacles

    def is_walkable(self, row: int, col: int) -> bool:
        return self.in_bounds(row, col) and not self.is_blocked(row, col)

    def is_station_cell(self, row: int, col: int) -> Optional[Station]:
        for s in self.stations:
            if s.row == row and s.col == col:
                return s
        return None

    def get_obstacle(self, row: int, col: int) -> Optional[Obstacle]:
        return self.obstacles.get((row, col))

    def neighbors(self, row: int, col: int) -> list[tuple[int, int]]:
        result: list[tuple[int, int]] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = row + dr, col + dc
            if self.is_walkable(nr, nc):
                result.append((nr, nc))
        return result

    def add_dynamic_obstacle(
        self,
        row: int,
        col: int,
        obstacle_type: ObstacleType = ObstacleType.PALLET,
        label: str = "",
    ) -> tuple[Optional[Obstacle], Optional[str]]:
        if not self.in_bounds(row, col):
            return None, f"Coordinate ({row}, {col}) is outside warehouse bounds (rows 0-{self.rows - 1}, cols 0-{self.cols - 1})."
        existing = self.obstacles.get((row, col))
        if existing is not None:
            kind = "fixed structure" if not existing.dynamic else "dynamic obstacle"
            return None, f"Cell ({row}, {col}) is already occupied by {kind} '{existing.label or existing.obstacle_type.value}'."
        station = self.is_station_cell(row, col)
        if station is not None:
            return None, f"Cannot block {station.name} at ({row}, {col})."
        self._obs_seq += 1
        obs = Obstacle(
            id=f"OBS-DYN-{self._obs_seq:03d}",
            row=row,
            col=col,
            obstacle_type=obstacle_type,
            dynamic=True,
            label=label or f"{obstacle_type.value.title()} ({row},{col})",
        )
        self.obstacles[(row, col)] = obs
        return obs, None

    def remove_dynamic_obstacle(self, row: int, col: int) -> tuple[Optional[Obstacle], Optional[str]]:
        obs = self.obstacles.get((row, col))
        if obs is None:
            return None, f"No obstacle found at ({row}, {col})."
        if not obs.dynamic:
            return None, f"Cannot remove fixed warehouse structure '{obs.label}' at ({row}, {col})."
        del self.obstacles[(row, col)]
        return obs, None

    def find_nearest_walkable(
        self,
        row: int,
        col: int,
        exclude: Optional[set[tuple[int, int]]] = None,
    ) -> Optional[tuple[int, int]]:
        """BFS for nearest walkable cell excluding given occupied/reserved cells."""
        excluded = exclude or set()
        if not self.in_bounds(row, col):
            return None
        visited: set[tuple[int, int]] = {(row, col)}
        queue: deque[tuple[int, int]] = deque([(row, col)])
        while queue:
            cr, cc = queue.popleft()
            if self.is_walkable(cr, cc) and (cr, cc) not in excluded:
                return (cr, cc)
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = cr + dr, cc + dc
                if self.in_bounds(nr, nc) and (nr, nc) not in visited:
                    if not self.is_blocked(nr, nc):
                        visited.add((nr, nc))
                        queue.append((nr, nc))
        return None

    def resolve_zone(self, text: str) -> Optional[tuple[int, int, str]]:
        key = text.strip().lower()
        return self.named_zones.get(key)

    def walkable_count(self) -> int:
        return (self.rows * self.cols) - len(self.obstacles)

    def all_obstacles(self) -> list[Obstacle]:
        return sorted(self.obstacles.values(), key=lambda o: (o.dynamic, o.row, o.col))
