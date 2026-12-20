from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from backend.api.routes import router as api_router
from backend.api.websocket import ws_router
from backend.config import config
from backend.core.pipeline import VideoPipeline
from fastapi.responses import JSONResponse

    # ... inside create_app, after `app = FastAPI(...)`:
    allowed = set(config.allowed_origins)

    @app.middleware("http")
    async def block_foreign_origins(request, call_next):
        origin = request.headers.get("origin")
        if origin is not None and origin not in allowed:
            return JSONResponse({"detail": "Origin not allowed"}, status_code=403)
        return await call_next(request)

   
def create_app(auto_open_camera: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pipeline = VideoPipeline(cfg=config, auto_open_camera=auto_open_camera)
        app.state.pipeline = pipeline
        pipeline.start()
        try:
            yield
        finally:
            pipeline.stop()

    app = FastAPI(
        title="Kuro – Crow Disintegration Engine",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(allowed),
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Content-Type"],
    )

    app.include_router(api_router)
    app.include_router(ws_router)
    return app


app = create_app(auto_open_camera=True)


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=config.host,
        port=config.port,
        reload=False,
    )
