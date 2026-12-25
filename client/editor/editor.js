const ICON_PATHS = {
  video: [
    "M23 7l-7 5 7 5V7z",
    "M14 5H3a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2z",
  ],
  "volume-x": ["M11 5L6 9H2v6h4l5 4V5z", "M23 9l-6 6", "M17 9l6 6"],
  "volume-1": ["M11 5L6 9H2v6h4l5 4V5z", "M15.54 8.46a5 5 0 0 1 0 7.07"],
  "volume-2": [
    "M11 5L6 9H2v6h4l5 4V5z",
    "M15.54 8.46a5 5 0 0 1 0 7.07",
    "M19.07 4.93a10 10 0 0 1 0 14.14",
  ],
  folder: ["M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"],
  file: [
    "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z",
    "M14 2v6h6",
    "M16 13H8",
    "M16 17H8",
  ],
  lock: [
    "M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2z",
    "M7 11V7a5 5 0 0 1 10 0v4",
  ],
  play: ["M5 3l14 9-14 9V3z"],
  "skip-back": ["M19 20L9 12l10-8v16z", "M5 19V5"],
  "skip-forward": ["M5 4l10 8-10 8V4z", "M19 5v14"],
  terminal: ["M4 17l6-6-6-6", "M12 19h8"],
  mic: [
    "M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z",
    "M19 10v2a7 7 0 0 1-14 0v-2",
    "M12 19v4",
    "M8 23h8",
  ],
  music: ["M9 18V5l12-2v13", "M6 18a3 3 0 1 0 0 .01", "M18 16a3 3 0 1 0 0 .01"],
  power: ["M18.36 6.64a9 9 0 1 1-12.73 0", "M12 2v10"],
  default: ["M4 4h6v6H4z", "M14 4h6v6h-6z", "M4 14h6v6H4z", "M14 14h6v6h-6z"],
};

const SWATCH_COLORS = [
  "#2563eb",
  "#1d4ed8",
  "#0369a1",
  "#0f766e",
  "#15803d",
  "#d97706",
  "#dc2626",
  "#7c3aed",
  "#475569",
  "#1e293b",
];

let pages = [];
let clientSettings = { ics_urls: [], weather_lat: "", weather_lon: "" };
let profileNames = ["default"];
let currentProfile = "default";
let activePageIdx = 0;
let selectedBtnIdx = -1;
let isDirty = false;

function setStatus(text, kind = "") {
  const el = document.getElementById("save-status");
  el.textContent = text;
  el.className = `badge${kind ? " " + kind : ""}`;
}

function markDirty() {
  isDirty = true;
  setStatus("Cambios sin guardar", "dirty");
}

function createSvg(iconName) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  const paths = ICON_PATHS[iconName] || ICON_PATHS.default;
  paths.forEach((d) => {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", d);
    svg.appendChild(path);
  });
  return svg;
}

function slugify(text) {
  return (
    text
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "") || "item"
  );
}

function uniqueButtonId(base) {
  const used = new Set(pages.flatMap((p) => p.buttons.map((b) => b.id)));
  if (!used.has(base)) return base;
  let n = 2;
  while (used.has(`${base}_${n}`)) n += 1;
  return `${base}_${n}`;
}

function uniquePageId(base) {
  const used = new Set(pages.map((p) => p.id));
  if (!used.has(base)) return base;
  let n = 2;
  while (used.has(`${base}_${n}`)) n += 1;
  return `${base}_${n}`;
}

function getCurrentPage() {
  return pages[activePageIdx] || null;
}

function getCurrentButton() {
  const page = getCurrentPage();
  if (!page || selectedBtnIdx < 0 || selectedBtnIdx >= page.buttons.length) return null;
  return page.buttons[selectedBtnIdx];
}

function renderPagesBar() {
  const bar = document.getElementById("page-tabs");
  bar.innerHTML = "";
  pages.forEach((p, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `page-tab${idx === activePageIdx ? " active" : ""}`;
    btn.textContent = p.title;
    btn.onclick = () => {
      activePageIdx = idx;
      selectedBtnIdx = p.buttons.length ? 0 : -1;
      renderAll();
    };
    bar.appendChild(btn);
  });
}

function renderGridPreview() {
  const grid = document.getElementById("grid-preview");
  grid.innerHTML = "";
  const page = getCurrentPage();
  if (!page) return;

  page.buttons.forEach((b, idx) => {
    const size = b.size || "1x1";
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = `tile size-${size}${idx === selectedBtnIdx ? " selected" : ""}`;
    tile.style.background = b.color || "#2563eb";
    tile.appendChild(createSvg(b.icon));

    const label = document.createElement("span");
    label.textContent = b.label;
    tile.appendChild(label);

    if (size !== "1x1") {
      const tag = document.createElement("span");
      tag.className = "tile-size-tag";
      tag.textContent = size.replace("x", "×");
      tile.appendChild(tag);
    }

    tile.onclick = () => {
      selectedBtnIdx = idx;
      renderGridPreview();
      renderInspector();
    };
    grid.appendChild(tile);
  });
}

function updateActionInputsUI(actionType) {
  const label = document.getElementById("f-action-label");
  const fileTools = document.getElementById("file-picker-tools");
  const hotkeyTools = document.getElementById("hotkey-presets");
  const input = document.getElementById("f-action-value");

  if (actionType === "open_file") {
    label.textContent = "Ruta del archivo o carpeta en el PC";
    input.placeholder = "C:\\Users\\Daniel\\Documents\\archivo.pdf";
    fileTools.hidden = false;
    hotkeyTools.hidden = true;
  } else if (actionType === "hotkey") {
    label.textContent = "Teclas separadas por comas (ej. ctrl, shift, m)";
    input.placeholder = "playpause";
    fileTools.hidden = true;
    hotkeyTools.hidden = false;
  } else {
    label.textContent = "Comando o ejecutable de Windows";
    input.placeholder = "start obs64";
    fileTools.hidden = true;
    hotkeyTools.hidden = true;
  }
}

function renderInspector() {
  const empty = document.getElementById("inspector-empty");
  const form = document.getElementById("inspector-form");
  const btn = getCurrentButton();

  if (!btn) {
    empty.hidden = false;
    form.hidden = true;
    return;
  }

  empty.hidden = true;
  form.hidden = false;

  document.getElementById("f-label").value = btn.label;
  document.getElementById("f-id").value = btn.id;
  document.getElementById("f-color").value = btn.color || "#2563eb";

  const activeSize = btn.size || "1x1";
  document.querySelectorAll("#size-group .pill").forEach((pill) => {
    pill.classList.toggle("active", pill.dataset.size === activeSize);
  });

  document.querySelectorAll("#icon-picker .icon-opt").forEach((opt) => {
    opt.classList.toggle("active", opt.dataset.icon === (btn.icon || "default"));
  });

  const actionType = btn.action?.type || "command";
  document.getElementById("f-action-type").value = actionType;
  updateActionInputsUI(actionType);

  const rawVal = btn.action?.value;
  document.getElementById("f-action-value").value = Array.isArray(rawVal)
    ? rawVal.join(", ")
    : rawVal || "";
}

function renderProfileSelect() {
  const select = document.getElementById("profile-select");
  select.innerHTML = "";
  profileNames.forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name === "default" ? "default (Echo Show)" : name;
    select.appendChild(opt);
  });
  select.value = currentProfile;
  document.getElementById("btn-del-profile").disabled = currentProfile === "default";
}

function renderDeviceSettings() {
  document.getElementById("c-ics-urls").value = (clientSettings.ics_urls || []).join("\n");
  document.getElementById("c-lat").value =
    clientSettings.weather_lat !== undefined && clientSettings.weather_lat !== null
      ? String(clientSettings.weather_lat)
      : "";
  document.getElementById("c-lon").value =
    clientSettings.weather_lon !== undefined && clientSettings.weather_lon !== null
      ? String(clientSettings.weather_lon)
      : "";
}

function renderAll() {
  renderProfileSelect();
  renderPagesBar();
  renderGridPreview();
  renderInspector();
  renderDeviceSettings();
}

function initStaticPickers() {
  const swatches = document.getElementById("color-swatches");
  SWATCH_COLORS.forEach((hex) => {
    const sw = document.createElement("button");
    sw.type = "button";
    sw.className = "swatch";
    sw.style.background = hex;
    sw.title = hex;
    sw.onclick = () => {
      const btn = getCurrentButton();
      if (!btn) return;
      btn.color = hex;
      document.getElementById("f-color").value = hex;
      markDirty();
      renderGridPreview();
    };
    swatches.appendChild(sw);
  });

  const iconPicker = document.getElementById("icon-picker");
  Object.keys(ICON_PATHS).forEach((name) => {
    const opt = document.createElement("button");
    opt.type = "button";
    opt.className = "icon-opt";
    opt.dataset.icon = name;
    opt.title = name;
    opt.appendChild(createSvg(name));
    opt.onclick = () => {
      const btn = getCurrentButton();
      if (!btn) return;
      btn.icon = name;
      markDirty();
      renderGridPreview();
      renderInspector();
    };
    iconPicker.appendChild(opt);
  });
}

async function loadFromServer(targetProfile = currentProfile) {
  setStatus("Cargando...");
  const res = await fetch(`/api/config?profile=${encodeURIComponent(targetProfile)}`);
  if (!res.ok) {
    setStatus("Error al cargar", "err");
    return;
  }
  const data = await res.json();
  currentProfile = data.profile || targetProfile || "default";
  profileNames = Array.isArray(data.profiles) && data.profiles.length ? data.profiles : ["default"];
  const rawClient = data.client || {};
  const loadedUrls = Array.isArray(rawClient.ics_urls) && rawClient.ics_urls.length
    ? rawClient.ics_urls
    : rawClient.ics_url
      ? [rawClient.ics_url]
      : [];
  clientSettings = {
    ics_urls: loadedUrls,
    weather_lat: rawClient.weather_lat ?? "",
    weather_lon: rawClient.weather_lon ?? "",
  };
  pages = (data.pages || []).map((p) => ({
    id: p.id,
    title: p.title,
    buttons: (p.buttons || []).map((b) => ({
      ...b,
      size: b.size || "1x1",
      icon: b.icon || "default",
      color: b.color || "#2563eb",
    })),
  }));
  activePageIdx = 0;
  selectedBtnIdx = pages[0]?.buttons?.length ? 0 : -1;
  isDirty = false;
  setStatus(`Sincronizado (${currentProfile})`, "ok");
  renderAll();
}

async function saveToServer() {
  setStatus("Guardando...");
  const icsList = (clientSettings.ics_urls || []).map((s) => s.trim()).filter(Boolean);
  const clientPayload = {
    ics_url: icsList[0] || "",
    ics_urls: icsList,
  };
  if (clientSettings.weather_lat !== "" && Number.isFinite(Number(clientSettings.weather_lat))) {
    clientPayload.weather_lat = Number(clientSettings.weather_lat);
  }
  if (clientSettings.weather_lon !== "" && Number.isFinite(Number(clientSettings.weather_lon))) {
    clientPayload.weather_lon = Number(clientSettings.weather_lon);
  }

  const res = await fetch(`/api/config?profile=${encodeURIComponent(currentProfile)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pages, client: clientPayload }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    setStatus("Error de validación", "err");
    alert(JSON.stringify(err.detail || "Revisa los campos (IDs únicos y valores no vacíos)"));
    return;
  }

  const saved = await res.json();
  currentProfile = saved.profile || currentProfile;
  profileNames = Array.isArray(saved.profiles) ? saved.profiles : profileNames;
  isDirty = false;
  setStatus(`Guardado (${currentProfile})`, "ok");
  renderProfileSelect();
}

async function pickNativePath(mode) {
  const btn = getCurrentButton();
  if (!btn) return;
  setStatus("Abriendo selector de Windows...");
  const res = await fetch("/api/pick-file", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode }),
  });
  if (!res.ok) {
    setStatus("No se pudo abrir el selector", "err");
    return;
  }
  const data = await res.json();
  if (data.path) {
    btn.action = { type: "open_file", value: data.path };
    document.getElementById("f-action-type").value = "open_file";
    document.getElementById("f-action-value").value = data.path;
    updateActionInputsUI("open_file");
    markDirty();
  } else {
    setStatus(isDirty ? "Cambios sin guardar" : "Sincronizado", isDirty ? "dirty" : "ok");
  }
}

document.getElementById("btn-reload").onclick = () => loadFromServer(currentProfile);
document.getElementById("btn-save").onclick = saveToServer;

document.getElementById("profile-select").addEventListener("change", (ev) => {
  const next = ev.target.value;
  if (isDirty && !confirm("Tienes cambios sin guardar. ¿Cambiar de perfil y descartarlos?")) {
    ev.target.value = currentProfile;
    return;
  }
  loadFromServer(next);
});

document.getElementById("btn-add-profile").onclick = async () => {
  const raw = prompt("Nombre del perfil (ej. tablet):", "tablet");
  if (!raw || !raw.trim()) return;
  const name = raw.trim().replace(/[^a-zA-Z0-9_-]+/g, "-").slice(0, 32);
  if (!name || name === "default" || profileNames.includes(name)) {
    alert("Ese perfil ya existe o no es válido.");
    return;
  }
  currentProfile = name;
  await saveToServer();
  await loadFromServer(name);
};

document.getElementById("btn-del-profile").onclick = async () => {
  if (currentProfile === "default") return;
  if (!confirm(`¿Eliminar el perfil "${currentProfile}"?`)) return;
  const res = await fetch(`/api/config?profile=${encodeURIComponent(currentProfile)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    setStatus("No se pudo eliminar el perfil", "err");
    return;
  }
  await loadFromServer("default");
};

document.getElementById("btn-add-page").onclick = () => {
  const title = prompt("Nombre de la nueva página:", "Atajos");
  if (!title || !title.trim()) return;
  const id = uniquePageId(slugify(title));
  pages.push({ id, title: title.trim(), buttons: [] });
  activePageIdx = pages.length - 1;
  selectedBtnIdx = -1;
  markDirty();
  renderAll();
};

document.getElementById("btn-rename-page").onclick = () => {
  const page = getCurrentPage();
  if (!page) return;
  const title = prompt("Nuevo nombre para la página:", page.title);
  if (!title || !title.trim()) return;
  page.title = title.trim();
  markDirty();
  renderPagesBar();
};

document.getElementById("btn-del-page").onclick = () => {
  if (pages.length <= 1) {
    alert("Debe quedar al menos una página.");
    return;
  }
  const page = getCurrentPage();
  if (!page || !confirm(`¿Eliminar la página "${page.title}"?`)) return;
  pages.splice(activePageIdx, 1);
  activePageIdx = Math.max(0, activePageIdx - 1);
  selectedBtnIdx = pages[activePageIdx]?.buttons?.length ? 0 : -1;
  markDirty();
  renderAll();
};

document.getElementById("btn-add-button").onclick = () => {
  const page = getCurrentPage();
  if (!page) return;
  const id = uniqueButtonId("nuevo_boton");
  page.buttons.push({
    id,
    label: "Nuevo botón",
    icon: "file",
    color: "#2563eb",
    size: "1x1",
    action: { type: "open_file", value: "" },
  });
  selectedBtnIdx = page.buttons.length - 1;
  markDirty();
  renderAll();
};

document.getElementById("f-label").addEventListener("input", (ev) => {
  const btn = getCurrentButton();
  if (!btn) return;
  btn.label = ev.target.value;
  markDirty();
  renderGridPreview();
});

document.getElementById("f-id").addEventListener("input", (ev) => {
  const btn = getCurrentButton();
  if (!btn) return;
  btn.id = ev.target.value.trim();
  markDirty();
});

document.getElementById("f-color").addEventListener("input", (ev) => {
  const btn = getCurrentButton();
  if (!btn) return;
  btn.color = ev.target.value;
  markDirty();
  renderGridPreview();
});

document.querySelectorAll("#size-group .pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    const btn = getCurrentButton();
    if (!btn) return;
    btn.size = pill.dataset.size;
    markDirty();
    renderGridPreview();
    renderInspector();
  });
});

document.getElementById("f-action-type").addEventListener("change", (ev) => {
  const btn = getCurrentButton();
  if (!btn) return;
  const type = ev.target.value;
  const currentText = document.getElementById("f-action-value").value;
  btn.action = {
    type,
    value:
      type === "hotkey"
        ? currentText.split(",").map((s) => s.trim()).filter(Boolean)
        : currentText,
  };
  updateActionInputsUI(type);
  markDirty();
});

document.getElementById("f-action-value").addEventListener("input", (ev) => {
  const btn = getCurrentButton();
  if (!btn) return;
  const type = document.getElementById("f-action-type").value;
  btn.action = {
    type,
    value:
      type === "hotkey"
        ? ev.target.value.split(",").map((s) => s.trim()).filter(Boolean)
        : ev.target.value,
  };
  markDirty();
});

document.getElementById("btn-pick-file").onclick = () => pickNativePath("file");
document.getElementById("btn-pick-folder").onclick = () => pickNativePath("folder");

document.querySelectorAll("#hotkey-presets [data-hotkey]").forEach((preset) => {
  preset.addEventListener("click", () => {
    const btn = getCurrentButton();
    if (!btn) return;
    const raw = preset.dataset.hotkey;
    document.getElementById("f-action-value").value = raw;
    btn.action = {
      type: "hotkey",
      value: raw.split(",").map((s) => s.trim()).filter(Boolean),
    };
    markDirty();
  });
});

document.getElementById("btn-move-prev").onclick = () => {
  const page = getCurrentPage();
  if (!page || selectedBtnIdx <= 0) return;
  const [item] = page.buttons.splice(selectedBtnIdx, 1);
  selectedBtnIdx -= 1;
  page.buttons.splice(selectedBtnIdx, 0, item);
  markDirty();
  renderAll();
};

document.getElementById("btn-move-next").onclick = () => {
  const page = getCurrentPage();
  if (!page || selectedBtnIdx < 0 || selectedBtnIdx >= page.buttons.length - 1) return;
  const [item] = page.buttons.splice(selectedBtnIdx, 1);
  selectedBtnIdx += 1;
  page.buttons.splice(selectedBtnIdx, 0, item);
  markDirty();
  renderAll();
};

document.getElementById("btn-dup-button").onclick = () => {
  const page = getCurrentPage();
  const btn = getCurrentButton();
  if (!page || !btn) return;
  const copy = JSON.parse(JSON.stringify(btn));
  copy.id = uniqueButtonId(slugify(btn.id));
  copy.label = `${btn.label} (copia)`;
  page.buttons.splice(selectedBtnIdx + 1, 0, copy);
  selectedBtnIdx += 1;
  markDirty();
  renderAll();
};

document.getElementById("btn-del-button").onclick = () => {
  const page = getCurrentPage();
  if (!page || selectedBtnIdx < 0) return;
  page.buttons.splice(selectedBtnIdx, 1);
  selectedBtnIdx = Math.min(selectedBtnIdx, page.buttons.length - 1);
  markDirty();
  renderAll();
};

document.getElementById("c-ics-urls").addEventListener("input", (ev) => {
  clientSettings.ics_urls = ev.target.value.split(/\r?\n/);
  markDirty();
});

document.getElementById("c-lat").addEventListener("input", (ev) => {
  clientSettings.weather_lat = ev.target.value;
  markDirty();
});

document.getElementById("c-lon").addEventListener("input", (ev) => {
  clientSettings.weather_lon = ev.target.value;
  markDirty();
});

initStaticPickers();
loadFromServer();
