const STORAGE_KEY = "echodeck_settings_v1";

function getDefaultWsUrl() {
  if (
    (window.location.protocol === "http:" || window.location.protocol === "https:") &&
    window.location.hostname
  ) {
    const port = window.location.port || "8765";
    return `ws://${window.location.hostname}:${port}/ws`;
  }
  return "ws://192.168.1.153:8765/ws";
}

function getDefaultSettings() {
  return {
    wsUrl: getDefaultWsUrl(),
    deviceProfile: "default",
    weatherLat: 40.07,
    weatherLon: -3.85,
    icsUrls: [],
    nightStart: "23:00",
    nightEnd: "07:00",
    autoNight: false,
  };
}

function normalizeIcsUrls(rawList, legacyUrl) {
  if (Array.isArray(rawList)) {
    return rawList.map((s) => (typeof s === "string" ? s.trim() : "")).filter(Boolean);
  }
  if (typeof rawList === "string" && rawList.trim()) {
    return rawList.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  }
  if (typeof legacyUrl === "string" && legacyUrl.trim()) {
    return [legacyUrl.trim()];
  }
  return [];
}

function normalizeProfile(raw) {
  const cleaned = typeof raw === "string" ? raw.trim() : "";
  return /^[a-zA-Z0-9_-]{1,32}$/.test(cleaned) ? cleaned : "default";
}

function loadSettings() {
  const defaults = getDefaultSettings();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults;
    const parsed = JSON.parse(raw);
    return {
      wsUrl: typeof parsed.wsUrl === "string" && parsed.wsUrl.trim() ? parsed.wsUrl.trim() : defaults.wsUrl,
      deviceProfile: normalizeProfile(parsed.deviceProfile),
      weatherLat: Number.isFinite(Number(parsed.weatherLat)) ? Number(parsed.weatherLat) : defaults.weatherLat,
      weatherLon: Number.isFinite(Number(parsed.weatherLon)) ? Number(parsed.weatherLon) : defaults.weatherLon,
      icsUrls: normalizeIcsUrls(parsed.icsUrls, parsed.icsUrl),
      nightStart: typeof parsed.nightStart === "string" && parsed.nightStart ? parsed.nightStart : defaults.nightStart,
      nightEnd: typeof parsed.nightEnd === "string" && parsed.nightEnd ? parsed.nightEnd : defaults.nightEnd,
      autoNight: typeof parsed.autoNight === "boolean" ? parsed.autoNight : defaults.autoNight,
    };
  } catch {
    return defaults;
  }
}

function saveSettings(next) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
}

let settings = loadSettings();
let ws = null;
let isWsConnected = false;
let reconnectTimer = null;
let manualClose = false;
let toastTimer = null;
let deckPages = [];
let activeDeckPageId = null;
let manualNight = false;
let wakeUntilMs = 0;
let lastActivityMs = Date.now();
const IDLE_TIMEOUT_MS = 5 * 60 * 1000;
const WAKE_COOLDOWN_MS = 60 * 1000;

const ICON_PATHS = {
  video: [
    "M23 7l-7 5 7 5V7z",
    "M14 5H3a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2z",
  ],
  "volume-x": [
    "M11 5L6 9H2v6h4l5 4V5z",
    "M23 9l-6 6",
    "M17 9l6 6",
  ],
  "volume-1": [
    "M11 5L6 9H2v6h4l5 4V5z",
    "M15.54 8.46a5 5 0 0 1 0 7.07",
  ],
  "volume-2": [
    "M11 5L6 9H2v6h4l5 4V5z",
    "M15.54 8.46a5 5 0 0 1 0 7.07",
    "M19.07 4.93a10 10 0 0 1 0 14.14",
  ],
  folder: [
    "M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z",
  ],
  lock: [
    "M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2z",
    "M7 11V7a5 5 0 0 1 10 0v4",
  ],
  play: [
    "M5 3l14 9-14 9V3z",
  ],
  "skip-back": [
    "M19 20L9 12l10-8v16z",
    "M5 19V5",
  ],
  "skip-forward": [
    "M5 4l10 8-10 8V4z",
    "M19 5v14",
  ],
  terminal: [
    "M4 17l6-6-6-6",
    "M12 19h8",
  ],
  file: [
    "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z",
    "M14 2v6h6",
    "M16 13H8",
    "M16 17H8",
  ],
  mic: [
    "M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z",
    "M19 10v2a7 7 0 0 1-14 0v-2",
    "M12 19v4",
    "M8 23h8",
  ],
  music: [
    "M9 18V5l12-2v13",
    "M6 18a3 3 0 1 0 0 .01",
    "M18 16a3 3 0 1 0 0 .01",
  ],
  power: [
    "M18.36 6.64a9 9 0 1 1-12.73 0",
    "M12 2v10",
  ],
  default: [
    "M4 4h6v6H4z",
    "M14 4h6v6h-6z",
    "M4 14h6v6H4z",
    "M14 14h6v6h-6z",
  ],
};

function createIconNode(iconName) {
  const wrap = document.createElement("span");
  wrap.className = "deck-icon";
  wrap.setAttribute("aria-hidden", "true");

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  const paths = ICON_PATHS[iconName] || ICON_PATHS.default;
  paths.forEach((d) => {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", d);
    svg.appendChild(path);
  });

  wrap.appendChild(svg);
  return wrap;
}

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
    const url = `https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(settings.weatherLat)}&longitude=${encodeURIComponent(settings.weatherLon)}&current_weather=true`;
    const res = await fetch(url);
    const data = await res.json();
    const temp = data.current_weather?.temperature;
    document.getElementById("weather").textContent =
      temp !== undefined ? `${temp}°C en exterior` : "Tiempo no disponible";
  } catch {
    document.getElementById("weather").textContent = "Sin conexión al tiempo";
  }
}

function unescapeIcsText(text) {
  return text
    .replace(/\\n/gi, " ")
    .replace(/\\,/g, ",")
    .replace(/\\;/g, ";")
    .replace(/\\\\/g, "\\")
    .trim();
}

function parseIcsDate(rawValue, isAllDayHint) {
  if (!rawValue) return null;
  const val = rawValue.trim();

  const dateOnly = /^(\d{4})(\d{2})(\d{2})$/.exec(val);
  if (dateOnly) {
    const [, y, m, d] = dateOnly;
    return {
      date: new Date(Number(y), Number(m) - 1, Number(d), 0, 0, 0, 0),
      allDay: true,
    };
  }

  const dateTime = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})(Z)?$/.exec(val);
  if (!dateTime) return null;
  const [, y, m, d, hh, mm, ss, z] = dateTime;
  const date = z
    ? new Date(Date.UTC(Number(y), Number(m) - 1, Number(d), Number(hh), Number(mm), Number(ss)))
    : new Date(Number(y), Number(m) - 1, Number(d), Number(hh), Number(mm), Number(ss));

  return { date, allDay: Boolean(isAllDayHint) };
}

const ICS_DAY_INDEX = { SU: 0, MO: 1, TU: 2, WE: 3, TH: 4, FR: 5, SA: 6 };

function parseRRule(rawRule) {
  const rule = {};
  (rawRule || "").split(";").forEach((part) => {
    const [k, v] = part.split("=");
    if (k && v) rule[k.trim().toUpperCase()] = v.trim();
  });
  return rule;
}

function expandRecurringEvent(ev, now, horizonEnd) {
  const durationMs = ev.end
    ? Math.max(0, ev.end.getTime() - ev.start.getTime())
    : ev.allDay
      ? 24 * 60 * 60 * 1000
      : 60 * 60 * 1000;

  if (!ev.rrule) {
    const end = new Date(ev.start.getTime() + durationMs);
    return end >= now ? [{ summary: ev.summary, start: ev.start, allDay: ev.allDay }] : [];
  }

  const rule = parseRRule(ev.rrule);
  const freq = (rule.FREQ || "").toUpperCase();
  if (!["DAILY", "WEEKLY", "MONTHLY", "YEARLY"].includes(freq)) {
    const end = new Date(ev.start.getTime() + durationMs);
    return end >= now ? [{ summary: ev.summary, start: ev.start, allDay: ev.allDay }] : [];
  }

  const interval = Math.max(1, parseInt(rule.INTERVAL || "1", 10) || 1);
  const maxCount = rule.COUNT ? parseInt(rule.COUNT, 10) : Infinity;
  const untilParsed = rule.UNTIL ? parseIcsDate(rule.UNTIL, ev.allDay) : null;
  const untilDate = untilParsed ? untilParsed.date : horizonEnd;
  const limitDate = untilDate < horizonEnd ? untilDate : horizonEnd;
  const exSet = new Set((ev.exdates || []).map((d) => d.getTime()));

  const out = [];
  let produced = 0;
  let steps = 0;

  if (freq === "WEEKLY" && rule.BYDAY) {
    const byDays = rule.BYDAY.split(",")
      .map((token) => ICS_DAY_INDEX[token.slice(-2).toUpperCase()])
      .filter((d) => d !== undefined);
    const startSunday = new Date(ev.start);
    startSunday.setDate(startSunday.getDate() - startSunday.getDay());
    let weekStart = new Date(startSunday);

    while (weekStart <= limitDate && produced < maxCount && steps < 500) {
      steps += 1;
      for (const dayIdx of byDays) {
        const occ = new Date(weekStart);
        occ.setDate(weekStart.getDate() + dayIdx);
        occ.setHours(ev.start.getHours(), ev.start.getMinutes(), ev.start.getSeconds(), 0);
        if (occ < ev.start || occ > limitDate || produced >= maxCount) continue;
        produced += 1;
        if (!exSet.has(occ.getTime())) {
          const occEnd = new Date(occ.getTime() + durationMs);
          if (occEnd >= now) {
            out.push({ summary: ev.summary, start: occ, allDay: ev.allDay });
          }
        }
      }
      weekStart.setDate(weekStart.getDate() + 7 * interval);
    }
    return out;
  }

  let cursor = new Date(ev.start);
  while (cursor <= limitDate && produced < maxCount && steps < 500) {
    steps += 1;
    produced += 1;
    if (!exSet.has(cursor.getTime())) {
      const occEnd = new Date(cursor.getTime() + durationMs);
      if (occEnd >= now) {
        out.push({ summary: ev.summary, start: new Date(cursor), allDay: ev.allDay });
      }
    }
    const next = new Date(cursor);
    if (freq === "DAILY") next.setDate(next.getDate() + interval);
    else if (freq === "WEEKLY") next.setDate(next.getDate() + 7 * interval);
    else if (freq === "MONTHLY") next.setMonth(next.getMonth() + interval);
    else if (freq === "YEARLY") next.setFullYear(next.getFullYear() + interval);
    cursor = next;
  }
  return out;
}

function parseIcsEvents(icsText, now = new Date()) {
  if (typeof icsText !== "string" || !icsText.trim()) return [];
  const unfolded = icsText.replace(/\r\n/g, "\n").replace(/\n[ \t]/g, "");
  const lines = unfolded.split("\n");
  const horizonEnd = new Date(now.getTime() + 14 * 24 * 60 * 60 * 1000);

  const events = [];
  let current = null;

  for (const line of lines) {
    if (line === "BEGIN:VEVENT") {
      current = { exdates: [] };
      continue;
    }
    if (line === "END:VEVENT") {
      if (current && current.start) {
        events.push(...expandRecurringEvent(current, now, horizonEnd));
      }
      current = null;
      continue;
    }
    if (!current) continue;

    const colonIdx = line.indexOf(":");
    if (colonIdx === -1) continue;
    const rawKey = line.slice(0, colonIdx);
    const val = line.slice(colonIdx + 1);
    const [propName, ...params] = rawKey.split(";");
    const isDateParam = params.some((p) => p.toUpperCase() === "VALUE=DATE");

    if (propName === "SUMMARY") {
      current.summary = unescapeIcsText(val);
    } else if (propName === "DTSTART") {
      const parsed = parseIcsDate(val, isDateParam);
      if (parsed) {
        current.start = parsed.date;
        current.allDay = parsed.allDay;
      }
    } else if (propName === "DTEND") {
      const parsed = parseIcsDate(val, isDateParam);
      if (parsed) {
        current.end = parsed.date;
      }
    } else if (propName === "RRULE") {
      current.rrule = val.trim();
    } else if (propName === "EXDATE") {
      val.split(",").forEach((item) => {
        const parsed = parseIcsDate(item, isDateParam);
        if (parsed) current.exdates.push(parsed.date);
      });
    }
  }

  events.sort((a, b) => a.start.getTime() - b.start.getTime());
  return events.slice(0, 5);
}

function formatEventWhen(ev, now = new Date()) {
  const sameDay =
    ev.start.getFullYear() === now.getFullYear() &&
    ev.start.getMonth() === now.getMonth() &&
    ev.start.getDate() === now.getDate();

  if (ev.allDay) {
    return sameDay
      ? "Hoy"
      : ev.start.toLocaleDateString("es-ES", { day: "numeric", month: "short" });
  }

  const timeStr = ev.start.toLocaleTimeString("es-ES", {
    hour: "2-digit",
    minute: "2-digit",
  });
  if (sameDay) return timeStr;

  const dayStr = ev.start.toLocaleDateString("es-ES", {
    day: "numeric",
    month: "short",
  });
  return `${dayStr} ${timeStr}`;
}

function renderCalendarMessage(message) {
  const list = document.getElementById("calendar-list");
  list.innerHTML = "";
  const item = document.createElement("li");
  item.className = "cal-empty";
  item.textContent = message;
  list.appendChild(item);
}

function renderCalendarEvents(events) {
  if (!events.length) {
    renderCalendarMessage("Sin próximos eventos");
    return;
  }
  const list = document.getElementById("calendar-list");
  list.innerHTML = "";
  const now = new Date();
  events.forEach((ev) => {
    const item = document.createElement("li");
    item.className = "cal-item";

    const time = document.createElement("span");
    time.className = "cal-time";
    time.textContent = formatEventWhen(ev, now);
    item.appendChild(time);

    if (ev.calendarLabel) {
      const tag = document.createElement("span");
      tag.className = "cal-tag";
      tag.textContent = ev.calendarLabel;
      item.appendChild(tag);
    }

    const title = document.createElement("span");
    title.className = "cal-title";
    title.textContent = ev.summary;

    item.appendChild(title);
    list.appendChild(item);
  });
}

function parseCalendarEntries(rawList) {
  return (rawList || [])
    .map((entry) => {
      const trimmed = typeof entry === "string" ? entry.trim() : "";
      if (!trimmed) return null;
      const pipeIdx = trimmed.indexOf("|");
      if (pipeIdx !== -1) {
        return {
          label: trimmed.slice(0, pipeIdx).trim(),
          url: trimmed.slice(pipeIdx + 1).trim(),
        };
      }
      return { label: "", url: trimmed };
    })
    .filter((item) => item && item.url);
}

let bridgeSeq = 0;
const pendingBridgeFetches = new Map();

window.__onAndroidFetchResult = function (callbackId, ok, payload) {
  const pending = pendingBridgeFetches.get(callbackId);
  if (!pending) return;
  pendingBridgeFetches.delete(callbackId);
  clearTimeout(pending.timer);
  if (ok) {
    pending.resolve(payload);
  } else {
    pending.reject(new Error(payload || "Android fetch error"));
  }
};

function fetchTextViaBridge(url) {
  return new Promise((resolve, reject) => {
    const callbackId = `cb_${++bridgeSeq}`;
    const timer = setTimeout(() => {
      pendingBridgeFetches.delete(callbackId);
      reject(new Error("Timeout al descargar calendario"));
    }, 10000);
    pendingBridgeFetches.set(callbackId, { resolve, reject, timer });
    window.AndroidBridge.fetchTextAsync(url, callbackId);
  });
}

async function fetchCalendarText(url) {
  if (window.AndroidBridge && typeof window.AndroidBridge.fetchTextAsync === "function") {
    return fetchTextViaBridge(url);
  }
  if (window.AndroidBridge && typeof window.AndroidBridge.fetchText === "function") {
    return Promise.resolve(window.AndroidBridge.fetchText(url));
  }
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.text();
}

async function updateCalendar() {
  const entries = parseCalendarEntries(settings.icsUrls);
  if (!entries.length) {
    renderCalendarMessage("Configura tu URL .ics en Ajustes");
    return;
  }
  const validEntries = entries.filter((e) => /^https?:\/\/.+/.test(e.url));
  if (!validEntries.length) {
    renderCalendarMessage("URL .ics inválida en Ajustes");
    return;
  }

  const now = new Date();
  const settled = await Promise.allSettled(
    validEntries.map(async (entry) => {
      const text = await fetchCalendarText(entry.url);
      return parseIcsEvents(text, now).map((ev) => ({
        ...ev,
        calendarLabel: entry.label,
      }));
    })
  );

  const merged = [];
  let anySuccess = false;
  settled.forEach((res) => {
    if (res.status === "fulfilled") {
      anySuccess = true;
      merged.push(...res.value);
    }
  });

  if (!anySuccess) {
    renderCalendarMessage("No se pudo cargar el calendario (red o CORS)");
    return;
  }

  merged.sort((a, b) => a.start.getTime() - b.start.getTime());
  renderCalendarEvents(merged.slice(0, 5));
}

function showAckToast(ok, detail) {
  const toast = document.getElementById("ack-toast");
  toast.textContent = detail || (ok ? "Acción ejecutada" : "Error en acción");
  toast.className = `ack-toast ${ok ? "ok" : "err"}`;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.hidden = true;
  }, 2000);
}

function handleAck(msg) {
  const buttons = document.querySelectorAll(".deck-btn");
  buttons.forEach((btn) => {
    if (btn.dataset.actionId === msg.action_id) {
      btn.classList.remove("is-pending", "ack-ok", "ack-err");
      btn.classList.add(msg.ok ? "ack-ok" : "ack-err");
      setTimeout(() => btn.classList.remove("ack-ok", "ack-err"), 700);
    }
  });
  showAckToast(Boolean(msg.ok), msg.detail);
}

function setConnectedState(connected) {
  isWsConnected = connected;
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
  evaluateNightMode();
}

function switchView(viewId) {
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.querySelectorAll(".tab[data-view]").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewId}`)?.classList.add("active");
  document.querySelector(`.tab[data-view="${viewId}"]`)?.classList.add("active");
}

function renderDeckButtons(page) {
  const grid = document.getElementById("deck-grid");
  grid.innerHTML = "";
  const buttons = page?.buttons || [];
  buttons.forEach((b) => {
    const validSizes = new Set(["1x1", "2x1", "1x2", "2x2"]);
    const size = validSizes.has(b.size) ? b.size : "1x1";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `deck-btn size-${size}`;
    btn.dataset.actionId = b.id;
    btn.style.background = b.color || "#2563eb";
    btn.appendChild(createIconNode(b.icon));

    const label = document.createElement("span");
    label.textContent = b.label;
    btn.appendChild(label);

    btn.onclick = () => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        btn.classList.remove("ack-ok", "ack-err");
        btn.classList.add("is-pending");
        ws.send(JSON.stringify({ type: "action", action_id: b.id }));
      }
    };
    grid.appendChild(btn);
  });
}

function renderDeck(pages) {
  deckPages = Array.isArray(pages) ? pages : [];
  const pagesBar = document.getElementById("deck-pages");
  pagesBar.innerHTML = "";

  if (!deckPages.length) {
    activeDeckPageId = null;
    renderDeckButtons(null);
    return;
  }

  const found = deckPages.find((p) => p.id === activeDeckPageId);
  const current = found || deckPages[0];
  activeDeckPageId = current.id;

  deckPages.forEach((p) => {
    const pill = document.createElement("button");
    pill.type = "button";
    pill.role = "tab";
    pill.className = `deck-page-btn${p.id === activeDeckPageId ? " active" : ""}`;
    pill.setAttribute("aria-selected", String(p.id === activeDeckPageId));
    pill.textContent = p.title || p.id;
    pill.onclick = () => {
      activeDeckPageId = p.id;
      renderDeck(deckPages);
    };
    pagesBar.appendChild(pill);
  });

  renderDeckButtons(current);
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

function buildWsUrlWithProfile(baseUrl, profile) {
  if (!profile || profile === "default") return baseUrl;
  const sep = baseUrl.includes("?") ? "&" : "?";
  return `${baseUrl}${sep}profile=${encodeURIComponent(profile)}`;
}

function applyRemoteClientSettings(data) {
  if (!data || typeof data !== "object") return;
  let icsChanged = false;
  let weatherChanged = false;
  const next = { ...settings };

  if (Array.isArray(data.ics_urls) || typeof data.ics_url === "string") {
    const incoming = normalizeIcsUrls(
      Array.isArray(data.ics_urls) && data.ics_urls.length ? data.ics_urls : undefined,
      data.ics_url
    );
    if (JSON.stringify(incoming) !== JSON.stringify(next.icsUrls)) {
      next.icsUrls = incoming;
      icsChanged = true;
    }
  }
  if (data.weather_lat !== undefined && data.weather_lat !== null && Number.isFinite(Number(data.weather_lat))) {
    const lat = Number(data.weather_lat);
    if (lat !== next.weatherLat) {
      next.weatherLat = lat;
      weatherChanged = true;
    }
  }
  if (data.weather_lon !== undefined && data.weather_lon !== null && Number.isFinite(Number(data.weather_lon))) {
    const lon = Number(data.weather_lon);
    if (lon !== next.weatherLon) {
      next.weatherLon = lon;
      weatherChanged = true;
    }
  }

  if (icsChanged || weatherChanged) {
    settings = next;
    saveSettings(settings);
    if (icsChanged) updateCalendar();
    if (weatherChanged) updateWeather();
  }
}

function connectWS() {
  clearTimeout(reconnectTimer);
  if (!/^wss?:\/\/.+/.test(settings.wsUrl)) {
    setConnectedState(false);
    return;
  }

  if (ws) {
    manualClose = true;
    ws.close();
  }

  manualClose = false;
  const socket = new WebSocket(buildWsUrlWithProfile(settings.wsUrl, settings.deviceProfile));
  ws = socket;

  socket.onopen = () => {
    if (ws !== socket) return;
    setConnectedState(true);
  };
  socket.onmessage = (ev) => {
    if (ws !== socket) return;
    const msg = JSON.parse(ev.data);
    if (msg.type === "config") renderDeck(msg.pages);
    if (msg.type === "client_settings") applyRemoteClientSettings(msg.data);
    if (msg.type === "telemetry") updateTelemetry(msg.data);
    if (msg.type === "ack") handleAck(msg);
  };
  socket.onclose = () => {
    if (ws !== socket) return;
    setConnectedState(false);
    if (!manualClose) {
      reconnectTimer = setTimeout(connectWS, 4000);
    }
  };
  socket.onerror = () => socket.close();
}

function openSettingsModal() {
  document.getElementById("cfg-ws-url").value = settings.wsUrl;
  document.getElementById("cfg-profile").value = settings.deviceProfile || "default";
  document.getElementById("cfg-lat").value = String(settings.weatherLat);
  document.getElementById("cfg-lon").value = String(settings.weatherLon);
  document.getElementById("cfg-ics-urls").value = (settings.icsUrls || []).join("\n");
  document.getElementById("cfg-night-start").value = settings.nightStart;
  document.getElementById("cfg-night-end").value = settings.nightEnd;
  document.getElementById("cfg-auto-night").checked = Boolean(settings.autoNight);
  const errEl = document.getElementById("settings-error");
  errEl.hidden = true;
  errEl.textContent = "";
  document.getElementById("settings-modal").hidden = false;
  document.getElementById("cfg-ws-url").focus();
}

function closeSettingsModal() {
  document.getElementById("settings-modal").hidden = true;
  document.getElementById("btn-settings").focus();
}

document.querySelectorAll(".tab[data-view]").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (!btn.disabled) switchView(btn.dataset.view);
  });
});

document.getElementById("btn-settings").addEventListener("click", openSettingsModal);
document.getElementById("btn-settings-close").addEventListener("click", closeSettingsModal);
document.getElementById("btn-settings-cancel").addEventListener("click", closeSettingsModal);

document.getElementById("settings-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const wsUrl = document.getElementById("cfg-ws-url").value.trim();
  const rawProfile = document.getElementById("cfg-profile").value.trim() || "default";
  const weatherLat = Number(document.getElementById("cfg-lat").value);
  const weatherLon = Number(document.getElementById("cfg-lon").value);
  const icsUrls = normalizeIcsUrls(document.getElementById("cfg-ics-urls").value);
  const nightStart = document.getElementById("cfg-night-start").value || "23:00";
  const nightEnd = document.getElementById("cfg-night-end").value || "07:00";
  const autoNight = document.getElementById("cfg-auto-night").checked;

  const errEl = document.getElementById("settings-error");
  if (!/^wss?:\/\/.+/.test(wsUrl)) {
    errEl.textContent = "La URL WebSocket debe empezar por ws:// o wss://";
    errEl.hidden = false;
    return;
  }
  if (!/^[a-zA-Z0-9_-]{1,32}$/.test(rawProfile)) {
    errEl.textContent = "El perfil solo puede usar letras, números, '-' o '_'";
    errEl.hidden = false;
    return;
  }
  if (!Number.isFinite(weatherLat) || !Number.isFinite(weatherLon)) {
    errEl.textContent = "Latitud y longitud deben ser números válidos";
    errEl.hidden = false;
    return;
  }

  const invalidIcs = parseCalendarEntries(icsUrls).find((e) => !/^https?:\/\/.+/.test(e.url));
  if (invalidIcs) {
    errEl.textContent = "Cada URL .ics debe empezar por http:// o https://";
    errEl.hidden = false;
    return;
  }

  const wsChanged = wsUrl !== settings.wsUrl || rawProfile !== settings.deviceProfile;
  const weatherChanged = weatherLat !== settings.weatherLat || weatherLon !== settings.weatherLon;
  const icsChanged = JSON.stringify(icsUrls) !== JSON.stringify(settings.icsUrls);

  settings = { wsUrl, deviceProfile: rawProfile, weatherLat, weatherLon, icsUrls, nightStart, nightEnd, autoNight };
  saveSettings(settings);
  closeSettingsModal();

  if (icsChanged) updateCalendar();
  if (weatherChanged) updateWeather();
  if (wsChanged) connectWS();
  evaluateNightMode();
  showAckToast(true, "Ajustes guardados");
});

function parseTimeMinutes(hhmm) {
  const m = /^(\d{2}):(\d{2})$/.exec(hhmm || "");
  if (!m) return null;
  return Number(m[1]) * 60 + Number(m[2]);
}

function isWithinNightSchedule(now, startStr, endStr) {
  const start = parseTimeMinutes(startStr);
  const end = parseTimeMinutes(endStr);
  if (start === null || end === null || start === end) return false;
  const current = now.getHours() * 60 + now.getMinutes();
  if (start < end) {
    return current >= start && current < end;
  }
  return current >= start || current < end;
}

function evaluateNightMode(now = new Date()) {
  const nowMs = now.getTime();
  const scheduled = settings.autoNight && isWithinNightSchedule(now, settings.nightStart, settings.nightEnd);
  const idle = settings.autoNight && !isWsConnected && nowMs - lastActivityMs >= IDLE_TIMEOUT_MS;
  const shouldDim = manualNight || (nowMs >= wakeUntilMs && (scheduled || idle));

  document.body.classList.toggle("night-mode", shouldDim);
  document.getElementById("night-wake-layer").hidden = !shouldDim;
  const btn = document.getElementById("btn-night");
  if (btn) btn.setAttribute("aria-pressed", String(shouldDim));
}

function wakeFromNightMode() {
  manualNight = false;
  lastActivityMs = Date.now();
  wakeUntilMs = lastActivityMs + WAKE_COOLDOWN_MS;
  evaluateNightMode();
}

document.getElementById("btn-night").addEventListener("click", () => {
  const isDimmed = document.body.classList.contains("night-mode");
  if (isDimmed) {
    wakeFromNightMode();
  } else {
    manualNight = true;
    evaluateNightMode();
  }
});

const wakeLayer = document.getElementById("night-wake-layer");
wakeLayer.addEventListener("click", (ev) => {
  ev.preventDefault();
  ev.stopPropagation();
  wakeFromNightMode();
});
wakeLayer.addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" || ev.key === " ") {
    ev.preventDefault();
    wakeFromNightMode();
  }
});

["pointerdown", "keydown"].forEach((evtName) => {
  document.addEventListener(evtName, () => {
    lastActivityMs = Date.now();
  });
});

document.getElementById("btn-google-home").addEventListener("click", () => {
  if (window.AndroidBridge && window.AndroidBridge.openGoogleHome) {
    window.AndroidBridge.openGoogleHome();
  } else {
    showAckToast(true, "En Echo Show abrirá Google Home vía Intent");
  }
});

updateClock();
updateWeather();
updateCalendar();
evaluateNightMode();
setInterval(updateClock, 1000);
setInterval(updateWeather, 15 * 60 * 1000);
setInterval(updateCalendar, 15 * 60 * 1000);
setInterval(evaluateNightMode, 15 * 1000);
connectWS();
