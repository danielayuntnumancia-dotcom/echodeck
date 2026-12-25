# EchoDeck

Sistema cliente-servidor ultraligero para reutilizar un **Amazon Echo Show 5 (2ª gen, `cronos`)** con **LineageOS 18.1 (Android 11)** como reloj/calendario/domótica autónomo cuando el PC está apagado y como **Monitor de Hardware + Stream Deck** por WiFi cuando tu PC con Windows 11 está encendido.

Consulta la especificación completa en [`SPEC.md`](SPEC.md) y el plan de trabajo en [`tasks/plan.md`](tasks/plan.md).

## Estructura del proyecto

```text
echodeck/
├── AGENTS.md                # Reglas y convenciones para agentes/desarrollo
├── SPEC.md                  # Especificación técnica del sistema
├── tasks/
│   ├── plan.md              # Plan de implementación por fases
│   └── todo.md              # Lista de tareas y criterios de verificación
├── server/                  # Host en Windows 11 (Python + FastAPI + WebSocket)
│   ├── main.py
│   ├── telemetry.py
│   ├── actions.py
│   ├── config.json
│   └── requirements.txt
└── client/
    ├── web/                 # Interfaz 960×480 HTML/CSS/JS ultraligera
    └── android-kiosk/       # Wrapper Android minimalista (Fase 3)
```

## Requisitos en Windows 11

1. **Python 3.11+** (verificado en este equipo: Python 3.14.6).
2. **LibreHardwareMonitor** ejecutándose con su servidor web interno activado en `http://localhost:8085/data.json` (*Options → Remote Web Server → Run*).
3. **Puerto TCP `8765`** accesible en la red local (regla de entrada en Firewall de Windows para que el Echo Show 5 pueda conectarse al PC).
4. **ADB (`platform-tools`)** si vas a instalar o depurar el APK en el Echo Show 5 por USB/WiFi (`adb devices -l`).

## Puesta en marcha rápida (Servidor)

```powershell
python -m venv server\.venv
server\.venv\Scripts\python.exe -m pip install -r server\requirements.txt
server\.venv\Scripts\python.exe server\main.py
```

Comprobación rápida de salud:
- Abrir `http://localhost:8765/health` → debe responder `{"status":"ok"}`.

## Arranque automático en Windows 11

- **EchoDeck Host en segundo plano:** ejecuta `powershell -ExecutionPolicy Bypass -File server\start-echodeck.ps1` (o usa el acceso directo `EchoDeckHost.lnk` en la carpeta `shell:startup` para iniciarlo automáticamente al entrar en Windows).
- **LibreHardwareMonitor:** ábrelo y deja activadas en `Options` las opciones `Remote Web Server → Run` (puerto `8085`), `Run On Windows Startup`, `Start Minimized` y `Minimize On Close`.

## Editor visual y perfiles por dispositivo

- Abre `http://127.0.0.1:8765/editor/` en tu navegador para editar páginas, tamaños de botón (`1x1`, `2x1`, `1x2`, `2x2`), colores, iconos y accesos a archivos/carpetas del PC.
- El servidor guarda los cambios en `server/config.local.json` (ignorado por Git) para que cada PC mantenga su propia configuración sin conflictos al hacer `git pull`.
- En el editor puedes crear perfiles distintos (ej. `default`, `tablet`) y elegir en **Ajustes** de cada dispositivo qué perfil usa (`ws://<IP>:8765/ws?profile=tablet`).
