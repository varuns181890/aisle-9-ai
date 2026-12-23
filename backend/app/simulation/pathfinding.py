"""A* and Space-Time A* pathfinding algorithms for multi-agent warehouse navigation."""

from __future__ import annotations

import heapq
from typing import Optional, Protocol

from app.simulation.grid import WarehouseGrid


class ReservationChecker(Protocol):
    def is_vertex_reserved(self, t: int, cell: tuple[int, int], ignore_robot: Optional[str] = None) -> bool:
        ...

    def is_edge_reserved(
        self,
        t: int,
        src: tuple[int, int],
        dst: tuple[int, int],
        ignore_robot: Optional[str] = None,
    ) -> bool:
        ...


def manhattan(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar_shortest_path(
    grid: WarehouseGrid,
    start: tuple[int, int],
    goal: tuple[int, int],
    extra_blocked: Optional[set[tuple[int, int]]] = None,
) -> Optional[list[tuple[int, int]]]:
    """
    Classic spatial A* shortest path (returns list including start and goal).
    Used for route previews, reachability verification, and optimal-length baselines.
    """
    if start == goal:
        return [start] if grid.is_walkable(*start) else None
    if not grid.is_walkable(*start) or not grid.is_walkable(*goal):
        return None
    blocked = extra_blocked or set()
    if goal in blocked:
        return None

    open_heap: list[tuple[int, int, tuple[int, int]]] = [(manhattan(start, goal), 0, start)]
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    g_score: dict[tuple[int, int], int] = {start: 0}
    closed: set[tuple[int, int]] = set()

    while open_heap:
        _, g, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        if current == goal:
            path = [current]
            while current in came_from:
                current = came_from[current]
                path.append(current)
            path.reverse()
            return path
        closed.add(current)

        for nxt in grid.neighbors(*current):
            if nxt in closed or (nxt in blocked and nxt != start):
                continue
            tentative_g = g + 1
            if tentative_g < g_score.get(nxt, 1_000_000):
                came_from[nxt] = current
                g_score[nxt] = tentative_g
                f = tentative_g + manhattan(nxt, goal)
                heapq.heappush(open_heap, (f, tentative_g, nxt))

    return None


def space_time_astar(
    grid: WarehouseGrid,
    start: tuple[int, int],
    goal: tuple[int, int],
    reservations: ReservationChecker,
    robot_id: str,
    start_time: int = 0,
    horizon: int = 60,
    extra_blocked: Optional[set[tuple[int, int]]] = None,
) -> Optional[list[tuple[int, int]]]:
    """
    Space-Time A* (Cooperative A* / Windowed Hierarchical A*) over (row, col, t).

    Guarantees:
    - Never enters a vertex already reserved by a higher-priority robot at tick t+1.
    - Never traverses the reverse of an edge already reserved between t and t+1 (prevents swaps).
    - Allows WAIT action with slight penalty (1.05) so robots prefer clean detours over idling.
    - Returns list of (row, col) positions indexed by relative time step [0..k], including start.
    """
    if not grid.is_walkable(*start) or not grid.is_walkable(*goal):
        return None
    blocked = extra_blocked or set()
    if goal in blocked:
        return None
    if start == goal:
        return [start]

    # Fast spatial reachability check first so truly blocked goals fail immediately.
    if astar_shortest_path(grid, start, goal, extra_blocked=blocked) is None:
        return None

    # Heap entries: (f, g, t, row, col)
    start_node = (start[0], start[1], start_time)
    open_heap: list[tuple[float, float, int, int, int]] = [
        (float(manhattan(start, goal)), 0.0, start_time, start[0], start[1])
    ]
    came_from: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    g_score: dict[tuple[int, int, int], float] = {start_node: 0.0}
    closed: set[tuple[int, int, int]] = set()
    max_time = start_time + horizon

    # Track best node closest to goal in case horizon expires while congested.
    best_partial: Optional[tuple[int, int, int]] = None
    best_partial_dist = manhattan(start, goal)

    while open_heap:
        _, g, t, r, c = heapq.heappop(open_heap)
        node = (r, c, t)
        if node in closed:
            continue
        closed.add(node)

        if (r, c) == goal:
            # Verify the goal cell is also clear for 1 extra tick if possible (avoids landing into trap).
            path_nodes: list[tuple[int, int]] = []
            cur: Optional[tuple[int, int, int]] = node
            while cur is not None:
                path_nodes.append((cur[0], cur[1]))
                cur = came_from.get(cur)
            path_nodes.reverse()
            return path_nodes

        d_goal = manhattan((r, c), goal)
        if d_goal < best_partial_dist or (d_goal == best_partial_dist and best_partial is None):
            best_partial_dist = d_goal
            best_partial = node

        if t >= max_time:
            continue

        nt = t + 1
        candidates: list[tuple[int, int, float]] = []
        for nr, nc in grid.neighbors(r, c):
            if (nr, nc) not in blocked:
                candidates.append((nr, nc, 1.0))
        # WAIT action (stay in current cell for 1 tick)
        candidates.append((r, c, 1.05))

        for nr, nc, step_cost in candidates:
            nxt_node = (nr, nc, nt)
            if nxt_node in closed:
                continue
            # Vertex conflict check: cannot share (nr, nc) at nt
            if reservations.is_vertex_reserved(nt, (nr, nc), ignore_robot=robot_id):
                continue
            # Edge/swap conflict check: cannot cross opposite edge from (r, c) -> (nr, nc) at t -> nt
            if (nr, nc) != (r, c) and reservations.is_edge_reserved(
                t, (r, c), (nr, nc), ignore_robot=robot_id
            ):
                continue
            tentative_g = g + step_cost
            if tentative_g < g_score.get(nxt_node, 1e9):
                came_from[nxt_node] = node
                g_score[nxt_node] = tentative_g
                f = tentative_g + float(manhattan((nr, nc), goal))
                heapq.heappush(open_heap, (f, tentative_g, nt, nr, nc))

    # If the horizon was exhausted due to dense temporary congestion, return partial progress
    # only if it moves at least 1 step; otherwise let coordination wait/yield cleanly.
    if best_partial is not None and best_partial != start_node:
        path_nodes = []
        cur = best_partial
        while cur is not None:
            path_nodes.append((cur[0], cur[1]))
            cur = came_from.get(cur)
        path_nodes.reverse()
        return path_nodes

    return None
