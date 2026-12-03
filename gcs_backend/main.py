from fastapi import FastAPI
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
