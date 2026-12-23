"""REST API routes for AISLE 9 AI simulation control, tasks, obstacles, commands, and analytics."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request

from app.config import settings
from app.models.domain import (
    AddObstacleRequest,
    CommandRequest,
    CreateTaskRequest,
    RedirectTaskRequest,
    SpeedRequest,
    StepRequest,
)


router = APIRouter(prefix="/api")


def _engine(request: Request):
    return request.app.state.engine


async def _broadcast_state(request: Request, event_type: str = "state_update") -> dict:
    snapshot = _engine(request).get_snapshot().model_dump(mode="json")
    await request.app.state.ws_manager.broadcast({"type": event_type, "data": snapshot})
    return snapshot


@router.get("/health")
async def health_check(request: Request):
    engine = _engine(request)
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "simulation_status": engine.status.value,
        "step": engine.step_count,
        "robots": len(engine.robots),
        "ws_clients": request.app.state.ws_manager.active_count,
        "db_enabled": request.app.state.persistence.enabled,
    }


@router.get("/state")
async def get_state(request: Request):
    return _engine(request).get_snapshot().model_dump(mode="json")


@router.post("/simulation/start")
async def start_simulation(request: Request):
    _engine(request).start()
    return await _broadcast_state(request)


@router.post("/simulation/pause")
async def pause_simulation(request: Request):
    _engine(request).pause()
    return await _broadcast_state(request)


@router.post("/simulation/reset")
async def reset_simulation(request: Request):
    _engine(request).reset()
    return await _broadcast_state(request)


@router.post("/simulation/step")
async def step_simulation(payload: StepRequest, request: Request):
    _engine(request).step(payload.count)
    return await _broadcast_state(request)


@router.post("/simulation/speed")
async def set_speed(payload: SpeedRequest, request: Request):
    _engine(request).set_speed(payload.tick_ms)
    return await _broadcast_state(request)


@router.post("/scenarios/demo")
async def launch_demo(request: Request):
    _engine(request).start_demo_scenario()
    return await _broadcast_state(request)


@router.get("/robots")
async def list_robots(request: Request):
    snap = _engine(request).get_snapshot()
    return [r.model_dump(mode="json") for r in snap.robots]


@router.get("/tasks")
async def list_tasks(request: Request):
    snap = _engine(request).get_snapshot()
    return [t.model_dump(mode="json") for t in snap.tasks]


@router.post("/tasks")
async def create_task(payload: CreateTaskRequest, request: Request):
    task, err = _engine(request).create_task(
        kind=payload.kind,
        robot_id=payload.robot_id,
        parcel_id=payload.parcel_id,
        pickup_row=payload.pickup_row,
        pickup_col=payload.pickup_col,
        destination_row=payload.destination_row,
        destination_col=payload.destination_col,
        destination_label=payload.destination_label,
        priority=payload.priority,
    )
    if err or task is None:
        raise HTTPException(status_code=400, detail=err or "Could not create task.")
    await _broadcast_state(request)
    return {"task": task.model_dump(mode="json"), "state": _engine(request).get_snapshot().model_dump(mode="json")}


@router.post("/robots/{robot_id}/redirect")
async def redirect_robot(robot_id: str, payload: RedirectTaskRequest, request: Request):
    task, err = _engine(request).redirect_robot(
        robot_id,
        payload.destination_row,
        payload.destination_col,
        payload.destination_label,
    )
    if err or task is None:
        raise HTTPException(status_code=400, detail=err or "Could not redirect robot.")
    await _broadcast_state(request)
    return {"task": task.model_dump(mode="json")}


@router.delete("/tasks/{task_id}")
async def cancel_task(task_id: str, request: Request):
    ok, err = _engine(request).cancel_task(task_id)
    if not ok:
        raise HTTPException(status_code=400, detail=err or "Could not cancel task.")
    await _broadcast_state(request)
    return {"cancelled": True, "task_id": task_id}


@router.get("/obstacles")
async def list_obstacles(request: Request):
    snap = _engine(request).get_snapshot()
    return [o.model_dump(mode="json") for o in snap.obstacles]


@router.post("/obstacles")
async def add_obstacle(payload: AddObstacleRequest, request: Request):
    obs, affected, err = _engine(request).add_obstacle(
        payload.row,
        payload.col,
        payload.obstacle_type,
        payload.label,
    )
    if err or obs is None:
        raise HTTPException(status_code=400, detail=err or "Failed to add obstacle.")
    snapshot = await _broadcast_state(request)
    return {
        "obstacle": obs.model_dump(mode="json"),
        "affected_robots": affected,
        "state": snapshot,
    }


@router.delete("/obstacles/{row}/{col}")
async def remove_obstacle(row: int, col: int, request: Request):
    obs, resumed, err = _engine(request).remove_obstacle(row, col)
    if err or obs is None:
        raise HTTPException(status_code=400, detail=err or "Failed to remove obstacle.")
    snapshot = await _broadcast_state(request)
    return {
        "removed": obs.model_dump(mode="json"),
        "resumed_robots": resumed,
        "state": snapshot,
    }


@router.post("/obstacles/clear")
async def clear_obstacles(request: Request):
    removed = _engine(request).clear_dynamic_obstacles()
    snapshot = await _broadcast_state(request)
    return {"removed_count": removed, "state": snapshot}


@router.post("/commands")
async def execute_command(payload: CommandRequest, request: Request):
    result = _engine(request).execute_command(
        payload.text,
        execute=payload.execute,
        confirmed=payload.confirmed,
    )
    await _broadcast_state(request)
    return {
        "command": result.model_dump(mode="json"),
        "state": _engine(request).get_snapshot().model_dump(mode="json"),
    }


@router.get("/analytics")
async def get_analytics(request: Request):
    return _engine(request).get_analytics().model_dump(mode="json")


@router.get("/events")
async def get_events(
    request: Request,
    limit: int = Query(default=120, ge=1, le=500),
    event_type: Optional[str] = Query(default=None),
    robot_id: Optional[str] = Query(default=None),
):
    events = _engine(request).get_events(limit=limit, event_type=event_type, robot_id=robot_id)
    return [e.model_dump(mode="json") for e in events]


@router.get("/replay")
async def get_replay(request: Request):
    frames = _engine(request).get_replay_frames()
    return [f.model_dump(mode="json") for f in frames]
