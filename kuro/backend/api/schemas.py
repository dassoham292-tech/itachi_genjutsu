from __future__ import annotations

from pydantic import BaseModel


class CameraSelectRequest(BaseModel):
    index: int


class ActionResponse(BaseModel):
    ok: bool
    message: str
    state: str | None = None
