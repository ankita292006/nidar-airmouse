# NIDAR AirMouse – Drone Ground Control Station

NIDAR AirMouse is a drone-based search and rescue project designed to support autonomous navigation, obstacle detection, survivor detection, and mission monitoring.

The Ground Control Station (GCS) provides a web dashboard for monitoring drone telemetry and mission information.

## Project Architecture

The current repository contains:

```text
nidar-airmouse/
├── public/
├── src/                  # React GCS frontend
├── gcs_backend/          # Python FastAPI backend
│   ├── main.py
│   ├── requirements.txt
│   ├── README.md
│   └── test.py
├── package.json
└── README.md
```

### Planned Hardware

- Raspberry Pi 4B
- Pixhawk 6C / CUAV V6X flight controller
- LD19 LiDAR sensor

### Planned Software

- React and Vite – GCS frontend
- Python FastAPI – backend API
- ROS 2 Jazzy – robotics middleware
- Object detection and perception modules
- Navigation and mission management

## Current Features

- Drone Ground Control Station dashboard
- Telemetry display
- Mission status display
- Backend connection status
- Survivor count display
- Frontend and backend communication

**Note:** Current telemetry and mission values are sample data. Actual drone telemetry and detection results require ROS 2 and hardware integration.

## Frontend Setup

Install Node.js, then run:

```bash
npm install
npm run dev
```

The frontend runs locally at:

```text
http://localhost:5173
```

## Backend Setup

Open a terminal in the `gcs_backend` folder.

Create and activate a Python virtual environment on Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Start the backend:

```powershell
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Backend API documentation:

```text
http://localhost:8000/docs
```

## API Endpoints

| Endpoint | Purpose |
|---|---|
| `/` | Backend health |
| `/telemetry` | Drone telemetry |
| `/mission` | Mission information |
| `/docs` | API documentation |

## Planned ROS 2 Integration

The planned ROS 2 workspace will contain five packages:

- `airmouse_px4` – flight controller communication
- `airmouse_perception` – object and survivor detection
- `airmouse_navigation` – navigation and obstacle avoidance
- `airmouse_gcs` – ROS 2 integration for the Ground Control Station
- `airmouse_bringup` – system launch and configuration

The ROS 2 system is planned for Ubuntu 24.04 with ROS 2 Jazzy on Raspberry Pi 4B.

## Team Responsibilities

- GCS development: frontend and FastAPI backend
- Robotics integration: ROS 2, Raspberry Pi, sensors and flight controller
- System testing: complete hardware and software integration

## Project Status

Frontend and FastAPI backend have been developed and tested locally. ROS 2, object detection, and actual drone hardware integration are pending.

This repository is the shared development base for the NIDAR AirMouse project.
