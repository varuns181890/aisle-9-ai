"""Deterministic natural-language command interpreter with strict validation."""

from __future__ import annotations

import re
from typing import Optional

from app.config import settings
from app.models.domain import (
    CommandIntentType,
    GridCell,
    ObstacleType,
    ParsedCommand,
    Robot,
    RobotState,
    TaskPriority,
)
from app.simulation.grid import WarehouseGrid
from app.simulation.pathfinding import astar_shortest_path


_CTRL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_ROBOT_RE = re.compile(r"\b(?:robot|amr|bot|r)\s*[-#]?\s*(\d+)\b", re.IGNORECASE)
_PARCEL_RE = re.compile(r"\b(?:parcel|package|box)\s*[-#]?\s*(p\d+|\d+)\b", re.IGNORECASE)
_ROW_COL_RE = re.compile(
    r"row\s*(\d+)\s*[,;:\s]*(?:and\s+)?(?:col(?:umn)?|c)\s*(\d+)",
    re.IGNORECASE,
)
_PAREN_PAIR_RE = re.compile(r"\(\s*(\d+)\s*,\s*(\d+)\s*\)")
_PLAIN_PAIR_RE = re.compile(r"\bat\s+(\d+)\s*,\s*(\d+)\b", re.IGNORECASE)
_ZONE_RE = re.compile(
    r"\b(packing\s+station\s+[abc]|station\s+[abc]|zone\s+[abcd]|dock\s+[abc]|aisle\s*9|charging|staging)\b",
    re.IGNORECASE,
)


def sanitize_command(raw: str) -> str:
    cleaned = _CTRL_CHARS.sub(" ", raw or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[: settings.max_command_length]


def _extract_all_coordinates(text: str) -> list[tuple[int, int]]:
    matches: list[tuple[int, tuple[int, int]]] = []
    for m in _ROW_COL_RE.finditer(text):
        matches.append((m.start(), (int(m.group(1)), int(m.group(2)))))
    for m in _PAREN_PAIR_RE.finditer(text):
        pos = (int(m.group(1)), int(m.group(2)))
        if not any(abs(m.start() - idx) < 4 for idx, _ in matches):
            matches.append((m.start(), pos))
    if not matches:
        for m in _PLAIN_PAIR_RE.finditer(text):
            matches.append((m.start(), (int(m.group(1)), int(m.group(2)))))
    matches.sort(key=lambda item: item[0])
    return [pair for _, pair in matches]


def _extract_robot_id(text: str, robots: dict[str, Robot]) -> tuple[Optional[str], Optional[str]]:
    match = _ROBOT_RE.search(text)
    if not match:
        return None, None
    num = match.group(1)
    candidate = f"R{num}"
    if candidate in robots:
        return candidate, None
    return None, f"Robot '{num}' does not exist. Available robots: {', '.join(sorted(robots.keys()))}."


def _extract_priority(text: str) -> TaskPriority:
    low = text.lower()
    if any(k in low for k in ("urgent", "critical", "emergency", "asap", "priority 1")):
        return TaskPriority.CRITICAL
    if any(k in low for k in ("high priority", "important", "fast", "express")):
        return TaskPriority.HIGH
    if any(k in low for k in ("low priority", "whenever", "later")):
        return TaskPriority.LOW
    return TaskPriority.NORMAL


def _extract_obstacle_type(text: str) -> ObstacleType:
    low = text.lower()
    if "spill" in low or "water" in low or "oil" in low:
        return ObstacleType.SPILL
    if "cone" in low:
        return ObstacleType.CONES
    if "barrier" in low or "barricade" in low or "blockade" in low:
        return ObstacleType.BARRIER
    return ObstacleType.PALLET


def _extract_zone(text: str, grid: WarehouseGrid) -> Optional[tuple[int, int, str]]:
    match = _ZONE_RE.search(text)
    if not match:
        return None
    return grid.resolve_zone(match.group(1))


def parse_command(
    raw_text: str,
    grid: WarehouseGrid,
    robots: dict[str, Robot],
    parcels: dict[str, object],
) -> ParsedCommand:
    """
    Parse natural language text into a validated, structured ParsedCommand.
    Never lets arbitrary text trigger unsafe simulation mutations.
    """
    sanitized = sanitize_command(raw_text)
    low = sanitized.lower()

    if not sanitized:
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text="",
            intent=CommandIntentType.UNKNOWN,
            valid=False,
            errors=["Command is empty. Try: 'Robot 1, pick the box from row 10, column 4 and deliver it to packing station A.'"],
            explanation="Empty command rejected.",
        )

    robot_id, robot_err = _extract_robot_id(sanitized, robots)
    coords = _extract_all_coordinates(sanitized)
    zone = _extract_zone(sanitized, grid)
    priority = _extract_priority(sanitized)

    def _reject(intent: CommandIntentType, errors: list[str], explanation: str) -> ParsedCommand:
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=intent,
            valid=False,
            robot_id=robot_id,
            priority=priority,
            errors=errors,
            explanation=explanation,
        )

    # ---- STOP / PAUSE ----
    if re.search(r"\b(stop|pause|halt|freeze)\b", low) and (
        "all" in low or "robot" in low or "simulation" in low or "warehouse" in low or "operation" in low
    ):
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.STOP_ALL,
            valid=True,
            explanation="Pause all autonomous robot operations safely.",
            structured_task={"action": "PAUSE_SIMULATION"},
        )

    # ---- RESUME / START ----
    if re.search(r"\b(resume|continue|unpause|start)\b", low) and (
        "all" in low or "robot" in low or "simulation" in low or "warehouse" in low or "operation" in low or len(low.split()) <= 3
    ):
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.RESUME_ALL,
            valid=True,
            explanation="Resume autonomous warehouse simulation operations.",
            structured_task={"action": "RESUME_SIMULATION"},
        )

    # ---- DEMO / RESET ----
    if re.search(r"\b(run|start|launch)\s+(the\s+)?demo\b", low):
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.RUN_DEMO,
            valid=True,
            explanation="Launch the repeatable Night Shift at Aisle 9 demonstration scenario.",
            structured_task={"action": "RUN_DEMO"},
        )
    if re.search(r"\breset\s+(the\s+)?(warehouse|simulation|grid)\b", low):
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.RESET_WAREHOUSE,
            valid=True,
            explanation="Reset warehouse grid, robots, parcels, and simulation metrics.",
            structured_task={"action": "RESET_WAREHOUSE"},
        )

    # ---- REMOVE OBSTACLE ----
    if re.search(r"\b(remove|clear|delete|unblock)\b", low) and re.search(
        r"\b(obstacle|pallet|spill|cone|barrier|block)\b", low
    ):
        if not coords:
            return _reject(
                CommandIntentType.REMOVE_OBSTACLE,
                ["Please specify the obstacle coordinates, e.g., 'Remove pallet at row 6, column 7.'"],
                "Missing coordinates for obstacle removal.",
            )
        r, c = coords[0]
        if not grid.in_bounds(r, c):
            return _reject(
                CommandIntentType.REMOVE_OBSTACLE,
                [f"Cell ({r}, {c}) is out of bounds (rows 0-{grid.rows - 1}, cols 0-{grid.cols - 1})."],
                "Obstacle removal coordinate out of bounds.",
            )
        obs = grid.get_obstacle(r, c)
        if obs is None:
            return _reject(
                CommandIntentType.REMOVE_OBSTACLE,
                [f"No obstacle currently exists at row {r}, column {c}."],
                "No obstacle found at specified cell.",
            )
        if not obs.dynamic:
            return _reject(
                CommandIntentType.REMOVE_OBSTACLE,
                [f"'{obs.label}' at ({r}, {c}) is a fixed warehouse structure and cannot be removed."],
                "Cannot remove fixed rack or pillar.",
            )
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.REMOVE_OBSTACLE,
            valid=True,
            obstacle_cell=GridCell(row=r, col=c),
            obstacle_type=obs.obstacle_type,
            explanation=f"Remove dynamic {obs.obstacle_type.value.lower()} at row {r}, column {c} and re-check blocked routes.",
            structured_task={"action": "REMOVE_OBSTACLE", "row": r, "col": c},
        )

    # ---- ADD OBSTACLE ----
    if re.search(r"\b(add|place|put|drop|insert|spawn|block)\b", low) and re.search(
        r"\b(obstacle|pallet|spill|cone|barrier|crate|box\s+at)\b", low
    ):
        obs_type = _extract_obstacle_type(sanitized)
        if not coords:
            return _reject(
                CommandIntentType.ADD_OBSTACLE,
                ["Please specify where to place the obstacle, e.g., 'Add a pallet at row 6, column 7.'"],
                "Missing coordinates for obstacle placement.",
            )
        r, c = coords[0]
        if not grid.in_bounds(r, c):
            return _reject(
                CommandIntentType.ADD_OBSTACLE,
                [f"Coordinate ({r}, {c}) is outside the warehouse grid (rows 0-{grid.rows - 1}, cols 0-{grid.cols - 1})."],
                "Obstacle coordinate out of bounds.",
            )
        if grid.is_blocked(r, c):
            return _reject(
                CommandIntentType.ADD_OBSTACLE,
                [f"Cell ({r}, {c}) already contains an obstacle."],
                "Cell already occupied by obstacle.",
            )
        station = grid.is_station_cell(r, c)
        if station is not None:
            return _reject(
                CommandIntentType.ADD_OBSTACLE,
                [f"Cannot place an obstacle on {station.name} at ({r}, {c})."],
                "Refused to block packing station.",
            )
        occupying = [rb.id for rb in robots.values() if rb.row == r and rb.col == c]
        if occupying:
            return _reject(
                CommandIntentType.ADD_OBSTACLE,
                [f"Cannot place obstacle at ({r}, {c}) because {occupying[0]} is currently occupying that cell."],
                "Refused to drop obstacle directly on a robot.",
            )
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.ADD_OBSTACLE,
            valid=True,
            obstacle_cell=GridCell(row=r, col=c),
            obstacle_type=obs_type,
            explanation=f"Place {obs_type.value.lower()} obstacle at row {r}, column {c} and reroute affected robots.",
            structured_task={
                "action": "ADD_OBSTACLE",
                "row": r,
                "col": c,
                "obstacle_type": obs_type.value,
            },
        )

    # ---- FIND SHORTEST ROUTE ----
    if re.search(r"\b(find|show|calculate|compute|shortest|route|path)\b", low) and not re.search(
        r"\b(pick|deliver|change|redirect|reroute)\b", low
    ):
        dest_tuple: Optional[tuple[int, int]] = None
        dest_label = ""
        start_tuple: Optional[tuple[int, int]] = None

        if robot_err:
            return _reject(CommandIntentType.FIND_ROUTE, [robot_err], "Unknown robot specified.")

        if robot_id:
            rb = robots[robot_id]
            start_tuple = (rb.row, rb.col)
        elif len(coords) >= 2:
            start_tuple = coords[0]
            dest_tuple = coords[1]
            dest_label = f"({dest_tuple[0]}, {dest_tuple[1]})"
        else:
            # Default to Robot 1 (or first idle robot) for route query
            first_rb = robots.get("R1") or next(iter(robots.values()))
            robot_id = first_rb.id
            start_tuple = (first_rb.row, first_rb.col)

        if dest_tuple is None:
            if zone is not None:
                dest_tuple = (zone[0], zone[1])
                dest_label = zone[2]
            elif coords:
                dest_tuple = coords[-1]
                dest_label = f"({dest_tuple[0]}, {dest_tuple[1]})"

        if dest_tuple is None:
            return _reject(
                CommandIntentType.FIND_ROUTE,
                ["Specify a destination zone or coordinate, e.g., 'Find the shortest available route to Zone C.'"],
                "Missing destination for route lookup.",
            )
        if not grid.is_walkable(*dest_tuple):
            return _reject(
                CommandIntentType.FIND_ROUTE,
                [f"Destination ({dest_tuple[0]}, {dest_tuple[1]}) is blocked or out of bounds."],
                "Destination cell is unreachable.",
            )

        assert start_tuple is not None
        path = astar_shortest_path(grid, start_tuple, dest_tuple)
        if path is None:
            return _reject(
                CommandIntentType.FIND_ROUTE,
                [f"No valid path currently exists from {start_tuple} to {dest_label or dest_tuple}."],
                "Route is currently blocked by obstacles.",
            )
        dist = max(0, len(path) - 1)
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.FIND_ROUTE,
            valid=True,
            robot_id=robot_id,
            destination=GridCell(row=dest_tuple[0], col=dest_tuple[1]),
            destination_label=dest_label,
            route_preview=[[p[0], p[1]] for p in path],
            route_distance=dist,
            explanation=(
                f"Shortest available A* route for {robot_id or start_tuple} to "
                f"{dest_label} is {dist} step(s)."
            ),
            structured_task={
                "action": "FIND_ROUTE",
                "start": list(start_tuple),
                "destination": list(dest_tuple),
                "distance": dist,
            },
        )

    # ---- REDIRECT / CHANGE DESTINATION ----
    if re.search(r"\b(change|redirect|reroute|reassign|divert|update)\b", low):
        if robot_err:
            return _reject(CommandIntentType.REDIRECT_ROBOT, [robot_err], "Unknown robot.")
        if not robot_id:
            return _reject(
                CommandIntentType.REDIRECT_ROBOT,
                ["Specify which robot to redirect, e.g., 'Change Robot 3 destination to station B.'"],
                "Missing robot identifier.",
            )
        dest_tuple = None
        dest_label = ""
        if zone is not None:
            dest_tuple = (zone[0], zone[1])
            dest_label = zone[2]
        elif coords:
            dest_tuple = coords[-1]
            dest_label = f"Row {dest_tuple[0]}, Col {dest_tuple[1]}"
        if dest_tuple is None:
            return _reject(
                CommandIntentType.REDIRECT_ROBOT,
                ["Specify the new destination, e.g., 'station B' or 'row 5, column 8'."],
                "Missing new destination.",
            )
        if not grid.is_walkable(*dest_tuple):
            return _reject(
                CommandIntentType.REDIRECT_ROBOT,
                [f"Destination ({dest_tuple[0]}, {dest_tuple[1]}) is blocked or out of bounds."],
                "New destination is not walkable.",
            )
        rb = robots[robot_id]
        path = astar_shortest_path(grid, (rb.row, rb.col), dest_tuple)
        if path is None:
            return _reject(
                CommandIntentType.REDIRECT_ROBOT,
                [f"No valid route from {robot_id} at ({rb.row},{rb.col}) to {dest_label}."],
                "Redirect blocked by obstacles.",
            )
        warnings = []
        if rb.state == RobotState.IDLE:
            warnings.append(f"{robot_id} is currently IDLE, so a direct MOVE task will be created to {dest_label}.")
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.REDIRECT_ROBOT,
            valid=True,
            robot_id=robot_id,
            destination=GridCell(row=dest_tuple[0], col=dest_tuple[1]),
            destination_label=dest_label,
            priority=priority,
            route_preview=[[p[0], p[1]] for p in path],
            route_distance=max(0, len(path) - 1),
            warnings=warnings,
            explanation=f"Redirect {robot_id} to {dest_label} ({dest_tuple[0]}, {dest_tuple[1]}) — {max(0, len(path) - 1)} steps.",
            structured_task={
                "action": "REDIRECT_ROBOT",
                "robot_id": robot_id,
                "destination": list(dest_tuple),
                "destination_label": dest_label,
            },
        )

    # ---- PICKUP & DELIVER ----
    if re.search(r"\b(pick|pickup|pick\s+up|fetch|collect|grab|deliver|bring|transport)\b", low):
        if robot_err:
            return _reject(CommandIntentType.PICKUP_DELIVER, [robot_err], "Unknown robot.")

        # Resolve pickup cell from explicit parcel ID or first coordinate
        pickup_tuple: Optional[tuple[int, int]] = None
        parcel_id: Optional[str] = None
        pm = _PARCEL_RE.search(sanitized)
        if pm:
            token = pm.group(1).upper()
            pid = token if token.startswith("P") else f"P{token}"
            if pid in parcels:
                parcel_id = pid
                pobj = parcels[pid]
                pickup_tuple = (int(getattr(pobj, "pickup_row")), int(getattr(pobj, "pickup_col")))

        if pickup_tuple is None and coords:
            pickup_tuple = coords[0]

        dest_tuple = None
        dest_label = ""
        if zone is not None:
            dest_tuple = (zone[0], zone[1])
            dest_label = zone[2]
        elif len(coords) >= 2:
            dest_tuple = coords[1]
            dest_label = f"Row {dest_tuple[0]}, Col {dest_tuple[1]}"

        errors: list[str] = []
        if pickup_tuple is None:
            errors.append("Missing pickup coordinate or parcel ID (e.g., 'from row 10, column 4').")
        elif not grid.is_walkable(*pickup_tuple):
            errors.append(f"Pickup cell ({pickup_tuple[0]}, {pickup_tuple[1]}) is blocked or out of bounds.")
        if dest_tuple is None:
            errors.append("Missing delivery destination (e.g., 'to packing station A').")
        elif not grid.is_walkable(*dest_tuple):
            errors.append(f"Destination cell ({dest_tuple[0]}, {dest_tuple[1]}) is blocked or out of bounds.")

        if errors:
            return _reject(CommandIntentType.PICKUP_DELIVER, errors, "Invalid pickup/delivery command parameters.")

        assert pickup_tuple is not None and dest_tuple is not None
        # Pick best available robot if omitted
        chosen_robot_id = robot_id
        warnings: list[str] = []
        if chosen_robot_id is None:
            idle_list = [r for r in robots.values() if r.state == RobotState.IDLE]
            pool = idle_list if idle_list else list(robots.values())
            chosen_robot = min(
                pool,
                key=lambda r: abs(r.row - pickup_tuple[0]) + abs(r.col - pickup_tuple[1]),
            )
            chosen_robot_id = chosen_robot.id
            warnings.append(f"No robot specified; auto-selected nearest robot {chosen_robot_id}.")
        else:
            rb = robots[chosen_robot_id]
            if rb.state != RobotState.IDLE:
                warnings.append(f"{chosen_robot_id} is currently {rb.state.value}; task will be queued safely after its current task.")

        leg1 = astar_shortest_path(grid, (robots[chosen_robot_id].row, robots[chosen_robot_id].col), pickup_tuple)
        leg2 = astar_shortest_path(grid, pickup_tuple, dest_tuple)
        if leg2 is None:
            return _reject(
                CommandIntentType.PICKUP_DELIVER,
                [f"No valid path from pickup ({pickup_tuple[0]}, {pickup_tuple[1]}) to {dest_label}."],
                "Delivery route blocked.",
            )
        preview = [[p[0], p[1]] for p in (leg1 or [])]
        if preview and leg2:
            preview.extend([[p[0], p[1]] for p in leg2[1:]])
        total_dist = (max(0, len(leg1) - 1) if leg1 else 0) + max(0, len(leg2) - 1)

        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.PICKUP_DELIVER,
            valid=True,
            robot_id=chosen_robot_id,
            parcel_id=parcel_id,
            pickup=GridCell(row=pickup_tuple[0], col=pickup_tuple[1]),
            destination=GridCell(row=dest_tuple[0], col=dest_tuple[1]),
            destination_label=dest_label,
            priority=priority,
            route_preview=preview,
            route_distance=total_dist,
            warnings=warnings,
            explanation=(
                f"Assign {chosen_robot_id}: pick parcel at ({pickup_tuple[0]}, {pickup_tuple[1]}) "
                f"and deliver to {dest_label} ({dest_tuple[0]}, {dest_tuple[1]}) [{total_dist} est. steps]."
            ),
            structured_task={
                "action": "PICKUP_DELIVER",
                "robot_id": chosen_robot_id,
                "parcel_id": parcel_id,
                "pickup": list(pickup_tuple),
                "destination": list(dest_tuple),
                "destination_label": dest_label,
                "priority": priority.value,
            },
        )

    # ---- MOVE / SEND ----
    if re.search(r"\b(send|move|go|navigate|dispatch|drive)\b", low):
        if robot_err:
            return _reject(CommandIntentType.MOVE_ROBOT, [robot_err], "Unknown robot.")
        if not robot_id:
            return _reject(
                CommandIntentType.MOVE_ROBOT,
                ["Specify which robot to move, e.g., 'Send Robot 2 to row 5, column 8.'"],
                "Missing robot identifier.",
            )
        dest_tuple = None
        dest_label = ""
        if coords:
            dest_tuple = coords[-1]
            dest_label = f"Row {dest_tuple[0]}, Col {dest_tuple[1]}"
        elif zone is not None:
            dest_tuple = (zone[0], zone[1])
            dest_label = zone[2]
        if dest_tuple is None:
            return _reject(
                CommandIntentType.MOVE_ROBOT,
                ["Specify a target cell or zone, e.g., 'Send Robot 2 to row 5, column 8.'"],
                "Missing target coordinate.",
            )
        if not grid.is_walkable(*dest_tuple):
            return _reject(
                CommandIntentType.MOVE_ROBOT,
                [f"Target cell ({dest_tuple[0]}, {dest_tuple[1]}) is blocked or out of bounds."],
                "Target coordinate is not walkable.",
            )
        rb = robots[robot_id]
        path = astar_shortest_path(grid, (rb.row, rb.col), dest_tuple)
        if path is None:
            return _reject(
                CommandIntentType.MOVE_ROBOT,
                [f"No valid path currently exists for {robot_id} from ({rb.row},{rb.col}) to ({dest_tuple[0]},{dest_tuple[1]})."],
                "Move route blocked.",
            )
        return ParsedCommand(
            raw_text=raw_text,
            sanitized_text=sanitized,
            intent=CommandIntentType.MOVE_ROBOT,
            valid=True,
            robot_id=robot_id,
            destination=GridCell(row=dest_tuple[0], col=dest_tuple[1]),
            destination_label=dest_label,
            priority=priority,
            route_preview=[[p[0], p[1]] for p in path],
            route_distance=max(0, len(path) - 1),
            explanation=f"Dispatch {robot_id} to {dest_label} ({dest_tuple[0]}, {dest_tuple[1]}) — {max(0, len(path) - 1)} steps.",
            structured_task={
                "action": "MOVE",
                "robot_id": robot_id,
                "destination": list(dest_tuple),
                "destination_label": dest_label,
                "priority": priority.value,
            },
        )

    return _reject(
        CommandIntentType.UNKNOWN,
        [
            "Could not interpret command. Supported actions: pickup & deliver, send/move robot, "
            "add/remove obstacle, redirect destination, find shortest route, stop/resume operations."
        ],
        "Unrecognized command intent.",
    )
