
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="NIDAR GCS Backend",
    description="Drone Ground Control Station API",
    version="1.0"
)

# Allow the React frontend to communicate with the backend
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


# Home API
@app.get("/")
def home():
    return {
        "message": "NIDAR GCS Backend is running!",
        "status": "online"
    }


# Drone telemetry API
@app.get("/telemetry")
def telemetry():
    return {
        "altitude": 2.5,
        "speed": 1.2,
        "battery": 85
    }


# Mission status API
@app.get("/mission")
def mission():
    return {
        "status": "READY",
        "progress": 0,
        "survivors": 2
    }


