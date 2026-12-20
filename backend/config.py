from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
CROWS_SPRITES_DIR = ASSETS_DIR / "crows" / "spritesheets"
FEATHERS_DIR = ASSETS_DIR / "feathers"
MODELS_DIR = ASSETS_DIR / "models"


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KURO_", env_file=".env", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8000
    camera_index: int = 0
    target_width: int = 1280
    target_height: int = 720
    target_fps: int = 30
    preview_max_width: int = 960
    preview_jpeg_quality: int = 80
    enable_virtual_cam: bool = True
    gesture_hold_seconds: float = 1.0
    gesture_cooldown_seconds: float = 2.5
    allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    hand_landmarker_model: str = str(MODELS_DIR / "hand_landmarker.task")
    selfie_segmenter_model: str = str(MODELS_DIR / "selfie_segmenter.tflite")


config = AppConfig()
