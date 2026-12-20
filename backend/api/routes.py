from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.api.schemas import ActionResponse, CameraSelectRequest
from backend.core.pipeline import VideoPipeline
from backend.core.state_manager import EffectSettings

router = APIRouter(prefix="/api")


def get_pipeline(request: Request) -> VideoPipeline:
    pipeline: VideoPipeline | None = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Video pipeline not initialized")
    return pipeline


@router.get("/health")
def health(pipeline: VideoPipeline = Depends(get_pipeline)) -> dict:
    status = pipeline.get_status()
    return {
        "status": "ok",
        "app_state": status["state"],
        "camera_connected": status["camera"]["connected"],
        "fps": status["fps"],
    }


@router.get("/cameras")
def list_cameras(pipeline: VideoPipeline = Depends(get_pipeline)) -> dict:
    return {"cameras": pipeline.camera.list_cameras()}


@router.post("/camera/select", response_model=ActionResponse)
def select_camera(
    payload: CameraSelectRequest,
    pipeline: VideoPipeline = Depends(get_pipeline),
) -> ActionResponse:
    ok = pipeline.select_camera(payload.index)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Failed to open camera index {payload.index}")
    return ActionResponse(
        ok=True,
        message=f"Selected camera {payload.index}",
        state=pipeline.state_manager.state.value,
    )


@router.post("/effect/trigger", response_model=ActionResponse)
def trigger_effect(pipeline: VideoPipeline = Depends(get_pipeline)) -> ActionResponse:
    if not pipeline.segmenter.is_ready:
        raise HTTPException(503, detail=pipeline.segmenter.error or "Segmentation model not ready")
    ok = pipeline.trigger_effect()
    if not ok:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot trigger effect in state {pipeline.state_manager.state.value}",
        )
    return ActionResponse(
        ok=True,
        message="Disintegration triggered",
        state=pipeline.state_manager.state.value,
    )


@router.post("/effect/reset", response_model=ActionResponse)
def reset_effect(pipeline: VideoPipeline = Depends(get_pipeline)) -> ActionResponse:
    pipeline.reset_effect()
    return ActionResponse(
        ok=True,
        message="Effect reset",
        state=pipeline.state_manager.state.value,
    )


@router.get("/effect/status")
def effect_status(pipeline: VideoPipeline = Depends(get_pipeline)) -> dict:
    return pipeline.get_status()


@router.get("/settings", response_model=EffectSettings)
def get_settings(pipeline: VideoPipeline = Depends(get_pipeline)) -> EffectSettings:
    return pipeline.state_manager.get_settings()


@router.put("/settings", response_model=EffectSettings)
def update_settings(
    settings: EffectSettings,
    pipeline: VideoPipeline = Depends(get_pipeline),
) -> EffectSettings:
    return pipeline.state_manager.update_settings(settings)


@router.post("/gesture/enable", response_model=ActionResponse)
def enable_gesture(pipeline: VideoPipeline = Depends(get_pipeline)) -> ActionResponse:
    pipeline.set_gesture_enabled(True)
    return ActionResponse(
        ok=True,
        message="Ram gesture detection enabled",
        state=pipeline.state_manager.state.value,
    )


@router.post("/gesture/disable", response_model=ActionResponse)
def disable_gesture(pipeline: VideoPipeline = Depends(get_pipeline)) -> ActionResponse:
    pipeline.set_gesture_enabled(False)
    return ActionResponse(
        ok=True,
        message="Ram gesture detection disabled",
        state=pipeline.state_manager.state.value,
    )


@router.get("/assets/status")
def assets_status(pipeline: VideoPipeline = Depends(get_pipeline)) -> dict:
    return pipeline.get_status()["assets"]
