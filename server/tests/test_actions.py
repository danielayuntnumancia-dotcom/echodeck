import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import actions


SAMPLE_CONFIG = {
    "pages": [
        {
            "id": "main",
            "title": "Principal",
            "buttons": [
                {
                    "id": "open_obs",
                    "label": "OBS",
                    "action": {"type": "command", "value": "start obs64"},
                },
                {
                    "id": "mute_audio",
                    "label": "Mute",
                    "action": {"type": "hotkey", "value": ["volumemute"]},
                },
                {
                    "id": "empty_cmd",
                    "label": "Empty",
                    "action": {"type": "command", "value": "   "},
                },
                {
                    "id": "bad_hotkey",
                    "label": "BadHotkey",
                    "action": {"type": "hotkey", "value": []},
                },
                {
                    "id": "unsupported",
                    "label": "Unsupported",
                    "action": {"type": "magic", "value": "xyz"},
                },
            ],
        }
    ]
}


def test_execute_command_runs_popen_and_returns_ok(monkeypatch):
    launched = []

    def fake_popen(cmd, shell=False):
        launched.append((cmd, shell))
        return SimpleNamespace(pid=123)

    monkeypatch.setattr(actions.subprocess, "Popen", fake_popen)

    ok, detail = actions.execute_action(SAMPLE_CONFIG, "open_obs")
    assert ok is True
    assert "open_obs" in detail
    assert launched == [("start obs64", True)]


def test_execute_hotkey_invokes_pyautogui(monkeypatch):
    pressed = []

    class FakePyAutoGUI:
        @staticmethod
        def hotkey(*keys):
            pressed.append(keys)

    monkeypatch.setattr(actions, "pyautogui", FakePyAutoGUI)

    ok, detail = actions.execute_action(SAMPLE_CONFIG, "mute_audio")
    assert ok is True
    assert "mute_audio" in detail
    assert pressed == [("volumemute",)]


def test_execute_action_rejects_unknown_or_empty_id():
    ok, _ = actions.execute_action(SAMPLE_CONFIG, "does_not_exist")
    assert ok is False

    ok_empty, _ = actions.execute_action(SAMPLE_CONFIG, "")
    assert ok_empty is False


def test_execute_action_rejects_blank_command_and_empty_hotkey(monkeypatch):
    monkeypatch.setattr(actions.subprocess, "Popen", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("should not run")))

    ok_cmd, _ = actions.execute_action(SAMPLE_CONFIG, "empty_cmd")
    assert ok_cmd is False

    ok_hk, _ = actions.execute_action(SAMPLE_CONFIG, "bad_hotkey")
    assert ok_hk is False


def test_execute_action_rejects_unsupported_type():
    ok, detail = actions.execute_action(SAMPLE_CONFIG, "unsupported")
    assert ok is False
    assert "no soportado" in detail.lower()


def test_execute_open_file_launches_existing_path(monkeypatch, tmp_path):
    target = tmp_path / "notas.txt"
    target.write_text("hola", encoding="utf-8")

    opened = []
    monkeypatch.setattr(actions.os, "startfile", lambda p: opened.append(p), raising=False)

    cfg = {
        "pages": [
            {
                "id": "main",
                "title": "Principal",
                "buttons": [
                    {
                        "id": "open_notes",
                        "label": "Notas",
                        "action": {"type": "open_file", "value": str(target)},
                    },
                    {
                        "id": "open_missing",
                        "label": "Missing",
                        "action": {"type": "open_file", "value": str(tmp_path / "missing.txt")},
                    },
                ],
            }
        ]
    }

    ok, detail = actions.execute_action(cfg, "open_notes")
    assert ok is True
    assert "open_notes" in detail
    assert opened == [str(target)]

    ok_missing, detail_missing = actions.execute_action(cfg, "open_missing")
    assert ok_missing is False
    assert "no encontrado" in detail_missing.lower()
