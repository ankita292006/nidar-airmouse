import time
from typing import Any, List, Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="NIDAR GCS Backend",
    description="Drone Ground Control Station API",
    version="1.1"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "https://nidar-gcs-frontend.vercel.app",
        "https://nidar-airmouse-orpin.vercel.app"
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Telemetry(BaseModel):
    altitude: float
    speed: float
    battery: float
    x: Optional[float] = None
    y: Optional[float] = None
    yaw: Optional[float] = None
    front_obs: Optional[float] = None
    left_obs: Optional[float] = None
    right_obs: Optional[float] = None
    avoidance_status: Optional[str] = None
    failsafe_status: Optional[str] = None


latest_telemetry = {
    "altitude": 0.0,
    "speed": 0.0,
    "battery": None,
    "x": 0.0,
    "y": 0.0,
    "yaw": 0.0,
    "front_obs": None,
    "left_obs": None,
    "right_obs": None,
    "avoidance_status": "CLEAR",
    "failsafe_status": "NOMINAL",
    "updated_at": 0.0
}


@app.get("/")
def home():
    return {
        "message": "NIDAR GCS Backend is running!",
        "status": "online"
    }


@app.get("/telemetry")
def get_telemetry():
    return latest_telemetry


@app.post("/telemetry")
def receive_telemetry(data: Telemetry):
    global latest_telemetry

    payload = data.model_dump()
    if payload["x"] is None:
        payload["x"] = latest_telemetry.get("x", 0.0)
    if payload["y"] is None:
        payload["y"] = latest_telemetry.get("y", 0.0)
    if payload["yaw"] is None:
        payload["yaw"] = latest_telemetry.get("yaw", 0.0)
    if payload["avoidance_status"] is None:
        payload["avoidance_status"] = latest_telemetry.get("avoidance_status", "CLEAR")
    if payload["failsafe_status"] is None:
        payload["failsafe_status"] = latest_telemetry.get("failsafe_status", "NOMINAL")
    payload["updated_at"] = time.time()
    latest_telemetry = payload

    return {
        "message": "Telemetry received successfully",
        "telemetry": latest_telemetry
    }


class MissionStatus(BaseModel):
    status: str
    progress: float
    survivors: int
    elapsed_sec: Optional[int] = None
    survivor_list: Optional[List[dict[str, Any]]] = None
    failsafe_status: Optional[str] = None


ACTIVE_FLIGHT_STATES = {
    "STARTING",
    "TAKEOFF",
    "EXPLORE",
    "RETURN_EXIT",
    "RECALLING",
    "LAND"
}

latest_mission = {
    "status": "READY",
    "progress": 0.0,
    "survivors": 0,
    "elapsed_sec": 0,
    "survivor_list": [],
    "failsafe_status": "NOMINAL",
    "updated_at": 0.0
}

survivor_triage_status: dict[str, str] = {}
mission_started_at: Optional[float] = None


@app.get("/mission")
def mission():
    result = dict(latest_mission)
    # Keep timer ticking smoothly if backend knows mission is active
    if (
        result.get("status") in ("TAKEOFF", "EXPLORE", "RETURN_EXIT", "LAND")
        and mission_started_at is not None
        and not latest_mission.get("elapsed_sec")
    ):
        result["elapsed_sec"] = int(max(0, time.time() - mission_started_at))
    return result


@app.post("/mission")
def receive_mission_status(data: MissionStatus):
    global latest_mission, mission_started_at

    status_upper = str(data.status).strip().upper()
    if status_upper in ("INIT", "READY"):
        mission_started_at = None
    elif status_upper in ("TAKEOFF", "EXPLORE", "RETURN_EXIT", "LAND"):
        if mission_started_at is None:
            mission_started_at = time.time()

    if data.elapsed_sec is not None:
        elapsed = max(0, int(data.elapsed_sec))
    elif mission_started_at is not None:
        elapsed = int(max(0, time.time() - mission_started_at))
    else:
        elapsed = 0

    incoming_list = data.survivor_list if data.survivor_list is not None else latest_mission.get("survivor_list", [])
    merged_list = []
    for item in incoming_list:
        sid = str(item.get("id", ""))
        key = sid if sid.startswith("S") else f"S{sid}"
        merged = dict(item)
        merged["label"] = key
        if not merged.get("cell"):
            grid = merged.get("grid")
            if isinstance(grid, (list, tuple)) and len(grid) >= 2:
                gx = max(0, min(25, int(grid[0])))
                gy = max(0, int(grid[1]))
                merged["cell"] = f"{chr(ord('A') + gx)}{gy + 1}"
        merged["status"] = survivor_triage_status.get(key, item.get("status", "Located"))
        merged_list.append(merged)

    failsafe = (
        str(data.failsafe_status).strip().upper()
        if data.failsafe_status is not None
        else latest_mission.get("failsafe_status", "NOMINAL")
    )

    latest_mission = {
        "status": status_upper,
        "progress": float(data.progress),
        "survivors": int(data.survivors),
        "elapsed_sec": elapsed,
        "survivor_list": merged_list,
        "failsafe_status": failsafe,
        "updated_at": time.time()
    }
    return {
        "message": "Mission status received successfully",
        "mission": latest_mission
    }


class SurvivorStatusUpdate(BaseModel):
    status: str


@app.get("/survivors")
def get_survivors():
    return {
        "count": latest_mission.get("survivors", 0),
        "survivors": latest_mission.get("survivor_list", [])
    }


@app.patch("/survivors/{survivor_key}")
def update_survivor_status(survivor_key: str, data: SurvivorStatusUpdate):
    if latest_mission.get("status") in ACTIVE_FLIGHT_STATES:
        raise HTTPException(
            status_code=403,
            detail="Manual survivor edits are locked during active autonomous flight (NIDAR Rule 8.28)"
        )
    key = survivor_key if survivor_key.startswith("S") else f"S{survivor_key}"
    survivor_triage_status[key] = data.status
    for item in latest_mission.get("survivor_list", []):
        if item.get("label") == key or f"S{item.get('id')}" == key:
            item["status"] = data.status
    return {"id": key, "status": data.status}


class CommandRequest(BaseModel):
    action: str


latest_command = {
    "id": 0,
    "action": "NONE",
    "timestamp": 0.0
}


@app.get("/command")
def get_command():
    return latest_command


@app.post("/command")
def send_command(data: CommandRequest):
    global latest_command, mission_started_at

    action = str(data.action).strip().upper()
    if action not in ("START", "RECALL", "ABORT", "STOP", "RESET"):
        raise HTTPException(
            status_code=400,
            detail="Action must be START, RECALL, ABORT, STOP, or RESET"
        )

    latest_command = {
        "id": latest_command["id"] + 1,
        "action": action,
        "timestamp": time.time()
    }

    if action == "START":
        mission_started_at = time.time()
        latest_mission["status"] = "STARTING"
        latest_mission["elapsed_sec"] = 0
        latest_mission["failsafe_status"] = "NOMINAL"
    elif action == "RECALL":
        latest_mission["status"] = "RECALLING"
        latest_mission["failsafe_status"] = "RECALL"
    elif action in ("ABORT", "STOP"):
        latest_mission["status"] = "ABORTING"
        latest_mission["failsafe_status"] = "EMERGENCY_STOP"
    elif action == "RESET":
        mission_started_at = None
        survivor_triage_status.clear()
        latest_mission["status"] = "READY"
        latest_mission["progress"] = 0.0
        latest_mission["survivors"] = 0
        latest_mission["elapsed_sec"] = 0
        latest_mission["survivor_list"] = []
        latest_mission["failsafe_status"] = "NOMINAL"

    return {
        "message": f"Command {action} queued",
        "command": latest_command
    }


latest_map_image = None

latest_map_metadata = {
    "available": False,
    "width": 0,
    "height": 0,
    "resolution": 0.0,
    "origin_x": 0.0,
    "origin_y": 0.0,
    "origin_yaw": 0.0,
    "arena_origin_x": -0.5,
    "arena_origin_y": 0.6,
    "arena_grid_size": 15,
    "grid_cell_size": 1.0
}


@app.post("/map")
async def receive_map(
    file: UploadFile = File(...),
    width: int = Form(...),
    height: int = Form(...),
    resolution: float = Form(...),
    origin_x: float = Form(...),
    origin_y: float = Form(...),
    origin_yaw: float = Form(...),
    arena_origin_x: float = Form(-0.5),
    arena_origin_y: float = Form(0.6),
    arena_grid_size: int = Form(15),
    grid_cell_size: float = Form(1.0)
):
    global latest_map_image, latest_map_metadata

    if file.content_type != "image/png":
        raise HTTPException(
            status_code=400,
            detail="Only PNG maps are accepted"
        )

    image_data = await file.read()

    if not image_data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PNG image"
        )

    if len(image_data) > 20 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Map image is too large"
        )

    latest_map_image = image_data

    latest_map_metadata = {
        "available": True,
        "width": width,
        "height": height,
        "resolution": resolution,
        "origin_x": origin_x,
        "origin_y": origin_y,
        "origin_yaw": origin_yaw,
        "arena_origin_x": arena_origin_x,
        "arena_origin_y": arena_origin_y,
        "arena_grid_size": arena_grid_size,
        "grid_cell_size": grid_cell_size
    }

    return {
        "message": "SLAM map received successfully",
        "metadata": latest_map_metadata
    }


@app.get("/map")
def get_map():
    if latest_map_image is None:
        raise HTTPException(
            status_code=404,
            detail="No SLAM map available yet"
        )

    return Response(
        content=latest_map_image,
        media_type="image/png"
    )


@app.get("/map/metadata")
def get_map_metadata():
    return latest_map_metadata


latest_camera_image = None
latest_camera_time = 0.0


@app.post("/camera")
async def receive_camera(file: UploadFile = File(...)):
    global latest_camera_image, latest_camera_time

    if file.content_type not in ("image/jpeg", "image/jpg", "image/png"):
        raise HTTPException(
            status_code=400,
            detail="Only JPEG or PNG camera frames are accepted"
        )

    image_data = await file.read()
    if len(image_data) == 0 or len(image_data) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Invalid camera frame size"
        )

    latest_camera_image = image_data
    latest_camera_time = time.time()
    return {"message": "Camera frame received", "timestamp": latest_camera_time}


@app.get("/camera/status")
def get_camera_status():
    fresh = latest_camera_image is not None and (time.time() - latest_camera_time) <= 10.0
    return {
        "available": fresh,
        "timestamp": latest_camera_time
    }


@app.get("/camera")
def get_camera():
    if latest_camera_image is None:
        raise HTTPException(
            status_code=404,
            detail="No drone camera frame available yet"
        )
    media_type = "image/png" if latest_camera_image.startswith(b"\x89PNG") else "image/jpeg"
    return Response(content=latest_camera_image, media_type=media_type)
