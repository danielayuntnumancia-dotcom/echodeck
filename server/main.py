import asyncio
import json
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from actions import execute_action
from telemetry import fetch_telemetry

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"


def load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


app = FastAPI(title="EchoDeck Host")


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

    await websocket.send_json({"type": "config", "pages": config.get("pages", [])})

    async def send_telemetry_loop() -> None:
        while True:
            telemetry = await fetch_telemetry(lhm_url)
            await websocket.send_json({"type": "telemetry", "data": telemetry})
            await asyncio.sleep(interval)

    telemetry_task = asyncio.create_task(send_telemetry_loop())

    try:
        while True:
            message = await websocket.receive_json()
            if message.get("type") == "action":
                action_id = message.get("action_id", "")
                ok, detail = execute_action(config, action_id)
                await websocket.send_json(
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
    uvicorn.run(
        "main:app",
        host=cfg.get("host", "0.0.0.0"),
        port=int(cfg.get("port", 8765)),
        reload=False,
    )
