# AISLE 9 AI

**Autonomous Warehouse Intelligence and Multi-Robot Coordination Simulation Platform**  
*Official Problem: R-I — Night Shift at Aisle 9*

A 100% software-based industrial 3D digital twin where a controllable human warehouse manager supervises, commands, and monitors **4 autonomous mobile robots (AMRs)** executing parcel pickup and delivery across a grid warehouse with narrow aisles, dynamic obstacles, live collision/swap prevention, deadlock recovery, and natural-language dispatching.

---

## Core Capabilities

- **Multi-Robot Coordination Engine (Python + FastAPI)**:
  - Space-Time A* pathfinding over `(row, col, t)` with Manhattan heuristic.
  - Vertex & edge reservation table preventing **same-cell collisions** and **position swaps**.
  - Independent hard runtime safety barrier verifying invariants every tick.
  - Wait-For Graph deadlock detection with priority-based sidestep yield recovery.
  - Anti-starvation aging priority boost + honest `BLOCKED` reporting (never waits forever).
  - Automatic idle-robot evacuation from occupied packing stations.
  - Strict parcel custody enforcement (cannot deliver an uncollected parcel).
- **Dynamic Obstacle Rerouting**: Insert pallets, barriers, safety cones, or spills while running — affected robots detect the obstruction, enter `REROUTING`, and compute alternative A* routes live. Removing an obstacle automatically unblocks previously sealed tasks.
- **Cinematic 3D Digital Twin (React + Three.js + React Three Fiber + Drei)**:
  - Industrial epoxy warehouse interior, multi-tier steel pallet racks, high-bay LED lighting, aisle numbering, illuminated Aisle 9 corridor, packing stations A/B and Zone C.
  - 4 articulated AMR robots with rotating LiDAR turrets, LED state bars, lifting decks, carried parcels, smooth interpolation, and dashed planned A* path ribbons.
  - **Controllable Human Manager Avatar** wearing a safety helmet and reflective hi-vis vest with walking/idle animations, aisle collision, and robot proximity inspection (`WASD`/`Arrows` + `Shift`).
  - 4 camera modes: **Overhead**, **Third-Person Manager**, **Free Camera**, and **Robot-Follow** (zoom/rotate/pan).
- **Deterministic Natural-Language Command Centre**:
  - Typed commands (always available) + optional browser voice input (Web Speech API).
  - Converts natural English into validated structured intents before execution — no LLM ever directly moves a robot.
  - Supports preview/confirmation mode and clear error explanations.
- **8-Section Live Operational Dashboard**:
  1. Live Warehouse (3D twin + camera controls + quick NL bar + drop-obstacle mode)
  2. Robot Fleet (11-state lifecycle telemetry & quick redirects)
  3. Task Manager (create/cancel tasks with duplicate-parcel protection)
  4. Command Centre (NL interpreter, voice input, quick chips, history)
  5. Obstacle Controller (interactive 14×16 tactical map)
  6. Simulation Analytics (real backend metrics, zero fabricated data)
  7. Event Timeline & Replay (filterable live WebSocket stream + replay scrubber)
  8. Settings (health checks, WS status, tick speed, safety invariants)

---

## Project Structure

```
AISLE 9 AI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, simulation loop, WebSocket endpoint
│   │   ├── config.py            # Environment-driven configuration
│   │   ├── models/              # Domain schemas + SQLAlchemy ORM (Postgres/SQLite)
│   │   ├── simulation/          # Grid, Space-Time A*, Coordination, NL Parser, Scenarios, Engine
│   │   ├── api/                 # REST routes + WebSocket ConnectionManager
│   │   └── services/            # Event & command persistence
│   ├── tests/test_simulation.py # Automated deterministic tests (A–Q)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/Three/    # 3D digital twin, racks, robots, manager avatar, camera rig
│   │   ├── components/Dashboard/# All 8 operational views
│   │   ├── components/Layout/   # Sidebar & TopBar
│   │   ├── services/            # Typed REST API + auto-reconnecting WebSocket client
│   │   └── types/               # Shared TypeScript interfaces
│   ├── package.json
│   └── .env.example
├── docs/ARCHITECTURE.md
└── render.yaml                  # Render Blueprint (backend + frontend + PostgreSQL)
```

---

## Local Development

### 1. Backend (FastAPI + Simulation Engine)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Health check: `http://localhost:8000/api/health`  
API docs: `http://localhost:8000/docs`

### 2. Frontend (React + Vite + R3F)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` and `/ws` automatically to `http://127.0.0.1:8000`.

### 3. Run the Built-In Night Shift Demo

Click **Run Aisle 9 Demo** in the top bar (or type `"Run demo scenario"` in the Command Centre). Four robots dispatch simultaneously, resolve corridor conflicts, experience a live dynamic pallet drop, reroute automatically, and complete all deliveries with **0 collisions**.

---

## Example Natural-Language Commands

- `Robot 1, pick the box from row 10, column 4 and deliver it to packing station A.`
- `Send Robot 2 to row 5, column 8.`
- `Add a pallet at row 6, column 7.`
- `Remove pallet at row 6, column 7.`
- `Stop all robots.`
- `Resume warehouse operations.`
- `Change Robot 3 destination to station B.`
- `Find the shortest available route to Zone C.`

---

## Environment Variables

### Backend (`backend/.env`)
| Variable | Default | Description |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | `development` or `production` |
| `DATABASE_URL` | `sqlite:///./aisle9.db` | PostgreSQL connection URL in production |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed frontend origins |
| `DEFAULT_TICK_MS` | `550` | Simulation step interval in ms |
| `MAX_WAIT_TICKS` | `12` | Max consecutive wait ticks before reporting `BLOCKED` |
| `PLANNING_HORIZON` | `60` | Space-Time A* lookahead window |

### Frontend (`frontend/.env`)
| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | *(empty in dev)* | Production FastAPI backend URL (no trailing slash) |
| `VITE_WS_URL` | *(auto-derived)* | Optional explicit WebSocket URL |

---

## Automated Testing

```bash
cd backend
python -m pytest -v
```

Covers tests A–Q: multi-robot concurrent operation (≥3 robots), zero same-cell collisions, zero position swaps, dynamic obstacle insertion & rerouting, end-to-end pickup/delivery, uncollected parcel delivery rejection, conflicting task handling, deadlock detection & recovery, anti-starvation / blocked reporting, valid & invalid natural-language parsing, WebSocket event delivery, analytics consistency, and backend health checks.

Frontend production build check:

```bash
cd frontend
npm run build
```

---

## Deployment on Render

This repository includes a ready-to-use `render.yaml` Blueprint:

1. Push this repository to GitHub.
2. In Render, select **New → Blueprint** and connect the GitHub repository.
3. Render provisions:
   - `aisle9-ai-backend` (Python FastAPI web service with `/api/health`)
   - `aisle9-ai-frontend` (Static React/Vite site with SPA rewrite)
   - `aisle9-ai-db` (PostgreSQL database)
4. After deployment, update `CORS_ORIGINS` on `aisle9-ai-backend` to your exact frontend Render URL and `VITE_API_BASE_URL` on `aisle9-ai-frontend` to your exact backend Render URL (redeploy frontend once if URL differs from blueprint default).

---

## Known Limitations

- The 3D human manager and AMR robots use procedural articulated Three.js geometry rather than external GLTF character rigs so the app loads instantaneously offline with zero broken asset URLs.
- Render's free web service tier sleeps after inactivity; the first request may take ~30–50 seconds to wake.
- Voice input uses the browser Web Speech API (supported primarily in Chromium-based browsers); typed commands always work everywhere.
