# Estado del Proyecto — EchoDeck

*Actualizado: 2026-12-25*

## Logros de esta sesión
- **Repositorio y planificación:** Inicializado Git en `main` y sincronizado con `https://github.com/danielayuntnumancia-dotcom/echodeck.git`; creados `.gitignore`, `AGENTS.md`, `README.md`, `tasks/plan.md` y `tasks/todo.md`.
- **Fase 1 — Host Windows 11 (`server/`):**
  - Creado entorno virtual `server/.venv` con dependencias y suite de pruebas (`server/requirements-dev.txt`, `server/pytest.ini`, `server/tests/`).
  - Endurecidos `server/telemetry.py` (exclusión de memoria virtual, detección de disco `C:` y fallback), `server/actions.py` (validación de acciones y teclas) y `server/main.py` (banner con IP LAN `192.168.1.153`, ruta `/preview/` y manejo seguro de JSON/WebSocket).
  - Verificados `11` tests unitarios/integración en verde (`pytest`).
- **Fase 2 — Interfaz Web (`client/web/`):**
  - Implementado modal de **Ajustes** persistido en `localStorage` (`wsUrl`, coordenadas Open-Meteo, URL `.ics`, horario nocturno y activación opcional de Modo Noche automático).
  - Añadido **Stream Deck** multipágina (`Principal` y `Multimedia` en `server/config.json`) con iconos SVG inline 100% offline y feedback de `ack`.
  - Implementado parser `.ics` puro en JS (con puente asíncrono para Android) y **Modo Noche / Reposo** con despertar sin pulsar botones subyacentes.
  - Ajustado el viewport responsive (`device-width` + `100% × 100%` + `clamp(...)`) para encajar en la densidad real del Echo Show 5 (`Override density: 174` → ~`883×441` CSS px) y verificado en Chrome DevTools sin errores de consola.
- **Fase 3 — Wrapper Android Kiosk (`client/android-kiosk/`):**
  - Creado proyecto Gradle Java minimalista (`Activity` + `WebView` inmersivo, `FLAG_KEEP_SCREEN_ON`, `AndroidBridge.openGoogleHome()` y `fetchTextAsync()`).
  - Compilado `app-debug.apk` con `gradle-8.14.3` (`compileSdk 35`, `targetSdk 30`) e instalado en el **Amazon Echo Show 5 (2ª gen, `cronos`, LineageOS 18.1, serial `G091MK0720340AQF`)** con consumo medido de `63511 KB` (~62 MB PSS).
  - Verificada conexión WiFi en tiempo real (`192.168.1.134` → `ws://192.168.1.153:8765/ws`), botones de Stream Deck y botón de Google Home en el dispositivo.
- **Herramientas Windows 11:** Instalado `LibreHardwareMonitor 0.9.6` (con `PawnIO 2.2.0`) vía `winget`, preconfigurado en `127.0.0.1:8085` y creados `server/start-echodeck.ps1` y accesos directos de Menú Inicio / Startup.

## Tareas pendientes para la próxima
1. **Corregir lectura de RAM usada en Monitor PC (`server/telemetry.py`):**
   - Inspeccionar el árbol JSON real de `http://127.0.0.1:8085/data.json` con LibreHardwareMonitor abierto como Administrador para localizar la causa del valor incorrecto de RAM usada y cubrir el caso con prueba unitaria.
2. **Desarrollar aplicación/plataforma visual de edición del Stream Deck:**
   - Interfaz (ej. ruta `/editor` servida desde FastAPI) para crear, editar y reordenar páginas y botones guardando en `server/config.json` y resincronizando por WebSocket.
   - Soporte de **tamaños** distintos por botón (ej. `1×1`, `2×1`, `1×2`, `2×2` en la cuadrícula de `client/web/`), **colores** e **iconos** configurables.
3. **Ampliar acciones del servidor (`server/actions.py`):**
   - Añadir acción segura para abrir **archivos y carpetas concretas del PC** (ej. tipo `open_file` mediante `os.startfile`), además de programas y atajos de teclado.
4. **Pendientes menores de verificación en dispositivo:**
   - Probar en vivo una URL `.ics` real de Google Calendar en el Echo Show 5.
   - Ajustar la zona horaria del Echo Show 5 en LineageOS (`SST` → `Europe/Madrid`) si se desea hora local española en el reloj.
