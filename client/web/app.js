const WS_URL = "ws://192.168.1.100:8765/ws";
const WEATHER_LAT = 40.07;
const WEATHER_LON = -3.85;

let ws = null;

function updateClock() {
  const now = new Date();
  document.getElementById("clock").textContent = now.toLocaleTimeString("es-ES", {
    hour: "2-digit",
    minute: "2-digit",
  });
  document.getElementById("date").textContent = now.toLocaleDateString("es-ES", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

async function updateWeather() {
  try {
    const url = `https://api.open-meteo.com/v1/forecast?latitude=${WEATHER_LAT}&longitude=${WEATHER_LON}&current_weather=true`;
    const res = await fetch(url);
    const data = await res.json();
    const temp = data.current_weather?.temperature;
    document.getElementById("weather").textContent =
      temp !== undefined ? `${temp}°C en exterior` : "Tiempo no disponible";
  } catch {
    document.getElementById("weather").textContent = "Sin conexión al tiempo";
  }
}

function setConnectedState(connected) {
  const dot = document.getElementById("conn-dot");
  const text = document.getElementById("conn-text");
  dot.className = `dot ${connected ? "online" : "offline"}`;
  text.textContent = connected ? "PC Conectado" : "Modo Autónomo";

  document.querySelectorAll(".dock-only").forEach((btn) => {
    btn.disabled = !connected;
  });

  if (!connected) {
    switchView("home");
  }
}

function switchView(viewId) {
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.querySelectorAll(".tab").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewId}`)?.classList.add("active");
  document.querySelector(`.tab[data-view="${viewId}"]`)?.classList.add("active");
}

function renderDeck(pages) {
  const grid = document.getElementById("deck-grid");
  grid.innerHTML = "";
  const buttons = pages?.[0]?.buttons || [];
  buttons.forEach((b) => {
    const btn = document.createElement("button");
    btn.className = "deck-btn";
    btn.style.background = b.color || "#2563eb";
    btn.textContent = b.label;
    btn.onclick = () => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "action", action_id: b.id }));
      }
    };
    grid.appendChild(btn);
  });
}

function updateTelemetry(d) {
  document.getElementById("m-cpu").textContent = d.cpu_load != null ? `${d.cpu_load}%` : "--%";
  document.getElementById("m-cpu-t").textContent = d.cpu_temp != null ? `${d.cpu_temp}°C` : "--°C";
  document.getElementById("m-gpu").textContent = d.gpu_load != null ? `${d.gpu_load}%` : "--%";
  document.getElementById("m-gpu-t").textContent = d.gpu_temp != null ? `${d.gpu_temp}°C` : "--°C";
  document.getElementById("m-ram").textContent = d.ram_used_gb != null ? `${d.ram_used_gb} GB` : "-- GB";
  document.getElementById("m-ram-tot").textContent = d.ram_total_gb != null ? `de ${d.ram_total_gb} GB` : "de -- GB";
  document.getElementById("m-disk").textContent = d.disk_c_pct != null ? `${d.disk_c_pct}%` : "--%";
}

function connectWS() {
  ws = new WebSocket(WS_URL);
  ws.onopen = () => setConnectedState(true);
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "config") renderDeck(msg.pages);
    if (msg.type === "telemetry") updateTelemetry(msg.data);
  };
  ws.onclose = () => {
    setConnectedState(false);
    setTimeout(connectWS, 4000);
  };
  ws.onerror = () => ws.close();
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (!btn.disabled) switchView(btn.dataset.view);
  });
});

document.getElementById("btn-google-home").addEventListener("click", () => {
  if (window.AndroidBridge && window.AndroidBridge.openGoogleHome) {
    window.AndroidBridge.openGoogleHome();
  } else {
    alert("En el Echo Show, esto abrirá la app de Google Home vía Intent.");
  }
});

updateClock();
updateWeather();
setInterval(updateClock, 1000);
setInterval(updateWeather, 15 * 60 * 1000);
connectWS();
