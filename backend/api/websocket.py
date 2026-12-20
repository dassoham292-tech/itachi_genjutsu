from backend.config import config
from __future__ import annotations

import asyncio
import base64
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.core.pipeline import VideoPipeline
from backend.utils.logging import logger

ws_router = APIRouter()


@ws_router.websocket("/ws/video")
async def video_stream(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in config.allowed_origins:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    pipeline: VideoPipeline | None = getattr(websocket.app.state, "pipeline", None)
    if pipeline is None:
        await websocket.close(code=1011, reason="Pipeline unavailable")
        return

    last_seq = -1
    last_status_push = 0.0
    try:
        while True:
            seq, jpeg = pipeline.get_latest_jpeg()
            now = asyncio.get_running_loop().time()

            if jpeg is not None and seq != last_seq:
                last_seq = seq
                last_status_push = now
                encoded = base64.b64encode(jpeg).decode("ascii")
                await websocket.send_json(
                    {
                        "type": "frame",
                        "frame": encoded,
                        "status": pipeline.get_status(),
                    }
                )
            elif now - last_status_push >= 0.4:
                last_status_push = now
                await websocket.send_json(
                    {
                        "type": "status",
                        "status": pipeline.get_status(),
                    }
                )

            await asyncio.sleep(0.025)
    except WebSocketDisconnect:
        logger.debug("WebSocket client disconnected")
    except Exception as exc:
        logger.debug("WebSocket stream closed: %s", exc)
