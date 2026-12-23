# AISLE 9 AI — System Architecture

## Overview

AISLE 9 AI uses a strict authoritative-backend digital twin architecture:

```
┌──────────────────────────────┐        REST /api/*         ┌─────────────────────────────────┐
│  React + Vite + TypeScript   │ ─────────────────────────► │       FastAPI Application       │
│  React Three Fiber (3D Twin) │ ◄───────────────────────── │    (Simulation + API + WS)      │
│  8-Section Manager Dashboard │   WebSocket /ws (live)     └───────────────┬─────────────────┘
└──────────────────────────────┘                                            │
                                                   ┌────────────────────────┼───────────────────────┐
                                                   ▼                        ▼                       ▼
                                        ┌──────────────────┐     ┌──────────────────┐    ┌──────────────────┐
                                        │ SimulationEngine │     │  Command Parser  │    │   Persistence    │
                                        │  • WarehouseGrid │     │  (Deterministic) │    │ SQLAlchemy ORM   │
                                        │  • Space-Time A* │     │  • Sanitization  │    │ Postgres/SQLite  │
                                        │  • Reservations  │     │  • Validation    │    └──────────────────┘
                                        │  • Deadlock Fix  │     └──────────────────┘
                                        │  • Safety Barrier│
                                        └──────────────────┘
```

## Mandatory Safety Invariants

1. **Vertex Conflict Prevention**: `ReservationTable` reserves `(t, row, col)` per robot; two robots can never occupy the same cell at the same tick.
2. **Edge / Swap Prevention**: `ReservationTable` rejects reverse edges `(t, r2, c2 -> r1, c1)`; two robots cannot swap cells during one step.
3. **Independent Hard Safety Barrier**: `verify_and_resolve_step_safety()` runs *after* planning and *before* committing positions every tick, holding lower-priority conflicting robots and raising an explicit runtime error if any invariant could ever fail.
4. **Anti-Starvation Priority Aging**: Dynamic priority includes `consecutive_wait_ticks * 0.75` so waiting robots monotonically overtake newly dispatched jobs.
5. **Deadlock Detection & Yield Recovery**: Directed Wait-For Graph DFS finds cycles; the highest-priority robot proceeds while lower-priority robots sidestep to a free adjacent cell via BFS (`find_yield_cell`).
6. **Idle Station Evacuation**: Idle robots parked on top of an active robot's packing station drop-off cell automatically sidestep aside.
7. **Strict Parcel Custody**: `_complete_delivery()` verifies `robot.carrying_parcel_id == task.parcel_id` before marking any parcel `DELIVERED`.
8. **Dynamic Obstacles & Honest Blocked Reporting**: Inserting a pallet/spill/barrier triggers immediate A* rerouting for affected robots. If zero valid paths exist, the task and robot honestly transition to `BLOCKED` with the exact reason. Removing the obstacle automatically re-evaluates and unblocks the robot.

## Deterministic Natural-Language Interpreter

`backend/app/simulation/command_parser.py` parses supervisor commands into strictly validated `ParsedCommand` objects before execution:
- No external LLM ever directly mutates robot coordinates.
- Control characters are stripped and command length is bounded (`MAX_COMMAND_LENGTH=300`).
- Invalid robots, out-of-bounds cells, blocked racks, occupied cells, and unrecognized intents are rejected with actionable explanations.

## Robot Lifecycle State Machine

`IDLE` → `TASK_ASSIGNED` → `MOVING_TO_PICKUP` → `PICKING_UP` → `MOVING_TO_DESTINATION` → `DELIVERING` → `COMPLETED` → `IDLE`

Exception/coordination states: `WAITING`, `REROUTING`, `BLOCKED`, `ERROR`.
