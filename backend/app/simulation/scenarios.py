"""Initial warehouse fleet, parcel bays, and built-in Night Shift at Aisle 9 demonstration."""

from __future__ import annotations

from app.models.domain import Parcel, ParcelState, Robot, RobotState, TaskPriority


def build_initial_robots() -> dict[str, Robot]:
    robots = [
        Robot(
            id="R1",
            name="AMR-01 Atlas",
            row=11,
            col=2,
            prev_row=11,
            prev_col=2,
            heading=3.14159,
            state=RobotState.IDLE,
            accent_color="#06b6d4",
            battery_pct=96.0,
            status_message="Ready at South-West Dock",
        ),
        Robot(
            id="R2",
            name="AMR-02 Vega",
            row=1,
            col=7,
            prev_row=1,
            prev_col=7,
            heading=0.0,
            state=RobotState.IDLE,
            accent_color="#f59e0b",
            battery_pct=92.0,
            status_message="Ready above Aisle 9",
        ),
        Robot(
            id="R3",
            name="AMR-03 Nova",
            row=11,
            col=13,
            prev_row=11,
            prev_col=13,
            heading=3.14159,
            state=RobotState.IDLE,
            accent_color="#10b981",
            battery_pct=89.0,
            status_message="Ready at South-East Dock",
        ),
        Robot(
            id="R4",
            name="AMR-04 Orion",
            row=1,
            col=1,
            prev_row=1,
            prev_col=1,
            heading=0.0,
            state=RobotState.IDLE,
            accent_color="#8b5cf6",
            battery_pct=94.0,
            status_message="Ready at North-West Bay",
        ),
    ]
    return {r.id: r for r in robots}


def build_initial_parcels() -> dict[str, Parcel]:
    parcels = [
        Parcel(
            id="P1",
            label="Medical Kit #104",
            pickup_row=10,
            pickup_col=4,
            current_row=10,
            current_col=4,
            destination_station_id="STATION_A",
            state=ParcelState.AT_PICKUP,
            weight_kg=3.2,
            color="#f59e0b",
        ),
        Parcel(
            id="P2",
            label="Electronics Crate #209",
            pickup_row=4,
            pickup_col=7,
            current_row=4,
            current_col=7,
            destination_station_id="STATION_B",
            state=ParcelState.AT_PICKUP,
            weight_kg=6.8,
            color="#0ea5e9",
        ),
        Parcel(
            id="P3",
            label="Precision Valve #312",
            pickup_row=4,
            pickup_col=12,
            current_row=4,
            current_col=12,
            destination_station_id="STATION_A",
            state=ParcelState.AT_PICKUP,
            weight_kg=8.1,
            color="#ec4899",
        ),
        Parcel(
            id="P4",
            label="Optical Sensor #415",
            pickup_row=5,
            pickup_col=8,
            current_row=5,
            current_col=8,
            destination_station_id="STATION_C",
            state=ParcelState.AT_PICKUP,
            weight_kg=2.4,
            color="#10b981",
        ),
        Parcel(
            id="P5",
            label="Hydraulic Pack #518",
            pickup_row=10,
            pickup_col=1,
            current_row=10,
            current_col=1,
            destination_station_id="STATION_B",
            state=ParcelState.AT_PICKUP,
            weight_kg=9.4,
            color="#a855f7",
        ),
        Parcel(
            id="P6",
            label="Battery Array #621",
            pickup_row=1,
            pickup_col=10,
            current_row=1,
            current_col=10,
            destination_station_id="STATION_A",
            state=ParcelState.AT_PICKUP,
            weight_kg=7.0,
            color="#ef4444",
        ),
    ]
    return {p.id: p for p in parcels}


DEMO_TASK_BLUEPRINT = [
    # R1 heads north through Aisle 9 to pick up P2 and bring it to Station A
    {
        "robot_id": "R1",
        "parcel_id": "P1",
        "pickup": (10, 4),
        "destination": (2, 13),
        "destination_label": "Zone C · Packing Dock",
        "priority": TaskPriority.HIGH,
    },
    # R2 heads south through Aisle 9 (creates real conflict in narrow corridor!)
    {
        "robot_id": "R2",
        "parcel_id": "P2",
        "pickup": (4, 7),
        "destination": (12, 2),
        "destination_label": "Packing Station A",
        "priority": TaskPriority.CRITICAL,
    },
    # R3 picks up P4 near Aisle 9 and delivers to Station B
    {
        "robot_id": "R3",
        "parcel_id": "P4",
        "pickup": (5, 8),
        "destination": (12, 13),
        "destination_label": "Packing Station B",
        "priority": TaskPriority.NORMAL,
    },
    # R4 picks up P5 in west lane and delivers to Station B
    {
        "robot_id": "R4",
        "parcel_id": "P5",
        "pickup": (10, 1),
        "destination": (12, 13),
        "destination_label": "Packing Station B",
        "priority": TaskPriority.NORMAL,
    },
]

DEMO_DYNAMIC_OBSTACLE_STEP = 6
DEMO_DYNAMIC_OBSTACLE_CELL = (6, 7)
