import { useState, useEffect, useRef } from "react";
import "./App.css";

const API_BASE =
  import.meta.env.VITE_GCS_API_URL || "https://nidar-airmouse.onrender.com";

const ACTIVE_STATES = new Set([
  "STARTING",
  "TAKEOFF",
  "EXPLORE",
  "RETURN_EXIT",
  "LAND"
]);

function worldToMapPercent(wx, wy, meta) {
  if (
    !meta ||
    !meta.available ||
    !meta.width ||
    !meta.height ||
    !meta.resolution
  ) {
    return null;
  }
  const px = (wx - meta.origin_x) / meta.resolution;
  const pyFromBottom = (wy - meta.origin_y) / meta.resolution;
  const left = (px / meta.width) * 100;
  const top = (1 - pyFromBottom / meta.height) * 100;
  if (!Number.isFinite(left) || !Number.isFinite(top)) return null;
  return {
    left: Math.max(2, Math.min(98, left)),
    top: Math.max(2, Math.min(98, top))
  };
}

function App() {
  const [missionStatus, setMissionStatus] = useState("READY");
  const [missionProgress, setMissionProgress] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [survivorCount, setSurvivorCount] = useState(0);
  const [survivors, setSurvivors] = useState([]);
  const [selectedSurvivor, setSelectedSurvivor] = useState(null);
  const [commandFeedback, setCommandFeedback] = useState("");
  const [commandBusy, setCommandBusy] = useState(false);

  const [droneAltitude, setDroneAltitude] = useState(0);
  const [droneSpeed, setDroneSpeed] = useState(0);
  const [droneBattery, setDroneBattery] = useState(null);
  const [dronePose, setDronePose] = useState({ x: 0, y: 0, yaw: 0 });
  const [obstacles, setObstacles] = useState({
    front: null,
    left: null,
    right: null,
    status: "CLEAR"
  });
  const [backendConnected, setBackendConnected] = useState(false);

  // Camera state: supports both live ROS 2 drone camera feed AND local laptop webcam
  const [cameraMode, setCameraMode] = useState("auto"); // "auto" | "webcam"
  const [droneCamAvailable, setDroneCamAvailable] = useState(false);
  const [droneCamUrl, setDroneCamUrl] = useState("");
  const [webcamActive, setWebcamActive] = useState(false);
  const [cameraError, setCameraError] = useState("");

  const videoRef = useRef(null);
  const streamRef = useRef(null);

  // SLAM Map + metadata
  const [slamMapAvailable, setSlamMapAvailable] = useState(false);
  const [slamMapUrl, setSlamMapUrl] = useState("");
  const [slamMapMeta, setSlamMapMeta] = useState(null);
  const [slamMapError, setSlamMapError] = useState("");

  const missionActive = ACTIVE_STATES.has(missionStatus);
  const missionCompleted = missionStatus === "DONE" || missionStatus === "COMPLETED";
  const missionAborted = missionStatus === "ABORTING" || missionStatus === "ABORTED";

  // 1. POLL LIVE TELEMETRY (altitude, speed, battery, x, y, yaw)
  useEffect(() => {
    let isMounted = true;

    const fetchTelemetry = async () => {
      try {
        const response = await fetch(`${API_BASE}/telemetry`);
        if (!response.ok) throw new Error("Backend telemetry request failed");

        const data = await response.json();
        if (isMounted) {
          setDroneAltitude(Number(data.altitude ?? 0));
          setDroneSpeed(Number(data.speed ?? 0));
          setDroneBattery(data.battery ?? null);
          setDronePose({
            x: Number(data.x ?? 0),
            y: Number(data.y ?? 0),
            yaw: Number(data.yaw ?? 0)
          });
          setObstacles({
            front: data.front_obs ?? null,
            left: data.left_obs ?? null,
            right: data.right_obs ?? null,
            status: String(data.avoidance_status || "CLEAR").toUpperCase()
          });
          setBackendConnected(true);
        }
      } catch (error) {
        if (isMounted) setBackendConnected(false);
        console.error("NIDAR backend connection error:", error);
      }
    };

    fetchTelemetry();
    const telemetryTimer = setInterval(fetchTelemetry, 1000);
    return () => {
      isMounted = false;
      clearInterval(telemetryTimer);
    };
  }, []);

  // 2. POLL LIVE MISSION STATUS, PROGRESS, TIMER, AND SURVIVOR LIST
  useEffect(() => {
    let isMounted = true;

    const fetchMission = async () => {
      try {
        const response = await fetch(`${API_BASE}/mission`);
        if (!response.ok) throw new Error("Mission API request failed");

        const data = await response.json();
        if (!isMounted) return;

        const statusStr = String(data.status ?? "READY").toUpperCase();
        setMissionStatus(statusStr);
        setMissionProgress(Math.round(Number(data.progress ?? 0)));
        setSurvivorCount(Number(data.survivors ?? 0));

        if (typeof data.elapsed_sec === "number" && Number.isFinite(data.elapsed_sec)) {
          setElapsedSeconds(Math.max(0, Math.floor(data.elapsed_sec)));
        }

        if (Array.isArray(data.survivor_list)) {
          const normalized = data.survivor_list.map((s, idx) => {
            const label = s.label || `S${s.id ?? idx + 1}`;
            const world = Array.isArray(s.world) ? s.world : [0, 0];
            const grid = Array.isArray(s.grid) ? s.grid : [0, 0];
            return {
              id: label,
              world: [Number(world[0] ?? 0), Number(world[1] ?? 0)],
              grid: [Number(grid[0] ?? 0), Number(grid[1] ?? 0)],
              location: `(${Number(world[0] ?? 0).toFixed(1)}m, ${Number(world[1] ?? 0).toFixed(1)}m) | Grid [${grid[0]}, ${grid[1]}]`,
              status: s.status || "Located"
            };
          });
          setSurvivors(normalized);
          setSelectedSurvivor((prev) =>
            prev ? normalized.find((item) => item.id === prev.id) || prev : null
          );
        }
      } catch (error) {
        console.error("Mission API error:", error);
      }
    };

    fetchMission();
    const missionTimer = setInterval(fetchMission, 1500);
    return () => {
      isMounted = false;
      clearInterval(missionTimer);
    };
  }, []);

  // 3. SMOOTH LOCAL 1s TICK FOR MISSION TIMER WHILE ACTIVE
  useEffect(() => {
    if (!missionActive) return;
    const timer = setInterval(() => {
      setElapsedSeconds((seconds) => seconds + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [missionActive]);

  // 4. POLL LIVE SLAM MAP + METADATA
  useEffect(() => {
    const checkSlamMap = async () => {
      try {
        const response = await fetch(`${API_BASE}/map/metadata`);
        if (!response.ok) throw new Error("Map status unavailable");

        const data = await response.json();
        setSlamMapMeta(data);

        if (data.available) {
          setSlamMapAvailable(true);
          setSlamMapUrl(`${API_BASE}/map?t=${Date.now()}`);
          setSlamMapError("");
        } else {
          setSlamMapAvailable(false);
          setSlamMapError("Waiting for live SLAM map...");
        }
      } catch {
        setSlamMapError("Unable to connect to SLAM map backend.");
      }
    };

    checkSlamMap();
    const interval = setInterval(checkSlamMap, 3000);
    return () => clearInterval(interval);
  }, []);

  // 5. POLL LIVE DRONE CAMERA STREAM FROM BACKEND (/camera/status & /camera)
  useEffect(() => {
    let isMounted = true;

    const pollDroneCamera = async () => {
      try {
        const response = await fetch(`${API_BASE}/camera/status`);
        if (!response.ok) return;
        const data = await response.json();
        if (!isMounted) return;

        if (data.available) {
          setDroneCamAvailable(true);
          setDroneCamUrl(`${API_BASE}/camera?t=${Date.now()}`);
        } else {
          setDroneCamAvailable(false);
        }
      } catch {
        if (isMounted) setDroneCamAvailable(false);
      }
    };

    pollDroneCamera();
    const camTimer = setInterval(pollDroneCamera, 400);
    return () => {
      isMounted = false;
      clearInterval(camTimer);
    };
  }, []);

  // START LOCAL WEBCAM
  const startWebcam = async () => {
    try {
      setCameraError("");

      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError("Webcam is not supported by this browser.");
        return;
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: false
      });

      streamRef.current = stream;
      setCameraMode("webcam");
      setWebcamActive(true);

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
    } catch (error) {
      setCameraError(
        "Cannot access webcam. Allow camera permission or stream drone camera via ROS 2."
      );
      console.error(error);
    }
  };

  // STOP LOCAL WEBCAM
  const stopWebcam = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setWebcamActive(false);
    setCameraMode("auto");
  };

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  // SEND COMMAND TO BACKEND -> ROS 2 (/airmouse/start or /airmouse/abort)
  const sendCommand = async (action) => {
    setCommandBusy(true);
    setCommandFeedback("");
    try {
      const response = await fetch(`${API_BASE}/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action })
      });
      if (!response.ok) {
        throw new Error(`Command ${action} failed (HTTP ${response.status})`);
      }

      if (action === "START") {
        setMissionStatus("STARTING");
        setElapsedSeconds(0);
        setCommandFeedback("START command sent to drone.");
      } else if (action === "ABORT") {
        setMissionStatus("ABORTING");
        setCommandFeedback("EMERGENCY ABORT sent — drone landing.");
      }
    } catch (error) {
      setCommandFeedback(`Command error: ${error.message}`);
      console.error("Command send error:", error);
    } finally {
      setCommandBusy(false);
    }
  };

  const handleSurvivorStatusChange = async (newStatus) => {
    if (!selectedSurvivor) return;
    const id = selectedSurvivor.id;

    setSurvivors((prev) =>
      prev.map((s) => (s.id === id ? { ...s, status: newStatus } : s))
    );
    setSelectedSurvivor((prev) => (prev ? { ...prev, status: newStatus } : null));

    try {
      await fetch(`${API_BASE}/survivors/${encodeURIComponent(id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: newStatus })
      });
    } catch (error) {
      console.error("Survivor status update error:", error);
    }
  };

  const showingDroneCam = cameraMode === "auto" && droneCamAvailable;
  const showingWebcam = cameraMode === "webcam" && webcamActive;
  const dronePin = worldToMapPercent(dronePose.x, dronePose.y, slamMapMeta);
  const mapAspectRatio =
    slamMapMeta && slamMapMeta.width > 0 && slamMapMeta.height > 0
      ? `${slamMapMeta.width} / ${slamMapMeta.height}`
      : undefined;

  return (
    <div className="gcs">
      {/* HEADER */}
      <header className="header">
        <div>
          <h1>NIDAR GCS</h1>
          <p>Indoor Search &amp; Rescue Mission</p>
        </div>

        <div className="system-status">
          <span className="status-dot"></span>
          SYSTEM {missionStatus}
        </div>

        <div className="telemetry">
          <span>📏 Altitude: {droneAltitude.toFixed(2)} m</span>
          <span>🚀 Speed: {droneSpeed.toFixed(2)} m/s</span>
          <span>
            🔋 Battery: {droneBattery === null ? "--" : `${Math.round(droneBattery)}%`}
          </span>
        </div>
      </header>

      {/* MAIN CONTENT */}
      <main className="main-grid">
        {/* LIVE CAMERA (DRONE FEED OR LOCAL WEBCAM) */}
        <section className="panel camera-panel">
          <div className="panel-title">
            <h2>LIVE CAMERA</h2>
            <span className="live">
              {showingDroneCam
                ? "● DRONE CAM LIVE"
                : showingWebcam
                ? "● WEBCAM LIVE"
                : "● OFFLINE"}
            </span>
          </div>

          <div className="camera-screen">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                display: showingWebcam ? "block" : "none"
              }}
            />

            {showingDroneCam && (
              <img
                src={droneCamUrl}
                alt="Live drone camera feed"
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover"
                }}
              />
            )}

            {!showingWebcam && !showingDroneCam && (
              <div className="camera-message">
                <span>📷</span>
                <p>
                  {cameraError ||
                    "Waiting for drone camera stream or click Start Webcam"}
                </p>
              </div>
            )}
          </div>

          <div className="camera-controls">
            {!showingWebcam ? (
              <button className="start-button" onClick={startWebcam}>
                ▶ START WEBCAM
              </button>
            ) : (
              <button className="abort-button" onClick={stopWebcam}>
                ■ STOP WEBCAM
              </button>
            )}
          </div>
        </section>

        {/* LIVE SLAM MAP WITH SURVIVOR & DRONE OVERLAY */}
        <section className="panel map-panel">
          <div className="panel-title">
            <h2>2D LIVE SLAM MAP</h2>
            <span>
              {slamMapAvailable
                ? `LIVE MAP (${slamMapMeta?.width || 0}×${slamMapMeta?.height || 0})`
                : "WAITING FOR MAP"}
            </span>
          </div>

          <div className="map slam-map-container">
            {slamMapAvailable ? (
              <div
                className="slam-map-stage"
                style={mapAspectRatio ? { aspectRatio: mapAspectRatio } : undefined}
              >
                <img
                  src={slamMapUrl}
                  alt="Live SLAM occupancy grid map"
                  className="slam-map-image"
                />

                {/* Live Drone Position Pin */}
                {dronePin && (
                  <div
                    className="slam-drone-pin"
                    style={{
                      left: `${dronePin.left}%`,
                      top: `${dronePin.top}%`
                    }}
                    title={`Drone (${dronePose.x.toFixed(2)}m, ${dronePose.y.toFixed(2)}m)`}
                  >
                    ▲
                  </div>
                )}

                {/* Live Detected Survivor Pins */}
                {survivors.map((survivor) => {
                  const pin = worldToMapPercent(
                    survivor.world[0],
                    survivor.world[1],
                    slamMapMeta
                  );
                  if (!pin) return null;
                  return (
                    <button
                      key={survivor.id}
                      type="button"
                      className={`slam-survivor-pin status-${survivor.status
                        .toLowerCase()
                        .replace(/\s+/g, "-")}`}
                      style={{
                        left: `${pin.left}%`,
                        top: `${pin.top}%`
                      }}
                      title={`${survivor.id} ${survivor.location}`}
                      onClick={() => setSelectedSurvivor(survivor)}
                    >
                      {survivor.id}
                    </button>
                  );
                })}
              </div>
            ) : (
              <div className="slam-map-message">
                <p>{slamMapError || "Waiting for live SLAM map..."}</p>
                <p>Map will appear when ROS 2 publishes /map.</p>
              </div>
            )}
          </div>

          <div className="map-legend">
            <span>🔵 Drone</span>
            <span>🔴 Survivor (click pin for details)</span>
            <span>
              Detected:{" "}
              {survivors.length > 0
                ? survivors.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      className="survivor-chip"
                      onClick={() => setSelectedSurvivor(s)}
                    >
                      {s.id} ({s.world[0].toFixed(1)}, {s.world[1].toFixed(1)})
                    </button>
                  ))
                : "None yet"}
            </span>
          </div>
        </section>
      </main>

      {/* SURVIVOR DETAILS */}
      {selectedSurvivor && (
        <section className="panel survivor-details">
          <div className="panel-title">
            <h2>SURVIVOR DETAILS — {selectedSurvivor.id}</h2>
            <button onClick={() => setSelectedSurvivor(null)}>CLOSE</button>
          </div>

          <p>
            <strong>Location:</strong> {selectedSurvivor.location}
          </p>

          <p>
            <strong>Status:</strong> {selectedSurvivor.status}
          </p>

          <label htmlFor="survivor-status">Update Survivor Status</label>

          <select
            id="survivor-status"
            value={selectedSurvivor.status}
            onChange={(event) => handleSurvivorStatusChange(event.target.value)}
          >
            <option value="Unassessed">Unassessed</option>
            <option value="Located">Located</option>
            <option value="Needs Assistance">Needs Assistance</option>
            <option value="Rescued">Rescued</option>
          </select>
        </section>
      )}

      {/* STATUS BAR */}
      <section className="status-bar">
        <div>
          <span>DRONE</span>
          <strong>
            {missionAborted
              ? "ABORTED"
              : missionCompleted
              ? "COMPLETED"
              : missionActive
              ? missionStatus
              : missionStatus || "READY"}
          </strong>
        </div>

        <div>
          <span>MISSION TIME</span>
          <strong>
            {String(Math.floor(elapsedSeconds / 60)).padStart(2, "0")}:
            {String(elapsedSeconds % 60).padStart(2, "0")}
          </strong>
        </div>

        <div>
          <span>POSITION</span>
          <strong>
            ({dronePose.x.toFixed(2)}, {dronePose.y.toFixed(2)}) m
          </strong>
        </div>

        <div>
          <span>SURVIVORS</span>
          <strong>{survivorCount} / 6</strong>
        </div>

        <div>
          <span>OBSTACLE ({obstacles.status})</span>
          <strong className={`obs-status-${obstacles.status.toLowerCase()}`}>
            F:{obstacles.front === null ? "--" : `${Number(obstacles.front).toFixed(2)}m`}{" "}
            L:{obstacles.left === null ? "--" : `${Number(obstacles.left).toFixed(2)}m`}{" "}
            R:{obstacles.right === null ? "--" : `${Number(obstacles.right).toFixed(2)}m`}
          </strong>
        </div>

        <div>
          <span>CONNECTION</span>
          <strong className={backendConnected ? "connected" : ""}>
            {backendConnected ? "CONNECTED" : "DISCONNECTED"}
          </strong>
        </div>
      </section>

      {/* MISSION PROGRESS */}
      <section className="panel progress-panel">
        <div className="panel-title">
          <h2>MISSION PROGRESS</h2>
          <strong>{missionProgress}%</strong>
        </div>

        <div className="progress-track">
          <div
            className="progress-fill"
            style={{ width: `${Math.max(0, Math.min(100, missionProgress))}%` }}
          />
        </div>
      </section>

      {/* CONTROLS */}
      <section className="controls">
        <button
          className="start-button"
          onClick={() => sendCommand("START")}
          disabled={missionActive || commandBusy}
        >
          {missionActive ? "● MISSION ACTIVE" : "▶ START MISSION"}
        </button>

        <button
          className="abort-button"
          onClick={() => sendCommand("ABORT")}
          disabled={commandBusy}
        >
          ⚠ EMERGENCY ABORT
        </button>
      </section>

      {commandFeedback && (
        <p className="command-feedback">{commandFeedback}</p>
      )}
    </div>
  );
}

export default App;
