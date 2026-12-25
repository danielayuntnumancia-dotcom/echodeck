import asyncio
import json
import os
import re
import socket
import sys
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional, Set, Union

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from actions import execute_action
from telemetry import fetch_telemetry

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
LOCAL_CONFIG_PATH = BASE_DIR / "config.local.json"
WEB_CLIENT_DIR = BASE_DIR.parent / "client" / "web"
EDITOR_CLIENT_DIR = BASE_DIR.parent / "client" / "editor"
PROFILE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,32}$")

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
    client: Optional["ClientSettingsSpec"] = None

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


def _validate_ics_entry(entry: str) -> str:
    cleaned = entry.strip()
    if not cleaned:
        return ""
    if "|" in cleaned:
        label, url = cleaned.split("|", 1)
        url_clean = url.strip()
        if not re.match(r"^https?://.+", url_clean):
            raise ValueError("Cada URL .ics debe empezar por http:// o https://")
        label_clean = label.strip()
        return f"{label_clean} | {url_clean}" if label_clean else url_clean
    if not re.match(r"^https?://.+", cleaned):
        raise ValueError("Cada URL .ics debe empezar por http:// o https://")
    return cleaned


class ClientSettingsSpec(BaseModel):
    ics_url: str = ""
    ics_urls: List[str] = Field(default_factory=list)
    weather_lat: Optional[float] = None
    weather_lon: Optional[float] = None

    @field_validator("ics_url")
    @classmethod
    def validate_ics_url(cls, v: str) -> str:
        return _validate_ics_entry(v)

    @field_validator("ics_urls")
    @classmethod
    def validate_ics_urls(cls, items: List[str]) -> List[str]:
        result: List[str] = []
        for item in items:
            normalized = _validate_ics_entry(item)
            if normalized:
                result.append(normalized)
        return result


class PickFileRequest(BaseModel):
    mode: Literal["file", "folder"] = "file"


def load_config() -> Dict[str, Any]:
    """Load per-PC config.local.json if present, falling back to template config.json."""
    source = LOCAL_CONFIG_PATH if LOCAL_CONFIG_PATH.exists() else CONFIG_PATH
    with source.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config: Dict[str, Any]) -> None:
    """Atomically write config.local.json so per-PC customizations stay out of Git."""
    tmp_path = LOCAL_CONFIG_PATH.with_suffix(".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp_path, LOCAL_CONFIG_PATH)


def normalize_profile_name(raw: Optional[str], strict: bool = False) -> str:
    """Normalize device profile names and reject invalid characters when strict."""
    if raw is None or not raw.strip():
        return "default"
    cleaned = raw.strip()
    if not PROFILE_RE.match(cleaned):
        if strict:
            raise HTTPException(
                status_code=422,
                detail="Nombre de perfil invalido (usa 1-32 letras, numeros, '-' o '_')",
            )
        return "default"
    return cleaned


def list_profile_names(config: Dict[str, Any]) -> List[str]:
    profiles = config.get("profiles", {})
    extra = sorted(k for k in profiles.keys() if k != "default") if isinstance(profiles, dict) else []
    return ["default", *extra]


def get_pages_for_profile(config: Dict[str, Any], profile: str) -> List[Dict[str, Any]]:
    if profile != "default":
        profiles = config.get("profiles", {})
        if isinstance(profiles, dict) and profile in profiles:
            return profiles[profile].get("pages", [])
    return config.get("pages", [])


def resolve_config_for_profile(config: Dict[str, Any], profile: str) -> Dict[str, Any]:
    return {
        "server": config.get("server", {}),
        "pages": get_pages_for_profile(config, profile),
    }


def get_client_settings_for_profile(config: Dict[str, Any], profile: str) -> Dict[str, Any]:
    if profile != "default":
        profiles = config.get("profiles", {})
        if isinstance(profiles, dict) and profile in profiles:
            client_cfg = profiles[profile].get("client", {})
            return client_cfg if isinstance(client_cfg, dict) else {}
    client_cfg = config.get("client", {})
    return client_cfg if isinstance(client_cfg, dict) else {}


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
active_clients: Dict[ClientSender, str] = {}


async def broadcast_config(config: Dict[str, Any], target_profile: str) -> None:
    """Push updated Stream Deck pages and client settings to matching WebSocket clients."""
    profiles = config.get("profiles", {})
    custom_profiles = set(profiles.keys()) if isinstance(profiles, dict) else set()

    for sender, client_profile in list(active_clients.items()):
        should_notify = (
            client_profile == target_profile
            or (target_profile == "default" and client_profile not in custom_profiles)
        )
        if not should_notify:
            continue
        payload = {"type": "config", "pages": get_pages_for_profile(config, client_profile)}
        client_data = get_client_settings_for_profile(config, client_profile)
        try:
            await sender(payload)
            if client_data:
                await sender({"type": "client_settings", "data": client_data})
        except Exception:
            active_clients.pop(sender, None)


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config")
async def get_config(profile: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    config = load_config()
    active_profile = normalize_profile_name(profile, strict=True)
    return {
        "profile": active_profile,
        "profiles": list_profile_names(config),
        "pages": get_pages_for_profile(config, active_profile),
        "client": get_client_settings_for_profile(config, active_profile),
        "server": config.get("server", {}),
    }


@app.put("/api/config")
async def update_config(
    payload: ConfigUpdatePayload,
    profile: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    config = load_config()
    active_profile = normalize_profile_name(profile, strict=True)
    pages_data = [page.model_dump() for page in payload.pages]

    if active_profile == "default":
        config["pages"] = pages_data
        if payload.client is not None:
            config["client"] = payload.client.model_dump(exclude_none=True)
    else:
        profiles = config.setdefault("profiles", {})
        if not isinstance(profiles, dict):
            profiles = {}
            config["profiles"] = profiles
        existing_entry = profiles.get(active_profile, {})
        next_entry: Dict[str, Any] = {"pages": pages_data}
        if payload.client is not None:
            next_entry["client"] = payload.client.model_dump(exclude_none=True)
        elif isinstance(existing_entry, dict) and "client" in existing_entry:
            next_entry["client"] = existing_entry["client"]
        profiles[active_profile] = next_entry

    save_config(config)
    await broadcast_config(config, active_profile)
    return {
        "profile": active_profile,
        "profiles": list_profile_names(config),
        "pages": pages_data,
        "client": get_client_settings_for_profile(config, active_profile),
        "server": config.get("server", {}),
    }


@app.delete("/api/config")
async def delete_profile_config(profile: str = Query(...)) -> Dict[str, Any]:
    config = load_config()
    target = normalize_profile_name(profile, strict=True)
    if target == "default":
        raise HTTPException(status_code=422, detail="No se puede eliminar el perfil default")

    profiles = config.get("profiles", {})
    if not isinstance(profiles, dict) or target not in profiles:
        raise HTTPException(status_code=404, detail=f"Perfil no encontrado: {target}")

    del profiles[target]
    save_config(config)

    default_pages = get_pages_for_profile(config, "default")
    for sender, client_profile in list(active_clients.items()):
        if client_profile == target:
            try:
                await sender({"type": "config", "pages": default_pages})
            except Exception:
                active_clients.pop(sender, None)

    return {
        "profile": "default",
        "profiles": list_profile_names(config),
        "pages": default_pages,
        "server": config.get("server", {}),
    }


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
    profile = normalize_profile_name(websocket.query_params.get("profile"))
    config = load_config()
    server_cfg = config.get("server", {})
    interval = float(server_cfg.get("telemetry_interval_sec", 1.0))
    lhm_url = server_cfg.get("lhm_url", "http://127.0.0.1:8085/data.json")
    send_lock = asyncio.Lock()

    async def send_safe(payload: Dict[str, Any]) -> None:
        async with send_lock:
            await websocket.send_json(payload)

    active_clients[send_safe] = profile
    await send_safe({"type": "config", "pages": get_pages_for_profile(config, profile)})
    client_data = get_client_settings_for_profile(config, profile)
    if client_data:
        await send_safe({"type": "client_settings", "data": client_data})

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
                latest_cfg = resolve_config_for_profile(load_config(), profile)
                ok, detail = execute_action(latest_cfg, action_id)
                await send_safe(
                    {"type": "ack", "action_id": action_id, "ok": ok, "detail": detail}
                )
    except WebSocketDisconnect:
        pass
    finally:
        active_clients.pop(send_safe, None)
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
