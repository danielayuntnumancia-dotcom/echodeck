import asyncio
import json
import os
import socket
import sys
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional, Set, Union

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from actions import execute_action
from telemetry import fetch_telemetry

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
WEB_CLIENT_DIR = BASE_DIR.parent / "client" / "web"
EDITOR_CLIENT_DIR = BASE_DIR.parent / "client" / "editor"

ButtonSize = Literal["1x1", "2x1", "1x2", "2x2"]
ActionType = Literal["command", "hotkey", "open_file"]


class ActionSpec(BaseModel):
    type: ActionType
    value: Union[str, List[str]]

    @model_validator(mode="after")
    def validate_action_value(self) -> "ActionSpec":
        if self.type in ("command", "open_file"):
            if not isinstance(self.value, str) or not self.value.strip():
                raise ValueError(f"La accion '{self.type}' requiere una cadena no vacia")
            self.value = self.value.strip()
        elif self.type == "hotkey":
            if (
                not isinstance(self.value, list)
                or not self.value
                or not all(isinstance(k, str) and k.strip() for k in self.value)
            ):
                raise ValueError("La accion 'hotkey' requiere una lista de teclas no vacia")
            self.value = [k.strip() for k in self.value]
        return self


class ButtonSpec(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=48)
    icon: str = Field(default="default", min_length=1, max_length=32)
    color: str = Field(default="#2563eb", pattern=r"^#[0-9a-fA-F]{6}$")
    size: ButtonSize = "1x1"
    action: ActionSpec

    @field_validator("id", "label", "icon")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacio")
        return cleaned


class PageSpec(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=40)
    buttons: List[ButtonSpec] = Field(default_factory=list)

    @field_validator("id", "title")
    @classmethod
    def strip_page_fields(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("El campo de pagina no puede estar vacio")
        return cleaned


class ConfigUpdatePayload(BaseModel):
    pages: List[PageSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def ensure_unique_ids(self) -> "ConfigUpdatePayload":
        page_ids: Set[str] = set()
        button_ids: Set[str] = set()
        for page in self.pages:
            if page.id in page_ids:
                raise ValueError(f"ID de pagina duplicado: {page.id}")
            page_ids.add(page.id)
            for btn in page.buttons:
                if btn.id in button_ids:
                    raise ValueError(f"ID de boton duplicado: {btn.id}")
                button_ids.add(btn.id)
        return self


class PickFileRequest(BaseModel):
    mode: Literal["file", "folder"] = "file"


def load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config: Dict[str, Any]) -> None:
    """Atomically write config.json to avoid partial reads by concurrent connections."""
    tmp_path = CONFIG_PATH.with_suffix(".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp_path, CONFIG_PATH)


def get_local_ipv4_addresses() -> List[str]:
    """Return non-loopback local IPv4 addresses with the default-route IP first."""
    candidates: List[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith(("127.", "169.254.")):
                candidates.append(ip)
    except OSError:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith(("127.", "169.254.")) and ip not in candidates:
                candidates.append(ip)
    except OSError:
        pass

    return candidates or ["127.0.0.1"]


def print_startup_banner(host: str, port: int) -> None:
    """Print local and LAN URLs so the Echo Show 5 can connect without guessing."""
    print(f"EchoDeck Host listening on {host}:{port}")
    print(f"Health check: http://127.0.0.1:{port}/health")
    if WEB_CLIENT_DIR.is_dir():
        print(f"Preview UI: http://127.0.0.1:{port}/preview/")
    if EDITOR_CLIENT_DIR.is_dir():
        print(f"Deck Editor: http://127.0.0.1:{port}/editor/")
    print("WebSocket URL(s) for Echo Show 5:")
    for ip in get_local_ipv4_addresses():
        print(f"  - ws://{ip}:{port}/ws")


app = FastAPI(title="EchoDeck Host")
if WEB_CLIENT_DIR.is_dir():
    app.mount("/preview", StaticFiles(directory=str(WEB_CLIENT_DIR), html=True), name="preview")
if EDITOR_CLIENT_DIR.is_dir():
    app.mount("/editor", StaticFiles(directory=str(EDITOR_CLIENT_DIR), html=True), name="editor")

ClientSender = Callable[[Dict[str, Any]], Awaitable[None]]
active_clients: Set[ClientSender] = set()


async def broadcast_config(pages: List[Dict[str, Any]]) -> None:
    """Push updated Stream Deck pages to every connected WebSocket client."""
    payload = {"type": "config", "pages": pages}
    for sender in list(active_clients):
        try:
            await sender(payload)
        except Exception:
            active_clients.discard(sender)


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config")
async def get_config() -> Dict[str, Any]:
    return load_config()


@app.put("/api/config")
async def update_config(payload: ConfigUpdatePayload) -> Dict[str, Any]:
    config = load_config()
    pages_data = [page.model_dump() for page in payload.pages]
    config["pages"] = pages_data
    save_config(config)
    await broadcast_config(pages_data)
    return config


@app.post("/api/pick-file")
async def pick_file(req: PickFileRequest) -> Dict[str, Optional[str]]:
    """Open a native Windows file/folder picker dialog and return the selected path."""
    dialog_fn = "askdirectory" if req.mode == "folder" else "askopenfilename"
    script = (
        "import tkinter as tk; from tkinter import filedialog; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
        f"p = filedialog.{dialog_fn}(); r.destroy(); print(p or '')"
    )
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace").strip()
        raise HTTPException(status_code=501, detail=err or "No se pudo abrir el selector")

    picked = stdout.decode("utf-8", errors="replace").strip()
    return {"path": picked or None}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    config = load_config()
    server_cfg = config.get("server", {})
    interval = float(server_cfg.get("telemetry_interval_sec", 1.0))
    lhm_url = server_cfg.get("lhm_url", "http://127.0.0.1:8085/data.json")
    send_lock = asyncio.Lock()

    async def send_safe(payload: Dict[str, Any]) -> None:
        async with send_lock:
            await websocket.send_json(payload)

    active_clients.add(send_safe)
    await send_safe({"type": "config", "pages": config.get("pages", [])})

    async def send_telemetry_loop() -> None:
        while True:
            telemetry = await fetch_telemetry(lhm_url)
            await send_safe({"type": "telemetry", "data": telemetry})
            await asyncio.sleep(interval)

    telemetry_task = asyncio.create_task(send_telemetry_loop())

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                message = json.loads(raw_text)
            except json.JSONDecodeError:
                await send_safe(
                    {"type": "ack", "action_id": "", "ok": False, "detail": "JSON invalido"}
                )
                continue

            if not isinstance(message, dict):
                await send_safe(
                    {
                        "type": "ack",
                        "action_id": "",
                        "ok": False,
                        "detail": "El mensaje debe ser un objeto JSON",
                    }
                )
                continue

            if message.get("type") == "action":
                raw_id = message.get("action_id", "")
                action_id = raw_id if isinstance(raw_id, str) else ""
                latest_cfg = load_config()
                ok, detail = execute_action(latest_cfg, action_id)
                await send_safe(
                    {"type": "ack", "action_id": action_id, "ok": ok, "detail": detail}
                )
    except WebSocketDisconnect:
        pass
    finally:
        active_clients.discard(send_safe)
        telemetry_task.cancel()
        try:
            await telemetry_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    import uvicorn

    cfg = load_config().get("server", {})
    host = cfg.get("host", "0.0.0.0")
    port = int(cfg.get("port", 8765))
    print_startup_banner(host, port)
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=False,
    )
