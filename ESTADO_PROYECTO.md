# Estado del Proyecto — EchoDeck

*Actualizado: 2026-12-25*

## Logros de esta sesión
- **Corrección de telemetría RAM (`server/telemetry.py`):**
  - Diagnosticado en `http://127.0.0.1:8085/data.json` que `Virtual Memory → Data → Memory Used` (`/vram/data/2`) precedía a `Total Memory → Data → Memory Used` (`/ram/data/0`), causando lecturas de `16.9 / 34 GB` en lugar de `14.1 / 31.9 GB`.
  - Corregido el recorrido por ruta completa de ancestros (`full_path`) excluyendo `/vram/` y `virtual`, añadido test de regresión en `server/tests/test_telemetry.py` y apuntado `lhm_url` en `server/config.json` a `http://127.0.0.1:8085/data.json`.
- **Acciones de archivos del PC y tamaños de botón:**
  - Añadido el tipo de acción `open_file` en `server/actions.py` (`os.startfile` con validación de ruta existente) para abrir archivos y carpetas concretas de Windows.
  - Añadido soporte de tamaños (`1x1`, `2x1`, `1x2`, `2x2`) con cuadrícula densa y nuevos iconos SVG (`file`, `mic`, `music`, `power`) en `client/web/`.
- **Editor visual de Stream Deck (`client/editor/`, `/editor/`):**
  - Creada interfaz web en `http://127.0.0.1:8765/editor/` para gestionar páginas, botones, tamaños, colores, iconos y rutas con selector nativo de Windows (`POST /api/pick-file`), sincronizando cambios al instante por WebSocket (`PUT /api/config`).
- **Aislamiento por PC y perfiles por dispositivo:**
  - Implementado `server/config.local.json` (ignorado en `.gitignore`, usando `config.json` solo como plantilla) para evitar conflictos de Git entre el PC principal y el PC del despacho.
  - Añadido soporte de perfiles por dispositivo (`?profile=...` en `GET/PUT/DELETE /api/config` y `/ws`, selector de perfil en `/editor/` y campo **Perfil de dispositivo** en Ajustes de `client/web/`).
- **Calendario `.ics` y hora del Echo Show 5:**
  - Ajustada la zona horaria del Echo Show 5 (`G091MK0720340AQF`) a `Europe/Madrid` (`CET`).
  - Añadido envío opcional de `client_settings` (`ics_url`, `ics_urls`, `weather_lat`, `weather_lon`) desde `/editor/` al dispositivo (`SPEC.md`, `main.py`, `app.js`), soporte de eventos repetitivos `RRULE` (`DAILY`, `WEEKLY`, `MONTHLY`, `YEARLY`) y **múltiples calendarios `.ics`** con etiquetas opcionales (`Nombre | URL`).
  - Suite completa de pruebas en verde (`18 passed` en `server/tests/`), APK recompilado (`BUILD SUCCESSFUL`) e instalado en el Echo Show 5 con conexión WiFi verificada.
- **Diagnóstico de Google Home:** Comprobado vía `adb shell pm list packages` que el Echo Show 5 corre LineageOS 18.1 sin GApps (`com.google.android.gms` / `com.android.vending` no instalados).

## Tareas pendientes para la próxima
1. **Google Home y cuenta de Google en el Echo Show 5:**
   - Preparar e instalar un paquete ligero de **GApps para Android 11 / ARM 32-bit** (ej. MindTheGApps o OpenGApps Pico para cuidar el 1 GB de RAM) desde el recovery del dispositivo (`cronos`).
   - Iniciar sesión con la cuenta de Google, instalar **Google Home** desde Play Store y comprobar que el botón **Abrir Google Home** de EchoDeck abre la app con los electrodomésticos vinculados.
2. **Despliegue en la tablet del despacho:**
   - Clonar el repositorio en el PC del despacho, configurar `server/.venv` + LibreHardwareMonitor (`127.0.0.1:8085`), instalar `client/android-kiosk/app/build/outputs/apk/debug/app-debug.apk` en la tablet y apuntar su **WebSocket del PC** al PC del despacho.
3. **Ajustes finos opcionales:**
   - Verificar en vivo varios calendarios `.ics` simultáneos en el Echo Show 5 y, si se usa pantalla grande en tablet, ajustar opcionalmente el tamaño máximo del reloj en CSS.
