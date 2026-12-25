import asyncio
import json
import socket
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from actions import execute_action
from telemetry import fetch_telemetry

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
WEB_CLIENT_DIR = BASE_DIR.parent / "client" / "web"


def load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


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
    print("WebSocket URL(s) for Echo Show 5:")
    for ip in get_local_ipv4_addresses():
        print(f"  - ws://{ip}:{port}/ws")


app = FastAPI(title="EchoDeck Host")
if WEB_CLIENT_DIR.is_dir():
    app.mount("/preview", StaticFiles(directory=str(WEB_CLIENT_DIR), html=True), name="preview")


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    config = load_config()
    server_cfg = config.get("server", {})
    interval = float(server_cfg.get("telemetry_interval_sec", 1.0))
    lhm_url = server_cfg.get("lhm_url", "http://localhost:8085/data.json")
    send_lock = asyncio.Lock()

    async def send_safe(payload: Dict[str, Any]) -> None:
        async with send_lock:
            await websocket.send_json(payload)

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
                ok, detail = execute_action(config, action_id)
                await send_safe(
                    {"type": "ack", "action_id": action_id, "ok": ok, "detail": detail}
                )
    except WebSocketDisconnect:
        pass
    finally:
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
