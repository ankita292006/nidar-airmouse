# NIDAR AirMouse – GCS Backend

Python FastAPI backend for the NIDAR Ground Control Station.

## Requirements
- Python 3
- pip

## Installation

```bash
cd airmouse_gcs
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Start Backend

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

## API Endpoints

| Endpoint | Purpose |
|---|---|
| `/` | Backend health |
| `/telemetry` | Drone telemetry |
| `/mission` | Mission information |
| `/docs` | API documentation |

## Current Status

- FastAPI backend implemented.
- React frontend communication tested locally.
- Telemetry and mission data currently use sample values.
- ROS 2 and Raspberry Pi integration pending.

## Future Integration

ROS 2 Jazzy on Raspberry Pi 4B will provide actual drone telemetry and mission information.
