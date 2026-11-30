const canvas = document.getElementById("vibration-chart");
const context = canvas.getContext("2d");
const colors = ["#b6f36b", "#62c5ff", "#ff9c6e"];
const axisNames = ["ax", "ay", "az"];
const apiSettings = document.getElementById("api-settings");
const apiForm = document.getElementById("api-form");
const apiInput = document.getElementById("api-url");
const simulationForm = document.getElementById("simulation-form");
const simulationCategory = document.getElementById("simulation-category");
let readings = [];
let simulationSelectionDirty = false;

function simulationLabel(category) {
  return category === "NORMAL" ? "Actual readings" : category;
}

function getApiBase() {
  const saved = window.localStorage.getItem("motorguard-api-base");
  if (saved) return saved.replace(/\/+$/, "");
  if (["localhost", "127.0.0.1"].includes(window.location.hostname)) {
    return window.location.origin;
  }
  return "";
}

function setConnectionLabel(label) {
  document.getElementById("connection-dot").classList.remove("online");
  document.getElementById("connection-label").textContent = label;
}

function resizeCanvas() {
  const scale = window.devicePixelRatio || 1;
  const bounds = canvas.getBoundingClientRect();
  canvas.width = Math.round(bounds.width * scale);
  canvas.height = Math.round(bounds.height * scale);
  context.setTransform(scale, 0, 0, scale, 0, 0);
  drawChart();
}

function drawChart() {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  context.clearRect(0, 0, width, height);
  if (!readings.length) return;

  const values = readings.flatMap((reading) => axisNames.map((axis) => reading[axis]));
  const minimum = Math.min(...values);
  const maximum = Math.max(...values);
  const padding = { top: 12, right: 8, bottom: 14, left: 44 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  const span = Math.max(maximum - minimum, 1);
  const midpoint = (maximum + minimum) / 2;
  const range = Math.max(span, Math.abs(midpoint) * 0.04, 100);
  const low = midpoint - range / 2;
  const high = midpoint + range / 2;

  context.font = "10px DM Mono, monospace";
  context.textAlign = "right";
  context.textBaseline = "middle";
  context.strokeStyle = "#293541";
  context.fillStyle = "#718191";
  for (let tick = 0; tick <= 4; tick += 1) {
    const y = padding.top + (plotHeight * tick) / 4;
    const label = Math.round(high - ((high - low) * tick) / 4);
    context.beginPath();
    context.moveTo(padding.left, y);
    context.lineTo(width - padding.right, y);
    context.stroke();
    context.fillText(String(label), padding.left - 8, y);
  }

  axisNames.forEach((axis, axisIndex) => {
    context.beginPath();
    context.lineWidth = 1.7;
    context.strokeStyle = colors[axisIndex];
    readings.forEach((reading, index) => {
      const x = padding.left + (plotWidth * index) / Math.max(readings.length - 1, 1);
      const y = padding.top + ((high - reading[axis]) / (high - low)) * plotHeight;
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
    context.stroke();
  });
}

function formatTime(value) {
  if (!value) return "Waiting for data";
  return new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function showStatus(data) {
  const connected = data.connected && Date.now() - new Date(data.last_seen).getTime() < 10000;
  document.getElementById("connection-dot").classList.toggle("online", connected);
  document.getElementById("connection-label").textContent = connected ? "Device connected" : "Waiting for device";
  document.getElementById("last-seen").textContent = formatTime(data.last_seen);

  const healthValue = document.getElementById("health-value");
  healthValue.textContent = data.health.status;
  healthValue.classList.toggle(
    "defective",
    !["healthy", "NORMAL", "waiting"].includes(data.health.status),
  );
  healthValue.classList.toggle("waiting", data.health.status === "waiting");
  document.getElementById("health-detail").textContent = data.health.detail;
  document.getElementById("current-value").textContent = Number.isFinite(data.current_a) ? data.current_a.toFixed(2) : "--";
  document.getElementById("temperature-value").textContent = Number.isFinite(data.temperature_c) ? data.temperature_c.toFixed(1) : "--";
  if (data.simulation?.category && !simulationSelectionDirty) {
    simulationCategory.value = data.simulation.category;
    document.getElementById("simulation-message").textContent =
      `Selected condition: ${simulationLabel(data.simulation.category)}`;
  }

  readings = data.readings.slice(-120);
  document.getElementById("chart-empty").hidden = readings.length > 0;
  document.getElementById("sample-count").textContent = `${data.readings.length} samples`;
  drawChart();
}

async function refresh() {
  const apiBase = getApiBase();
  if (!apiBase) {
    setConnectionLabel("Configure API URL");
    document.getElementById("health-detail").textContent = "Add your API URL to start receiving readings.";
    apiSettings.hidden = false;
    return;
  }
  try {
    const response = await fetch(`${apiBase}/api/status`, { cache: "no-store" });
    if (!response.ok) throw new Error(`Dashboard API returned ${response.status}`);
    showStatus(await response.json());
  } catch (error) {
    setConnectionLabel("API unavailable · check URL or CORS");
    console.error("Could not refresh dashboard:", error);
  }
}

document.getElementById("settings-toggle").addEventListener("click", () => {
  apiSettings.hidden = !apiSettings.hidden;
});

apiForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const value = apiInput.value.trim().replace(/\/+$/, "");
  try {
    const url = new URL(value);
    const localHttp = ["localhost", "127.0.0.1"].includes(url.hostname);
    if (url.pathname !== "/" || url.search || url.hash) {
      throw new Error("Enter the API origin only, without a path.");
    }
    if (url.protocol !== "https:" && !(localHttp && url.protocol === "http:")) {
      throw new Error("Use an HTTPS API URL (HTTP is allowed only on localhost).");
    }
    window.localStorage.setItem("motorguard-api-base", value);
    document.getElementById("api-error").textContent = "";
    apiSettings.hidden = true;
    refresh();
  } catch (error) {
    document.getElementById("api-error").textContent = error instanceof TypeError
      ? "Enter a valid API URL."
      : error.message;
  }
});

simulationForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const apiBase = getApiBase();
  const message = document.getElementById("simulation-message");
  const button = simulationForm.querySelector("button");
  if (!apiBase) {
    message.textContent = "Configure the API URL before sending a simulation.";
    return;
  }

  button.disabled = true;
  message.textContent = "Sending selected condition to the API...";
  try {
    const response = await fetch(`${apiBase}/api/simulation`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category: simulationCategory.value }),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || `Simulation request returned ${response.status}`);
    }
    simulationSelectionDirty = false;
    message.textContent = `${simulationLabel(result.category)} queued. Waiting for the ESP32 to apply it.`;
  } catch (error) {
    message.textContent = "Could not send simulation. Check the API URL or CORS settings.";
    console.error("Could not send simulation:", error);
  } finally {
    button.disabled = false;
  }
});

simulationCategory.addEventListener("change", () => {
  simulationSelectionDirty = true;
});

apiInput.value = getApiBase();
apiSettings.hidden = Boolean(getApiBase());
window.addEventListener("resize", resizeCanvas);
resizeCanvas();
refresh();
window.setInterval(refresh, 1500);
