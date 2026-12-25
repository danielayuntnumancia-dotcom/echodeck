import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main


def test_health_and_preview_routes():
    client = TestClient(main.app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    preview = client.get("/preview/")
    assert preview.status_code == 200
    assert "EchoDeck" in preview.text

    editor = client.get("/editor/")
    assert editor.status_code == 200
    assert "Editor de Stream Deck" in editor.text


def test_websocket_config_telemetry_action_and_invalid_json(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text(
        '{"server": {"telemetry_interval_sec": 1.0}, "pages": [{"id": "main", "title": "Principal", "buttons": [{"id": "open_obs", "label": "OBS", "action": {"type": "command", "value": "obs"}}]}]}',
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)
    monkeypatch.setattr(main, "LOCAL_CONFIG_PATH", tmp_path / "config.local.json")

    async def fake_fetch_telemetry(_url: str):
        return {
            "cpu_load": 12.5,
            "cpu_temp": 45.0,
            "ram_used_gb": 8.0,
            "ram_total_gb": 32.0,
            "gpu_load": 5.0,
            "gpu_temp": 40.0,
            "disk_c_pct": 50.0,
        }

    monkeypatch.setattr(main, "fetch_telemetry", fake_fetch_telemetry)
    monkeypatch.setattr(main, "execute_action", lambda cfg, aid: (aid == "open_obs", f"ok:{aid}"))

    client = TestClient(main.app)
    with client.websocket_connect("/ws") as ws:
        cfg_msg = ws.receive_json()
        assert cfg_msg["type"] == "config"
        assert isinstance(cfg_msg["pages"], list)

        tel_msg = ws.receive_json()
        assert tel_msg["type"] == "telemetry"
        assert tel_msg["data"]["cpu_load"] == 12.5

        ws.send_json({"type": "action", "action_id": "open_obs"})
        ack_msg = ws.receive_json()
        while ack_msg.get("type") == "telemetry":
            ack_msg = ws.receive_json()
        assert ack_msg == {"type": "ack", "action_id": "open_obs", "ok": True, "detail": "ok:open_obs"}

        ws.send_text("not-valid-json")
        err_msg = ws.receive_json()
        while err_msg.get("type") == "telemetry":
            err_msg = ws.receive_json()
        assert err_msg["type"] == "ack"
        assert err_msg["ok"] is False
