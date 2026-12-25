import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main


def test_get_and_put_config_updates_local_file_and_broadcasts_ws(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    local_cfg_file = tmp_path / "config.local.json"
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
    monkeypatch.setattr(main, "LOCAL_CONFIG_PATH", local_cfg_file)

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

    base_saved = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert base_saved["pages"][0]["buttons"][0]["id"] == "btn_1"

    local_saved = json.loads(local_cfg_file.read_text(encoding="utf-8"))
    assert local_saved["server"]["port"] == 8765
    assert local_saved["pages"][0]["buttons"][0]["size"] == "2x1"


def test_put_config_rejects_invalid_size_or_duplicate_ids(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    local_cfg_file = tmp_path / "config.local.json"
    cfg_file.write_text(json.dumps({"server": {}, "pages": []}), encoding="utf-8")
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)
    monkeypatch.setattr(main, "LOCAL_CONFIG_PATH", local_cfg_file)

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


def test_device_profiles_isolated_in_api_and_ws(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    local_cfg_file = tmp_path / "config.local.json"
    initial_cfg = {
        "server": {"telemetry_interval_sec": 1.0, "lhm_url": "http://127.0.0.1:8085/data.json"},
        "pages": [
            {
                "id": "main",
                "title": "Echo",
                "buttons": [
                    {
                        "id": "echo_btn",
                        "label": "EchoBtn",
                        "icon": "video",
                        "color": "#2563eb",
                        "size": "1x1",
                        "action": {"type": "command", "value": "echo 1"},
                    }
                ],
            }
        ],
    }
    cfg_file.write_text(json.dumps(initial_cfg), encoding="utf-8")
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)
    monkeypatch.setattr(main, "LOCAL_CONFIG_PATH", local_cfg_file)

    async def fake_fetch_telemetry(_url: str):
        return {"cpu_load": 5.0}

    executed = []
    monkeypatch.setattr(main, "fetch_telemetry", fake_fetch_telemetry)
    monkeypatch.setattr(
        main,
        "execute_action",
        lambda cfg, aid: (
            executed.append((cfg["pages"][0]["buttons"][0]["id"], aid)) or True,
            f"ok:{aid}",
        ),
    )

    client = TestClient(main.app)

    tablet_pages = [
        {
            "id": "office",
            "title": "Despacho",
            "buttons": [
                {
                    "id": "tablet_btn",
                    "label": "TabletBtn",
                    "icon": "file",
                    "color": "#15803d",
                    "size": "2x1",
                    "action": {"type": "open_file", "value": str(tmp_path)},
                }
            ],
        }
    ]
    res_put = client.put("/api/config?profile=tablet", json={"pages": tablet_pages})
    assert res_put.status_code == 200
    assert res_put.json()["profile"] == "tablet"
    assert set(res_put.json()["profiles"]) == {"default", "tablet"}

    res_default = client.get("/api/config?profile=default")
    assert res_default.status_code == 200
    assert res_default.json()["pages"][0]["buttons"][0]["id"] == "echo_btn"

    with client.websocket_connect("/ws?profile=tablet") as ws_tablet:
        cfg_msg = ws_tablet.receive_json()
        assert cfg_msg["type"] == "config"
        assert cfg_msg["pages"][0]["buttons"][0]["id"] == "tablet_btn"

        ws_tablet.send_json({"type": "action", "action_id": "tablet_btn"})
        ack = ws_tablet.receive_json()
        while ack.get("type") == "telemetry":
            ack = ws_tablet.receive_json()
        assert ack["ok"] is True
        assert executed[-1] == ("tablet_btn", "tablet_btn")

    assert client.delete("/api/config?profile=default").status_code == 422
    res_del = client.delete("/api/config?profile=tablet")
    assert res_del.status_code == 200
    assert res_del.json()["profiles"] == ["default"]


def test_client_settings_saved_locally_and_pushed_over_ws(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    local_cfg_file = tmp_path / "config.local.json"
    cfg_file.write_text(
        json.dumps({"server": {"telemetry_interval_sec": 1.0}, "pages": []}),
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)
    monkeypatch.setattr(main, "LOCAL_CONFIG_PATH", local_cfg_file)

    async def fake_fetch_telemetry(_url: str):
        return {"cpu_load": 5.0}

    monkeypatch.setattr(main, "fetch_telemetry", fake_fetch_telemetry)
    client = TestClient(main.app)

    payload = {
        "pages": [
            {
                "id": "main",
                "title": "Principal",
                "buttons": [],
            }
        ],
        "client": {
            "ics_url": "https://calendar.google.com/calendar/ical/secret/basic.ics",
            "weather_lat": 40.42,
            "weather_lon": -3.70,
        },
    }

    with client.websocket_connect("/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "config"

        res_put = client.put("/api/config", json=payload)
        assert res_put.status_code == 200
        assert res_put.json()["client"]["ics_url"].endswith("basic.ics")

        frames = []
        for _ in range(4):
            msg = ws.receive_json()
            frames.append(msg)
            if any(f.get("type") == "client_settings" for f in frames):
                break
        cs = next((f for f in frames if f.get("type") == "client_settings"), None)
        assert cs is not None
        assert cs["data"]["ics_url"].endswith("basic.ics")
        assert cs["data"]["weather_lat"] == 40.42

    # Base config.json never gets the private .ics URL
    assert "basic.ics" not in cfg_file.read_text(encoding="utf-8")
    assert "basic.ics" in local_cfg_file.read_text(encoding="utf-8")


def test_multiple_ics_urls_validation_and_broadcast(monkeypatch, tmp_path):
    cfg_file = tmp_path / "config.json"
    local_cfg_file = tmp_path / "config.local.json"
    cfg_file.write_text(json.dumps({"server": {}, "pages": []}), encoding="utf-8")
    monkeypatch.setattr(main, "CONFIG_PATH", cfg_file)
    monkeypatch.setattr(main, "LOCAL_CONFIG_PATH", local_cfg_file)

    client = TestClient(main.app)

    bad_payload = {
        "pages": [{"id": "main", "title": "Principal", "buttons": []}],
        "client": {"ics_urls": ["Trabajo | ftp://invalid.example/cal.ics"]},
    }
    assert client.put("/api/config", json=bad_payload).status_code == 422

    ok_payload = {
        "pages": [{"id": "main", "title": "Principal", "buttons": []}],
        "client": {
            "ics_urls": [
                "Personal | https://calendar.google.com/a.ics",
                "https://calendar.google.com/b.ics",
            ]
        },
    }
    res = client.put("/api/config", json=ok_payload)
    assert res.status_code == 200
    assert res.json()["client"]["ics_urls"] == [
        "Personal | https://calendar.google.com/a.ics",
        "https://calendar.google.com/b.ics",
    ]
