import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main


def test_get_and_put_config_updates_file_and_broadcasts_ws(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    initial_cfg = {
        "server": {
            "host": "0.0.0.0",
            "port": 8765,
            "telemetry_interval_sec": 1.0,
            "lhm_url": "http://127.0.0.1:8085/data.json",
        },
        "pages": [
            {
                "id": "main",
                "title": "Principal",
                "buttons": [
                    {
                        "id": "btn_1",
                        "label": "Test",
                        "icon": "folder",
                        "color": "#2563eb",
                        "size": "1x1",
                        "action": {"type": "command", "value": "explorer"},
                    }
                ],
            }
        ],
    }
    cfg_file.write_text(json.dumps(initial_cfg), encoding="utf-8")
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)

    async def fake_fetch_telemetry(_url: str):
        return {
            "cpu_load": 10.0,
            "cpu_temp": 40.0,
            "ram_used_gb": 14.0,
            "ram_total_gb": 32.0,
            "gpu_load": 0.0,
            "gpu_temp": 35.0,
            "disk_c_pct": 50.0,
        }

    monkeypatch.setattr(main, "fetch_telemetry", fake_fetch_telemetry)

    client = TestClient(main.app)

    res_get = client.get("/api/config")
    assert res_get.status_code == 200
    assert res_get.json()["pages"][0]["buttons"][0]["id"] == "btn_1"

    new_pages = [
        {
            "id": "main",
            "title": "Principal",
            "buttons": [
                {
                    "id": "btn_big",
                    "label": "Archivo",
                    "icon": "file",
                    "color": "#16a34a",
                    "size": "2x1",
                    "action": {"type": "open_file", "value": str(tmp_path)},
                }
            ],
        }
    ]

    with client.websocket_connect("/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "config"
        assert first["pages"][0]["buttons"][0]["id"] == "btn_1"

        res_put = client.put("/api/config", json={"pages": new_pages})
        assert res_put.status_code == 200
        assert res_put.json()["pages"][0]["buttons"][0]["size"] == "2x1"

        pushed = ws.receive_json()
        while pushed.get("type") == "telemetry":
            pushed = ws.receive_json()
        assert pushed["type"] == "config"
        assert pushed["pages"][0]["buttons"][0]["id"] == "btn_big"

    saved = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert saved["server"]["port"] == 8765
    assert saved["pages"][0]["buttons"][0]["size"] == "2x1"


def test_put_config_rejects_invalid_size_or_duplicate_ids(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text(json.dumps({"server": {}, "pages": []}), encoding="utf-8")
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)

    client = TestClient(main.app)
    bad = {
        "pages": [
            {
                "id": "main",
                "title": "Principal",
                "buttons": [
                    {
                        "id": "dup",
                        "label": "A",
                        "icon": "folder",
                        "color": "#2563eb",
                        "size": "9x9",
                        "action": {"type": "command", "value": "explorer"},
                    }
                ],
            }
        ]
    }
    res = client.put("/api/config", json=bad)
    assert res.status_code == 422
