"""Deterministic automated tests A-Q verifying every mandatory AISLE 9 AI requirement."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.domain import (
    CommandIntentType,
    EventType,
    ObstacleType,
    ParcelState,
    RobotState,
    TaskPriority,
    TaskStatus,
)
from app.simulation.coordination import detect_wait_for_cycles, verify_and_resolve_step_safety
from app.simulation.engine import SimulationEngine


def _assert_global_safety_invariants(
    prev_positions: dict[str, tuple[int, int]],
    engine: SimulationEngine,
) -> None:
    cur_positions = {rid: (r.row, r.col) for rid, r in engine.robots.items()}
    # Requirement B: Never allow two robots to occupy the same cell.
    assert len(cur_positions.values()) == len(set(cur_positions.values())), (
        f"Collision detected at step {engine.step_count}: {cur_positions}"
    )
    # Requirement C: Never allow two robots to swap positions in one step.
    rids = list(cur_positions.keys())
    for i in range(len(rids)):
        for j in range(i + 1, len(rids)):
            a, b = rids[i], rids[j]
            swapped = (
                prev_positions[a] != cur_positions[a]
                and prev_positions[a] == cur_positions[b]
                and prev_positions[b] == cur_positions[a]
            )
            assert not swapped, (
                f"Position swap detected between {a} and {b} at step {engine.step_count}: "
                f"{prev_positions[a]}->{cur_positions[a]} vs {prev_positions[b]}->{cur_positions[b]}"
            )
    # Robots must always remain on walkable cells.
    for rid, (r, c) in cur_positions.items():
        assert engine.grid.is_walkable(r, c), f"{rid} entered blocked/OOB cell ({r},{c})"


def test_a_b_c_q_four_robots_concurrent_demo_zero_collisions_and_swaps():
    """Tests A, B, C, Q: >=3 robots operate concurrently with zero same-cell collisions or swaps."""
    engine = SimulationEngine()
    assert len(engine.robots) >= 3
    engine.start_demo_scenario()

    for _ in range(90):
        prev = {rid: (r.row, r.col) for rid, r in engine.robots.items()}
        engine.step(1)
        _assert_global_safety_invariants(prev, engine)
        if all(t.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED) for t in engine.tasks.values()):
            break

    analytics = engine.get_analytics()
    assert analytics.total_robots >= 3
    assert analytics.collision_count == 0
    assert analytics.completed_deliveries == 4
    assert analytics.total_steps > 20
    # Demo also drops dynamic pallet at (6,7) and reroutes!
    assert analytics.dynamic_obstacle_count >= 1
    assert analytics.reroute_count >= 1


def test_c_head_on_narrow_aisle_cannot_swap_positions():
    """Test C: Two robots directly facing each other in narrow Aisle 9 cannot swap."""
    engine = SimulationEngine()
    engine.robots["R1"].row, engine.robots["R1"].col = 6, 7
    engine.robots["R2"].row, engine.robots["R2"].col = 7, 7
    engine.robots["R3"].row, engine.robots["R3"].col = 1, 13
    engine.robots["R4"].row, engine.robots["R4"].col = 12, 13

    t1, err1 = engine.create_task(
        kind="MOVE", robot_id="R1", destination_row=8, destination_col=7, priority=TaskPriority.HIGH
    )
    t2, err2 = engine.create_task(
        kind="MOVE", robot_id="R2", destination_row=5, destination_col=7, priority=TaskPriority.NORMAL
    )
    assert err1 is None and t1 is not None
    assert err2 is None and t2 is not None

    for _ in range(40):
        prev = {rid: (r.row, r.col) for rid, r in engine.robots.items()}
        engine.step(1)
        _assert_global_safety_invariants(prev, engine)
        if t1.status == TaskStatus.COMPLETED and t2.status == TaskStatus.COMPLETED:
            break

    assert t1.status == TaskStatus.COMPLETED
    assert t2.status == TaskStatus.COMPLETED
    assert (engine.robots["R1"].row, engine.robots["R1"].col) == (8, 7)
    assert (engine.robots["R2"].row, engine.robots["R2"].col) == (5, 7)


def test_safety_barrier_blocks_direct_swap_and_vertex_collision():
    """Direct unit verification of independent hard safety barrier."""
    engine = SimulationEngine()
    current = {"R1": (6, 7), "R2": (7, 7), "R3": (5, 8)}
    proposed_swap = {"R1": (7, 7), "R2": (6, 7), "R3": (5, 8)}
    safe, v_prev, s_prev, held = verify_and_resolve_step_safety(
        current, proposed_swap, ["R1", "R2", "R3"], engine.grid
    )
    assert s_prev == 1
    assert safe["R1"] == (6, 7) and safe["R2"] == (7, 7)
    assert set(held) == {"R1", "R2"}

    proposed_same = {"R1": (5, 7), "R2": (5, 7), "R3": (5, 8)}
    safe2, v_prev2, _, held2 = verify_and_resolve_step_safety(
        current, proposed_same, ["R1", "R2", "R3"], engine.grid
    )
    assert v_prev2 == 1
    assert safe2["R1"] == (5, 7)
    assert safe2["R2"] == (7, 7)
    assert held2 == ["R2"]


def test_d_e_dynamic_obstacle_insertion_and_rerouting():
    """Tests D & E: Inserting a pallet on an active route triggers automatic rerouting."""
    engine = SimulationEngine()
    engine.robots["R1"].row, engine.robots["R1"].col = 8, 7
    task, err = engine.create_task(
        kind="MOVE", robot_id="R1", destination_row=4, destination_col=7
    )
    assert err is None and task is not None
    # Confirm initial planned route uses Aisle 9 cell (6,7)
    assert [6, 7] in engine.robots["R1"].planned_path

    obs, affected, oerr = engine.add_obstacle(6, 7, ObstacleType.PALLET, "Test Pallet")
    assert oerr is None and obs is not None
    assert "R1" in affected
    assert engine.robots["R1"].state == RobotState.REROUTING
    assert [6, 7] not in engine.robots["R1"].planned_path

    # Complete rerouted trip safely
    for _ in range(35):
        prev = {rid: (r.row, r.col) for rid, r in engine.robots.items()}
        engine.step(1)
        _assert_global_safety_invariants(prev, engine)
        if task.status == TaskStatus.COMPLETED:
            break

    assert task.status == TaskStatus.COMPLETED
    assert engine.robots["R1"].reroute_count >= 1
    evt_types = [e.event_type for e in engine.events]
    assert EventType.OBSTACLE_DETECTED in evt_types
    assert EventType.ROUTE_RECALCULATED in evt_types


def test_f_parcel_pickup_and_delivery_end_to_end():
    """Test F: Robot collects a parcel and delivers it successfully."""
    engine = SimulationEngine()
    task, err = engine.create_task(
        kind="PICKUP_DELIVER",
        robot_id="R1",
        parcel_id="P1",
        pickup_row=10,
        pickup_col=4,
        destination_row=12,
        destination_col=2,
        destination_label="Packing Station A",
    )
    assert err is None and task is not None
    assert engine.parcels["P1"].state == ParcelState.ASSIGNED

    saw_carrying = False
    for _ in range(40):
        prev = {rid: (r.row, r.col) for rid, r in engine.robots.items()}
        engine.step(1)
        _assert_global_safety_invariants(prev, engine)
        if engine.parcels["P1"].state == ParcelState.CARRIED:
            saw_carrying = True
            assert engine.parcels["P1"].carried_by == "R1"
        if task.status == TaskStatus.COMPLETED:
            break

    assert saw_carrying
    assert task.status == TaskStatus.COMPLETED
    assert engine.parcels["P1"].state == ParcelState.DELIVERED
    assert engine.robots["R1"].completed_deliveries == 1
    assert engine.get_analytics().completed_deliveries == 1


def test_g_cannot_deliver_uncollected_parcel():
    """Test G: A robot cannot complete delivery of a parcel it has not collected."""
    engine = SimulationEngine()
    task, err = engine.create_task(
        kind="PICKUP_DELIVER",
        robot_id="R1",
        parcel_id="P1",
        pickup_row=10,
        pickup_col=4,
        destination_row=12,
        destination_col=2,
    )
    assert err is None and task is not None
    # Force robot directly onto destination WITHOUT carrying parcel P1
    engine.robots["R1"].row, engine.robots["R1"].col = 12, 2
    engine.robots["R1"].carrying_parcel_id = None
    engine._complete_delivery(engine.robots["R1"])
    assert engine.parcels["P1"].state != ParcelState.DELIVERED
    assert task.status == TaskStatus.FAILED
    assert engine.robots["R1"].state == RobotState.ERROR
    assert engine.get_analytics().completed_deliveries == 0


def test_h_conflicting_task_assignments_handled_safely():
    """Test H: Assigning same parcel twice or busy robot is handled safely."""
    engine = SimulationEngine()
    t1, err1 = engine.create_task(
        kind="PICKUP_DELIVER",
        robot_id="R1",
        parcel_id="P1",
        pickup_row=10,
        pickup_col=4,
        destination_row=12,
        destination_col=2,
    )
    assert err1 is None and t1 is not None

    # Duplicate parcel assignment must be rejected
    t_dup, err_dup = engine.create_task(
        kind="PICKUP_DELIVER",
        robot_id="R2",
        parcel_id="P1",
        pickup_row=10,
        pickup_col=4,
        destination_row=12,
        destination_col=13,
    )
    assert t_dup is None and err_dup is not None

    # Second task for busy R1 queues as PENDING instead of corrupting active task
    t_queued, err_q = engine.create_task(
        kind="MOVE",
        robot_id="R1",
        destination_row=5,
        destination_col=8,
    )
    assert err_q is None and t_queued is not None
    assert t_queued.status == TaskStatus.PENDING
    assert engine.robots["R1"].active_task_id == t1.id


def test_i_deadlock_detection_and_recovery():
    """Test I: Wait-for cycles trigger deadlock detection and recovery."""
    engine = SimulationEngine()
    engine.robots["R1"].row, engine.robots["R1"].col = 6, 7
    engine.robots["R2"].row, engine.robots["R2"].col = 7, 7
    cycles = detect_wait_for_cycles(
        {"R1": engine.robots["R1"], "R2": engine.robots["R2"]},
        {"R1": (7, 7), "R2": (6, 7)},
    )
    assert cycles == [["R1", "R2"]]

    # Full engine run with opposing robots in narrow Aisle 9 completes with deadlock recovery
    engine.create_task(kind="MOVE", robot_id="R1", destination_row=8, destination_col=7)
    engine.create_task(kind="MOVE", robot_id="R2", destination_row=5, destination_col=7)
    for _ in range(30):
        engine.step(1)
    assert all(t.status == TaskStatus.COMPLETED for t in engine.tasks.values())


def test_j_blocked_robot_never_waits_forever():
    """Test J: Completely sealed target immediately transitions to BLOCKED instead of waiting forever."""
    engine = SimulationEngine()
    engine.robots["R1"].row, engine.robots["R1"].col = 0, 0
    # Seal corner (0,0) with dynamic obstacles at (0,1) and (1,0)
    engine.add_obstacle(0, 1, ObstacleType.BARRIER)
    engine.add_obstacle(1, 0, ObstacleType.BARRIER)

    task, err = engine.create_task(
        kind="MOVE", robot_id="R1", destination_row=12, destination_col=13
    )
    assert err is None and task is not None
    assert task.status == TaskStatus.BLOCKED
    assert engine.robots["R1"].state == RobotState.BLOCKED
    assert engine.robots["R1"].last_blocked_reason is not None

    # Removing one barrier unblocks and resumes the robot!
    _, resumed, rerr = engine.remove_obstacle(0, 1)
    assert rerr is None
    assert "R1" in resumed
    assert task.status == TaskStatus.IN_PROGRESS


def test_k_l_natural_language_commands():
    """Tests K & L: Valid NL commands produce structured tasks; invalid commands are rejected clearly."""
    engine = SimulationEngine()

    # Valid pickup & deliver
    c1 = engine.execute_command(
        "Robot 1, pick the box from row 10, column 4 and deliver it to packing station A."
    )
    assert c1.valid and c1.executed
    assert c1.intent == CommandIntentType.PICKUP_DELIVER
    assert c1.robot_id == "R1"
    assert c1.pickup and (c1.pickup.row, c1.pickup.col) == (10, 4)
    assert c1.destination and (c1.destination.row, c1.destination.col) == (12, 2)

    # Valid move
    c2 = engine.execute_command("Send Robot 2 to row 5, column 8.")
    assert c2.valid and c2.executed
    assert c2.intent == CommandIntentType.MOVE_ROBOT
    assert c2.robot_id == "R2"
    assert c2.destination and (c2.destination.row, c2.destination.col) == (5, 8)

    # Valid add obstacle
    c3 = engine.execute_command("Add a pallet at row 6, column 7.")
    assert c3.valid and c3.executed
    assert c3.intent == CommandIntentType.ADD_OBSTACLE
    assert engine.grid.is_blocked(6, 7)

    # Valid stop / resume
    c4 = engine.execute_command("Stop all robots.")
    assert c4.valid and c4.executed and c4.intent == CommandIntentType.STOP_ALL
    assert engine.status.value == "PAUSED"

    c5 = engine.execute_command("Resume warehouse operations.")
    assert c5.valid and c5.executed and c5.intent == CommandIntentType.RESUME_ALL
    assert engine.status.value == "RUNNING"

    # Valid redirect
    c6 = engine.execute_command("Change Robot 3 destination to station B.")
    assert c6.valid and c6.executed and c6.intent == CommandIntentType.REDIRECT_ROBOT
    assert c6.robot_id == "R3"

    # Valid route query
    c7 = engine.execute_command("Find the shortest available route to Zone C.")
    assert c7.valid and c7.executed and c7.intent == CommandIntentType.FIND_ROUTE
    assert c7.route_distance is not None and c7.route_distance > 0

    # Invalid commands rejected with explanation
    bad_empty = engine.execute_command("   ")
    assert not bad_empty.valid and len(bad_empty.errors) > 0

    bad_gibberish = engine.execute_command("Dance a polka on the roof")
    assert not bad_gibberish.valid and len(bad_gibberish.errors) > 0

    bad_robot = engine.execute_command("Send Robot 99 to row 5, column 8.")
    assert not bad_robot.valid and "99" in bad_robot.errors[0]

    bad_oob = engine.execute_command("Add a pallet at row 99, column 99.")
    assert not bad_oob.valid

    bad_rack = engine.execute_command("Add a pallet at row 2, column 2.")
    assert not bad_rack.valid


def test_m_n_p_backend_api_websocket_and_analytics_consistency():
    """Tests M, N, P: Health check, WebSocket live updates, and analytics consistency."""
    with TestClient(app) as client:
        # Test P: Health endpoint
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "ok"
        assert hdata["robots"] >= 3

        # Reset and verify WebSocket receives live state_update & command events (Test M)
        client.post("/api/simulation/reset")
        with client.websocket_connect("/ws") as ws:
            initial = ws.receive_json()
            assert initial["type"] == "state_update"
            assert len(initial["data"]["robots"]) == 4

            # Trigger command over REST -> verify WS receives event/state
            cmd_resp = client.post(
                "/api/commands",
                json={"text": "Send Robot 2 to row 5, column 8.", "execute": True},
            )
            assert cmd_resp.status_code == 200
            assert cmd_resp.json()["command"]["executed"] is True

            received_types = set()
            for _ in range(5):
                msg = ws.receive_json()
                received_types.add(msg["type"])
                if "state_update" in received_types and "event" in received_types:
                    break
            assert "state_update" in received_types

        # Test N: Dashboard analytics match backend state snapshot exactly
        client.post("/api/simulation/step", json={"count": 10})
        state_resp = client.get("/api/state").json()
        analytics_resp = client.get("/api/analytics").json()
        assert state_resp["analytics"] == analytics_resp
        assert analytics_resp["collision_count"] == 0
        assert analytics_resp["total_steps"] == sum(r["total_steps"] for r in state_resp["robots"])
