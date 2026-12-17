from fastapi.testclient import TestClient

from backend.main import create_app


def test_api_endpoints_and_settings() -> None:
    app = create_app(auto_open_camera=False)
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

        assets = client.get("/api/assets/status")
        assert assets.status_code == 200
        assert assets.json()["ready"] is True

        settings = client.get("/api/settings").json()
        settings["crow_density"] = 1.8
        updated = client.put("/api/settings", json=settings)
        assert updated.status_code == 200
        assert updated.json()["crow_density"] == 1.8

        res_disable = client.post("/api/gesture/disable")
        assert res_disable.status_code == 200
        res_enable = client.post("/api/gesture/enable")
        assert res_enable.status_code == 200

        res_reset = client.post("/api/effect/reset")
        assert res_reset.status_code == 200
