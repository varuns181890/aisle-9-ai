"""FastAPI entrypoint for AISLE 9 AI — Autonomous Warehouse Intelligence Platform."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.api.ws import ConnectionManager
from app.config import settings
from app.models.domain import SimulationEvent, SimulationStatus
from app.services.persistence import PersistenceService
from app.simulation.engine import SimulationEngine

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger("aisle9")


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    ws_manager = ConnectionManager()
    persistence = PersistenceService()
    persistence.initialize()

    def on_event(evt: SimulationEvent) -> None:
        persistence.save_event(evt)
        try:
            loop.call_soon_threadsafe(
                asyncio.create_task,
                ws_manager.broadcast({"type": "event", "data": evt.model_dump(mode="json")}),
            )
        except RuntimeError:
            pass

    engine = SimulationEngine(
        event_listener=on_event,
        command_listener=persistence.save_command,
    )

    app.state.engine = engine
    app.state.ws_manager = ws_manager
    app.state.persistence = persistence

    stop_flag = asyncio.Event()

    async def simulation_loop() -> None:
        while not stop_flag.is_set():
            try:
                if engine.status == SimulationStatus.RUNNING:
                    engine.step(1)
                    snapshot = engine.get_snapshot().model_dump(mode="json")
                    await ws_manager.broadcast({"type": "state_update", "data": snapshot})
                await asyncio.sleep(engine.tick_ms / 1000.0)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Simulation tick error: %s", exc)
                await asyncio.sleep(0.5)

    sim_task = asyncio.create_task(simulation_loop())
    logger.info("%s v%s started (CORS: %s)", settings.app_name, settings.app_version, settings.cors_origins)
    try:
        yield
    finally:
        stop_flag.set()
        sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="AISLE 9 AI API",
    description="Autonomous Warehouse Intelligence and Multi-Robot Coordination Simulation Engine",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "status": "running",
        "health": "/api/health",
        "docs": "/docs",
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    ws_manager: ConnectionManager = app.state.ws_manager
    engine: SimulationEngine = app.state.engine
    await ws_manager.connect(websocket)
    try:
        # Immediately push current authoritative snapshot on connect.
        await ws_manager.send_personal(
            websocket,
            {"type": "state_update", "data": engine.get_snapshot().model_dump(mode="json")},
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await ws_manager.send_personal(websocket, {"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
