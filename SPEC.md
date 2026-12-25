# ESPECIFICACIÓN DEL PROYECTO: EchoDeck (Echo Show 5 2ª Gen)

## 1. Objetivo General
Desarrollar un sistema cliente-servidor ultraligero para reutilizar un **Amazon Echo Show 5 (2ª generación, codename `cronos`)** flasheado con **LineageOS 18.1 (Android 11) + GApps Core**, eliminando Alexa y la publicidad de Amazon.

El dispositivo debe funcionar de forma autónoma cuando el PC esté apagado (reloj, tiempo, calendario y acceso a domótica) y desbloquear automáticamente las funciones de **Stream Deck + Monitor de hardware** por WiFi cuando el PC con Windows 11 esté encendido.

---

## 2. Restricciones Críticas de Hardware
* **Dispositivo cliente:** Echo Show 5 (2ª gen).
* **CPU / RAM:** MediaTek MT8163, **1 GB de RAM** (crítico: minimizar consumo de memoria, evitar frameworks pesados, evitar polling agresivo).
* **Pantalla:** **960 × 480 px** (formato muy apaisado, orientación horizontal fija, táctil).
* **Energía:** Siempre conectado a corriente (`Stay awake` activado).
* **Sistema Operativo:** LineageOS 18.1 (Android 11).

---

## 3. Arquitectura del Sistema (2 Módulos)

### Módulo A: Cliente "EchoDeck" (Dispositivo Echo Show 5)
Aplicación ligera que se ejecuta localmente en el Echo Show (WebView Kiosk en Android / APK nativo ligero en Kotlin/Java). Debe funcionar **sin depender de que el PC esté encendido**.

#### Modos de Operación (Transición Automática)
1. **Modo Autónomo (PC Apagado / WebSocket desconectado):**
   * **Reloj y fecha:** Actualización local en tiempo real.
   * **Meteorología:** Consulta periódica ligera a la API pública **Open-Meteo** (sin API key).
   * **Calendario:** Lectura y parseo ligero de la URL privada `.ics` de Google Calendar (próximos eventos del día/semana).
   * **Acceso a Domótica:** Botón directo que lanza la app oficial de **Google Home** mediante un `Intent` de Android (no embeber Google Home en segundo plano para ahorrar RAM).
   * **Modo Noche / Reposo:** Atenuación de brillo o paleta oscura/ámbar programable por horario (ej. 23:00 a 07:00) o tras X minutos de inactividad.

2. **Modo Dock / PC Conectado (PC Encendido / WebSocket conectado):**
   * El cliente intenta reconectar de forma silenciosa cada 3-5 segundos a la IP fija del PC (`ws://<IP_PC>:<PUERTO>/ws`).
   * Al establecer conexión, se **desbloquean** dos vistas adicionales (accesibles por pestañas o deslizamiento):
     * **Monitor de Hardware (Telemetría en tiempo real):** Uso de CPU (%), RAM (%), Disco (%), GPU (%) y temperaturas (°C) de CPU/GPU.
     * **Panel Stream Deck (Atajos táctiles):** Cuadrícula personalizable (ej. 4×2 o 5×2 por página) con soporte para carpetas/páginas y botones que envían comandos JSON al servidor.
   * Si se pierde la conexión (PC apagado o en suspensión), la app vuelve de forma limpia y sin errores al **Modo Autónomo**.

---

### Módulo B: Servidor Local "EchoDeck Host" (PC con Windows 11)
Servicio ligero en segundo plano (Python con **FastAPI + WebSockets**, o **Node.js**) que se inicia con Windows.

#### Funciones Principales
1. **Servidor WebSocket:**
   * Escucha en la red local (ej. `0.0.0.0:8765`).
   * Envía paquetes JSON con telemetría cada 1 segundo mientras haya un cliente conectado.
   * Recibe comandos JSON de los botones pulsados en el Echo Show y devuelve confirmación (`ack`/estado).
2. **Recolección de Telemetría (Sin drivers propios):**
   * Integración con **LibreHardwareMonitor** (servidor web integrado en `http://localhost:8085/data.json`) para extraer temperaturas y cargas reales de CPU, GPU, RAM y discos.
3. **Ejecución de Acciones (Stream Deck):**
   * Lanzar ejecutables/programas y scripts (PowerShell/CMD).
   * Enviar atajos de teclado / macros (`pyautogui` / `keyboard` o similar).
   * Control de audio/multimedia y acciones de sistema (volumen, mute, suspender, apagar).
   * Soporte opcional para estado bidireccional (ej. mostrar en el botón si el micro o OBS están activos).
4. **Configuración Desacoplada:**
   * Archivo `config.json` para definir páginas, botones, iconos, colores y acciones sin necesidad de recompilar el cliente.

---

## 4. Contrato de Comunicación (Esquema JSON sugerido)

### Servidor → Cliente (Telemetría, cada 1s)
```json
{
  "type": "telemetry",
  "data": {
    "cpu_load": 24.5,
    "cpu_temp": 48,
    "ram_used_gb": 11.2,
    "ram_total_gb": 32.0,
    "gpu_load": 15.0,
    "gpu_temp": 44,
    "disk_c_pct": 62
  }
}
```

### Cliente → Servidor (Acción de Botón)
```json
{
  "type": "action",
  "action_id": "open_obs"
}
```

### Servidor → Cliente (Sincronización de Botones al conectar)
```json
{
  "type": "config",
  "pages": [
    {
      "id": "main",
      "title": "Principal",
      "buttons": [
        { "id": "open_obs", "label": "OBS Studio", "icon": "video", "color": "#2563eb" }
      ]
    }
  ]
}
```

### Servidor → Cliente (Ajustes opcionales de cliente por perfil)
```json
{
  "type": "client_settings",
  "data": {
    "ics_url": "https://calendar.google.com/calendar/ical/.../basic.ics",
    "ics_urls": [
      "Personal | https://calendar.google.com/calendar/ical/.../basic.ics",
      "Trabajo | https://calendar.google.com/calendar/ical/.../basic.ics"
    ],
    "weather_lat": 40.07,
    "weather_lon": -3.85
  }
}
```

---

## 5. Estructura de Carpetas Sugerida
```text
echodeck/
├── SPEC.md                  # Este documento
├── server/                  # Host en Windows 11
│   ├── main.py              # FastAPI + WebSocket server
│   ├── telemetry.py         # Parser de LibreHardwareMonitor (data.json)
│   ├── actions.py           # Ejecutor de comandos/atajos/scripts
│   ├── config.json          # Definición de botones y páginas
│   └── requirements.txt
└── client/                  # App en Echo Show 5 (960x480)
    ├── web/                 # UI HTML/CSS/JS ultraligera (si usa WebView Kiosk)
    │   ├── index.html
    │   ├── styles.css       # Optimizado para 960x480, tema oscuro
    │   └── app.js           # Lógica de modos (Autónomo vs Dock) + Open-Meteo + ICS
    └── android-kiosk/       # Wrapper Android minimalista (WebView fullscreen + Intent Google Home)
```

---

## 6. Fases de Implementación Recomendadas
1. **Fase 1 (Host):** Levantar servidor WebSocket en Python + lectura de `LibreHardwareMonitor` + ejecución básica de 2-3 acciones desde `config.json`.
2. **Fase 2 (UI Web 960×480):** Construir la interfaz con transición automática entre Modo Autónomo (reloj + Open-Meteo + `.ics`) y Modo Dock (monitor + botones).
3. **Fase 3 (Wrapper Android):** Empaquetar la UI en un `WebView` minimalista en Android Studio con soporte para `Intent` hacia Google Home y modo inmersivo sin barras del sistema.
4. **Fase 4 (Opcional - Voz):** Añadir botón *push-to-talk* en pantalla que envíe audio corto al PC o use reconocimiento local ligero para disparar acciones sin mantener escucha continua en segundo plano.
