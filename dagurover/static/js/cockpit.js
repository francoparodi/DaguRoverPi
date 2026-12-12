// Cockpit: sends drive commands and heartbeats to the rover and shows its state.
// The server stops the motors when heartbeats stop arriving (see watchdog.py),
// so closing the tab or losing Wi-Fi never leaves the rover running.
(() => {
  "use strict";

  const root = document.getElementById("cockpit");
  if (!root) return;

  const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
  const heartbeatMs = Number(root.dataset.heartbeatInterval) * 1000;
  const linkStatus = document.getElementById("link-status");
  const commandStatus = document.getElementById("command-status");
  const powerInput = document.getElementById("power");
  const powerValue = document.getElementById("power-value");
  const buttons = document.querySelectorAll(".drive-button");

  const KEY_COMMANDS = {
    ArrowUp: "FORWARD",
    ArrowDown: "BACKWARD",
    ArrowLeft: "COUNTERCLOCKWISE",
    ArrowRight: "CLOCKWISE",
    " ": "STOP",
  };

  async function post(url, body = {}) {
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify(body),
      });
      if (response.status === 401) {
        window.location.reload(); // session expired: back to the login page
        return;
      }
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setLink(true);
      render(await response.json());
    } catch (error) {
      console.warn("Request failed:", error);
      setLink(false);
    }
  }

  function setLink(online) {
    linkStatus.textContent = online ? "online" : "offline";
    linkStatus.className = `badge ${online ? "text-bg-success" : "text-bg-danger"}`;
  }

  function render(status) {
    commandStatus.textContent = status.command;
    buttons.forEach((button) => {
      button.classList.toggle("active", button.dataset.command === status.command);
    });
    if (document.activeElement !== powerInput) {
      powerInput.value = status.power;
      powerValue.textContent = status.power;
    }
    renderGps(status.gps);
  }

  function renderGps(gps) {
    const position = document.getElementById("gps-position");
    if (!gps || !gps.hasPosition) {
      position.textContent = "no fix";
    } else {
      const text = `${gps.latitude.toFixed(6)}, ${gps.longitude.toFixed(6)}`;
      position.replaceChildren(
        Object.assign(document.createElement("a"), {
          href: gps.mapUrl,
          target: "_blank",
          rel: "noopener",
          textContent: text,
        }),
      );
    }
    document.getElementById("gps-altitude").textContent =
      gps && gps.altitude != null ? `${gps.altitude.toFixed(1)} m` : "–";
    document.getElementById("gps-satellites").textContent = gps ? gps.satellites : "–";
  }

  const drive = (command) => post(root.dataset.driveUrl, { command });

  buttons.forEach((button) => {
    button.addEventListener("click", () => drive(button.dataset.command));
  });

  document.addEventListener("keydown", (event) => {
    const command = KEY_COMMANDS[event.key];
    if (!command || event.repeat || event.target.matches("input, textarea")) return;
    event.preventDefault();
    drive(command);
  });

  powerInput.addEventListener("input", () => {
    powerValue.textContent = powerInput.value;
  });
  powerInput.addEventListener("change", () => {
    post(root.dataset.powerUrl, { power: Number(powerInput.value) });
  });

  // Stop the rover when the page is hidden (tab closed or switched).
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") drive("STOP");
  });

  post(root.dataset.heartbeatUrl);
  setInterval(() => post(root.dataset.heartbeatUrl), heartbeatMs);
})();
