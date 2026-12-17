# Kuro – Real-Time Crow Disintegration Webcam Effect

Local-first real-time computer vision and graphics application inspired by Itachi Uchiha's crow disintegration Genjutsu. Performs live MediaPipe two-hand Ram (Hitsuji) seal detection, real-time person segmentation, progressive body-to-crow disintegration with animated crow sprites and drifting feathers, clean background preservation, and virtual camera streaming.

## Architecture

- **Backend (`backend/`)**: Python 3.11+, FastAPI, OpenCV, MediaPipe Tasks (`HandLandmarker` + `ImageSegmenter`), NumPy, Pillow, WebSockets, and `pyvirtualcam`. Computer vision runs on a dedicated worker thread (`VideoPipeline`) decoupled from FastAPI's asyncio event loop.
- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, and Tailwind CSS dark-themed dashboard streaming live JPEG frames and telemetry over `WS /ws/video`.
- **Assets (`assets/`)**: 6-frame anti-aliased crow wing-flap spritesheet (`assets/crows/spritesheets/crow_flap_sheet.png`), 3 feather PNGs (`assets/feathers/`), and MediaPipe `.task`/`.tflite` models (`assets/models/`).

## Setup & Installation

### 1. Backend

```powershell
cd kuro
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe scripts\generate_assets.py
.\.venv\Scripts\python.exe scripts\download_models.py
```

Run the backend server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend

```powershell
cd kuro\frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Virtual Camera (Zoom / Google Meet / Microsoft Teams)

`pyvirtualcam` requires a virtual camera driver installed on the OS:
- **Windows**: Install [OBS Studio](https://obsproject.com/) (includes **OBS Virtual Camera**) or Unity Capture.
- **macOS**: Install OBS Studio and enable OBS Virtual Camera.
- **Linux**: Install `v4l2loopback`.

In Zoom, Google Meet, or Microsoft Teams, select **OBS Virtual Camera** under video input settings. If no virtual camera driver is installed, Kuro continues running normally for local preview and reports the virtual camera status accurately in System Telemetry.

## Testing

```powershell
cd kuro
.\.venv\Scripts\python.exe -m pytest tests -v
cd frontend
npm run build
```

## Platform Notes & Limitations

- **Background Preservation**: Works best with a stationary webcam. If the user is already in frame at activation, Kuro reconstructs the occluded background using its running background model and OpenCV inpainting fallback.
- **Performance**: Targets 720p at 24–30 FPS on modern CPUs by capping active crows, downscaling WebSocket previews, and skipping segmentation once `COMPLETED`.
