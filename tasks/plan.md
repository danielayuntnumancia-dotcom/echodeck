# Implementation Plan: EchoDeck

## Overview
Build and verify EchoDeck end-to-end across its three core layers defined in `SPEC.md`: (1) the Windows 11 Python/FastAPI host (`server/`), (2) the fixed `960×480` zero-framework web UI (`client/web/`), and (3) the minimal Android WebView Kiosk wrapper (`client/android-kiosk/`) for LineageOS 18.1 on the Echo Show 5 (1 GB RAM).

## Architecture Decisions
- **Zero-framework web client:** Vanilla HTML/CSS/JS in `client/web/` with no bundler or runtime framework to stay well within the Echo Show 5's 1 GB RAM limit.
- **No hardcoded IP/location lock-in:** Because the user should not have to edit JS files when DHCP changes the PC IP, the host will display its detected LAN IP(s) on startup and serve a discovery/health endpoint, while `client/web/` will provide an in-app Settings modal persisted in `localStorage` (WS URL, weather lat/lon, `.ics` URL, night mode hours).
- **Resilient `.ics` calendar fetching:** Google Calendar private `.ics` feeds often lack CORS headers for browser `fetch`. `client/web/` will implement a lightweight pure-JS `.ics` parser and support both direct fetch / `AndroidBridge` native fetch (Phase 3) and optional host proxy fallback when docked.
- **Safe action execution & validation:** `server/actions.py` will validate `action_id` strictly against `config.json` and support structured action types (`command`, `hotkey`, `media`/volume) with clear error/ack reporting.
- **Externalized tasks:** Tasks and checkpoints are tracked in `tasks/todo.md`.

## Task List

### Phase 1: Windows 11 Host (`server/`)
- [x] Task 1: Set up Python virtual environment, dev/test deps (`pytest`), and startup LAN IP detection
- [x] Task 2: Harden and unit-test `telemetry.py` (LibreHardwareMonitor parser + offline fallback)
- [x] Task 3: Harden and unit-test `actions.py` & `main.py` WebSocket flow (`config`, `telemetry`, `action`/`ack`, HTTP `/preview` route)

### Checkpoint: Phase 1 (Host Verified)
- [x] All server unit tests pass; `/health` and `/ws` verified locally; LAN IP printed cleanly on startup

### Phase 2: Web Client `960×480` (`client/web/`)
- [x] Task 4: Add in-app Settings drawer (`localStorage` for WS URL, Open-Meteo lat/lon, `.ics` URL, night schedule) + `ack` feedback
- [x] Task 5: Implement multi-page Stream Deck grid + clean SVG/Unicode icons (`icon` field) + page switcher
- [x] Task 6: Implement lightweight `.ics` parser and Google Calendar upcoming events view
- [x] Task 7: Implement Night / Idle dimming mode (scheduled hours + inactivity timeout)

### Checkpoint: Phase 2 (Web UI Verified)
- [x] UI verified at `960×480` in browser/DevTools in both Autonomous mode and Dock mode connected to local `server/main.py`

### Phase 3: Android Kiosk Wrapper (`client/android-kiosk/`)
- [x] Task 8: Scaffold minimal Kotlin/Java Android WebView project (landscape `960×480`, immersive fullscreen, `FLAG_KEEP_SCREEN_ON`)
- [x] Task 9: Implement `AndroidBridge` (`openGoogleHome()` Intent + native `.ics` fetch helper) and bundle `client/web` assets
- [ ] Task 10: Build APK and verify via ADB on the Echo Show 5 (LineageOS 18.1) *(APK deployed, RAM ~62 MB, Stream Deck & Google Home verified; LHM live telemetry pending LHM setup)*

### Checkpoint: Phase 3 (Device End-to-End Verified)
- [ ] Echo Show 5 runs autonomously (clock, weather, calendar, Google Home Intent) and transitions smoothly to Dock mode over WiFi

### Phase 4: Optional Enhancements (Deferred)
- [ ] Task 11: Bidirectional button state / Windows autostart task + optional push-to-talk

## Risks and Mitigations
| Risk | Impact | Mitigation |
|---|---|---|
| PC LAN IP changes via DHCP (`192.168.1.153` today vs `.100` in starter `app.js`) | High | Print detected LAN IP in server console + provide in-UI Settings modal saved in `localStorage` |
| Google Calendar `.ics` blocked by CORS in WebView | High | Implement pure-JS parser + fetch via `AndroidBridge` in Android wrapper; fallback test fixture for browser dev |
| LibreHardwareMonitor not running or sensor names differ by CPU/GPU | Med | Return `null` gracefully in `telemetry.py`, unit-test multiple sensor tree variants, document LHM Web Server setup |
| Echo Show 5 (1 GB RAM) OOM or WebView stutter | High | Zero JS frameworks, 1s telemetry throttling, avoid polling/DOM thrashing, launch Google Home externally via `Intent` |
| Echo Show 5 not yet visible in `adb devices -l` | Med | Confirm USB Debugging in LineageOS Developer Options or ADB over WiFi before Phase 3 deployment |

## Open Questions
- Confirm whether **LibreHardwareMonitor** is already installed on Windows 11 or needs to be installed/configured on port `8085`.
- Confirm whether **Android Studio / Android SDK** is installed on Windows 11 before starting Phase 3, or if Phase 3 will be built with Gradle CLI / Android Studio.
