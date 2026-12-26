from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="NIDAR GCS Backend",
    description="Drone Ground Control Station API",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://nidar-gcs-frontend.vercel.app",
        "https://nidar-airmouse-orpin.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Telemetry(BaseModel):
    altitude: float
    speed: float
    battery: float


latest_telemetry = {
    "altitude": 2.5,
    "speed": 1.2,
    "battery": 85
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

    latest_telemetry = data.model_dump()

    return {
        "message": "Telemetry received successfully",
        "telemetry": latest_telemetry
    }


class MissionStatus(BaseModel):
    status: str
    progress: float
    survivors: int


latest_mission = {
    "status": "READY",
    "progress": 0,
    "survivors": 0
}


@app.get("/mission")
def mission():
    return latest_mission


@app.post("/mission")
def receive_mission_status(data: MissionStatus):
    global latest_mission
    latest_mission = data.model_dump()
    return {
        "message": "Mission status received successfully",
        "mission": latest_mission
    }
latest_map_image = None

latest_map_metadata = {
    "available": False,
    "width": 0,
    "height": 0,
    "resolution": 0.0,
    "origin_x": 0.0,
    "origin_y": 0.0,
    "origin_yaw": 0.0
}


@app.post("/map")
async def receive_map(
    file: UploadFile = File(...),
    width: int = Form(...),
    height: int = Form(...),
    resolution: float = Form(...),
    origin_x: float = Form(...),
    origin_y: float = Form(...),
    origin_yaw: float = Form(...)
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
        "origin_yaw": origin_yaw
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
