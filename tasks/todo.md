# EchoDeck Tasks

## Phase 1: Windows 11 Host (`server/`)

### Task 1: Python venv, test setup, and LAN IP startup banner
**Description:** Create an isolated virtual environment under `server/.venv`, install `server/requirements.txt` plus `pytest` (in a `requirements-dev.txt` or documented dev dependency), and enhance `server/main.py` startup so it logs the PC's detected LAN IP(s) and `ws://<IP>:8765/ws` URL automatically.

**Acceptance criteria:**
- [x] `server/.venv` exists and installs `fastapi`, `uvicorn[standard]`, `httpx`, `pyautogui`, and `pytest`.
- [x] Running `server/main.py` logs the detected local IPv4 address(es) and exact WebSocket URL (`ws://<LAN_IP>:8765/ws`).
- [x] `GET /health` returns `200 {"status": "ok"}`.

**Verification:**
- [x] `server\.venv\Scripts\python.exe -m pip check` exits 0.
- [x] Manual check: start server briefly and probe `/health` in the same command.

**Dependencies:** None

**Files likely touched:**
- `server/requirements-dev.txt`
- `server/main.py`

**Estimated scope:** Small (1-2 files)

---

### Task 2: Harden and unit-test LibreHardwareMonitor telemetry parser
**Description:** Add unit tests for `server/telemetry.py` covering Intel/AMD/NVIDIA sensor trees, comma/dot decimals, missing fields, and LHM offline fallback. Fix any edge cases discovered (e.g., multiple disks or fallback sensor labels).

**Acceptance criteria:**
- [x] `fetch_telemetry` returns all expected keys cleanly (`None` when LHM is unreachable or a sensor is absent).
- [x] Unit tests cover normal LHM JSON, European decimal commas, AMD `Tctl/Tdie` vs Intel `CPU Package`, and connection failure.

**Verification:**
- [x] Tests pass: `server\.venv\Scripts\python.exe -m pytest server\tests\test_telemetry.py`

**Dependencies:** Task 1

**Files likely touched:**
- `server/telemetry.py`
- `server/tests/test_telemetry.py`

**Estimated scope:** Small (2 files)

---

### Task 3: Harden and unit-test actions, config validation, and WebSocket loop
**Description:** Add unit tests for `server/actions.py` and the WebSocket `/ws` endpoint (`config`, `telemetry`, `action` -> `ack`). Also optionally mount/serve `client/web` at `/preview` (or static route) on the host so the `960×480` UI can be tested locally in a browser without CORS issues during Phase 2.

**Acceptance criteria:**
- [x] Unknown `action_id` and unsupported action types return `ok: false` with a clear `detail` message.
- [x] `command` and `hotkey` actions are unit-tested (mocked subprocess/pyautogui so tests never trigger side effects).
- [x] WebSocket integration test verifies initial `config` frame, `telemetry` frame, and `action` -> `ack` roundtrip.

**Verification:**
- [x] Tests pass: `server\.venv\Scripts\python.exe -m pytest server\tests`

**Dependencies:** Task 1, Task 2

**Files likely touched:**
- `server/actions.py`
- `server/main.py`
- `server/tests/test_actions.py`
- `server/tests/test_ws.py`

**Estimated scope:** Medium (3-4 files)

---

## Checkpoint: After Tasks 1-3 (Phase 1 Host)
- [x] All tests pass: `server\.venv\Scripts\python.exe -m pytest server\tests`
- [x] `/health` and `/ws` verified locally at runtime
- [x] Review with user before starting Phase 2

---

## Phase 2: Web Client `960×480` (`client/web/`)

### Task 4: In-app Settings modal (`localStorage`) + action `ack` feedback
**Description:** Remove hardcoded dependence on `192.168.1.100` and fixed weather coordinates by adding a lightweight Settings button/modal in `client/web/` persisted in `localStorage` (WS URL, weather latitude/longitude, `.ics` URL, night hours), plus subtle visual feedback on Stream Deck buttons when `ack` arrives.

**Acceptance criteria:**
- [x] Changing WS URL in Settings reconnects WebSocket immediately and persists across page reloads.
- [x] Default WS URL auto-derives host from `location.hostname` when served from the PC preview, or falls back cleanly to stored setting.
- [x] Stream Deck buttons flash success/error state on `ack` message.

**Verification:**
- [x] Browser/DevTools check at `960×480` viewport with zero console errors.

**Dependencies:** Task 3

**Files likely touched:**
- `client/web/index.html`
- `client/web/styles.css`
- `client/web/app.js`

**Estimated scope:** Medium (3 files)

---

### Task 5: Multi-page Stream Deck grid and icons
**Description:** Extend `renderDeck(pages)` in `client/web/app.js` and `styles.css` so multiple pages from `config.json` can be switched on touch screens and each button renders an inline SVG/Unicode icon based on `button.icon`.

**Acceptance criteria:**
- [x] Multiple pages in `config.json` render page-switcher pills/buttons cleanly inside `960×480`.
- [x] Buttons render icons cleanly without external icon font CDNs (works offline).

**Verification:**
- [x] Manual/DevTools visual check at `960×480` with >= 2 pages in `config.json`.

**Dependencies:** Task 4

**Files likely touched:**
- `client/web/index.html`
- `client/web/styles.css`
- `client/web/app.js`
- `server/config.json`

**Estimated scope:** Medium (4 files)

---

### Task 6: Lightweight `.ics` calendar parser and event list
**Description:** Implement a minimal, zero-dependency `.ics` (VEVENT) parser in `client/web/app.js` supporting `SUMMARY`, `DTSTART`, `DTEND`, and upcoming filtering, fetching via `AndroidBridge` when available or standard `fetch` (plus optional local test sample).

**Acceptance criteria:**
- [x] Valid `.ics` text parses into today's/upcoming sorted events displayed in `#calendar-list`.
- [x] Missing URL, offline state, or parse failure degrades gracefully without breaking clock/weather/WebSocket.

**Verification:**
- [x] Pure-JS parser verified against sample `.ics` strings (via Node/browser console check).

**Dependencies:** Task 4

**Files likely touched:**
- `client/web/app.js`
- `client/web/styles.css`

**Estimated scope:** Small (2 files)

---

### Task 7: Night / Idle dimming mode
**Description:** Add scheduled night palette/dimming (e.g. dark amber low-glare overlay between configurable hours) and optional inactivity dimming that restores immediately on touch.

**Acceptance criteria:**
- [x] Night mode activates automatically within configured hours or inactivity threshold.
- [x] Touching anywhere wakes the screen cleanly without firing underlying deck buttons accidentally on wake.

**Verification:**
- [x] Browser/DevTools check simulating night schedule and touch wake at `960×480`.

**Dependencies:** Task 4

**Files likely touched:**
- `client/web/index.html`
- `client/web/styles.css`
- `client/web/app.js`

**Estimated scope:** Medium (3 files)

---

## Checkpoint: After Tasks 4-7 (Phase 2 Web UI)
- [x] `960×480` layout fits with zero overflow/scrollbars on all views
- [x] Autonomous ↔ Dock mode transition verified by starting and stopping `server/main.py`
- [x] Review with user before starting Phase 3

---

## Phase 3: Android Kiosk Wrapper (`client/android-kiosk/`)

### Task 8: Scaffold minimal Android WebView Kiosk app
**Description:** Create the minimal Gradle/Kotlin (or Java) Android project in `client/android-kiosk/` targeting Android 11 (API 30, LineageOS 18.1) with fixed landscape orientation, immersive fullscreen, `FLAG_KEEP_SCREEN_ON`, and local asset loading.

**Acceptance criteria:**
- [x] Project compiles cleanly into a debug APK.
- [x] App launches fullscreen in landscape with `FLAG_KEEP_SCREEN_ON` and loads `file:///android_asset/web/index.html`.

**Verification:**
- [x] Gradle build succeeds (`assembleDebug`) with zero errors.

**Dependencies:** Task 7

**Files likely touched:**
- `client/android-kiosk/...`

**Estimated scope:** Large (break into Gradle scaffold + MainActivity if needed)

---

### Task 9: Implement `AndroidBridge` (Google Home Intent + `.ics` fetch) and asset sync
**Description:** Expose `window.AndroidBridge.openGoogleHome()` (launching `com.google.android.apps.chromecast.app`) and a background `.ics` fetch bridge so Google Calendar works without CORS errors on the Echo Show 5.

**Acceptance criteria:**
- [x] Clicking "Abrir Google Home" opens the Google Home app via Android `Intent` (or shows a friendly toast if not installed).
- [ ] `.ics` URL configured in `client/web/` loads calendar events inside Android WebView.

**Verification:**
- [x] Verified on the Echo Show 5 via UI interaction (`Google Home` Intent and `Stream Deck` working).

**Dependencies:** Task 8

**Files likely touched:**
- `client/android-kiosk/...`
- `client/web/app.js`

**Estimated scope:** Medium (2-4 files)

---

### Task 10: Deploy and verify end-to-end on Echo Show 5 (LineageOS 18.1)
**Description:** Connect Echo Show 5 via ADB (USB or WiFi), install APK, verify RAM footprint, LibreHardwareMonitor telemetry, Stream Deck actions, and disconnect/reconnect recovery.

**Acceptance criteria:**
- [x] `adb install` succeeds on Echo Show 5 (`cronos`).
- [x] Autonomous mode works with PC off; Dock mode unlocks automatically when PC host runs (`192.168.1.134` -> `ws://192.168.1.153:8765/ws`).

**Verification:**
- [x] Live device test with `adb devices -l` and `adb shell dumpsys meminfo` (`~62 MB` total PSS).

**Dependencies:** Task 9

**Files likely touched:**
- `README.md` (device install notes if needed)

**Estimated scope:** Small (1 file + device check)

---

## Checkpoint: After Tasks 8-10 (Phase 3 Complete)
- [ ] Full end-to-end verification on Echo Show 5 passed
- [ ] Ready for daily use / optional Phase 4 enhancements
