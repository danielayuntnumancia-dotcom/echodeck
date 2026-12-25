# Project: EchoDeck

## Overview
Ultralight client-server system to repurpose an **Amazon Echo Show 5 (2nd gen, `cronos`)** running **LineageOS 18.1 (Android 11) + GApps Core** as:
- **Autonomous mode (PC off):** clock, date, Open-Meteo weather, Google Calendar `.ics`, Google Home launcher (`Intent`), and Night/Idle dimming.
- **Dock mode (Windows 11 PC on):** hardware telemetry monitor (via LibreHardwareMonitor) and customizable Stream Deck panel over WebSocket.

## Hardware & Runtime Constraints
- **Target device:** MediaTek MT8163, **1 GB RAM**, fixed **960 × 480 px** landscape touch screen, always plugged in (`Stay awake`).
- Keep the client zero-framework (vanilla HTML/CSS/JS) and avoid heavy animations, large dependencies, or aggressive polling.
- Keep the Windows 11 host lightweight (Python + FastAPI/Uvicorn).

## Tech Stack
- **Host (`server/`):** Python 3.14+, FastAPI, Uvicorn, `httpx`, `pyautogui`, `pytest` (for tests).
- **Web Client (`client/web/`):** Vanilla HTML5, CSS3 (fixed `960×480` dark UI), ES6+ JavaScript.
- **Android Wrapper (`client/android-kiosk/`):** Minimal Android WebView Kiosk (Kotlin/Java) with `AndroidBridge` for native `Intent` (Google Home) and `.ics` fetch if CORS blocks WebView.

## Commands
- Create venv (from repo root): `python -m venv server\.venv`
- Install server deps: `server\.venv\Scripts\python.exe -m pip install -r server\requirements.txt`
- Run host server: `server\.venv\Scripts\python.exe server\main.py`
- Run server tests (once `tests/` is added): `server\.venv\Scripts\python.exe -m pytest server\tests`
- Check connected Echo Show 5: `adb devices -l`

## Code Conventions
- **Python (`server/`):** Type hints on all functions, small single-purpose modules (`main.py`, `telemetry.py`, `actions.py`), validate inputs before executing system actions.
- **Web (`client/web/`):** No build step, no external JS frameworks; all persistent user settings (host WS URL, weather coordinates, `.ics` URL, night hours) stored in `localStorage` with safe defaults.
- **Specs & Planning:** Follow `SPEC.md` as the source of truth; track implementation work in `tasks/plan.md` and `tasks/todo.md`.

## Boundaries
- **Always:** Preserve 960×480 layout compatibility and low memory footprint; verify changes with tests or reproducible runtime checks; keep `config.json` decoupled from client builds.
- **Ask first:** Adding new Python or Android dependencies, changing the WebSocket JSON contract in `SPEC.md`, running destructive git commands, or installing APKs on a connected device.
- **Never:** Commit `.env`, private `.ics` URLs, credentials, or large binary artifacts; embed Google Home inside WebView; use shell execution for untrusted external input.
