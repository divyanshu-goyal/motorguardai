const apiSettings = document.getElementById("api-settings");
const apiForm = document.getElementById("api-form");
const apiInput = document.getElementById("api-url");
const simulationForm = document.getElementById("simulation-form");
const simulationCategory = document.getElementById("simulation-category");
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
refresh();
window.setInterval(refresh, 1500);
