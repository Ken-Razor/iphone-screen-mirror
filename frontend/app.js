/**
 * AirPlay Receiver Web Dashboard JavaScript
 * Handles WebSocket communication with Python AirPlay backend and updates UI.
 */

document.addEventListener("DOMContentLoaded", () => {
  const wsUrl = `ws://${window.location.hostname || 'localhost'}:8080`;
  let socket = null;

  // DOM Elements
  const statusDot = document.getElementById("statusDot");
  const statusText = document.getElementById("statusText");

  const emptyState = document.getElementById("emptyState");
  const mirrorContainer = document.getElementById("mirrorContainer");
  const connectedDeviceName = document.getElementById("connectedDeviceName");

  const valFps = document.getElementById("valFps");
  const valLatency = document.getElementById("valLatency");
  const valBitrate = document.getElementById("valBitrate");
  const valDecoder = document.getElementById("valDecoder");
  const valIpAddress = document.getElementById("valIpAddress");

  const selectResolution = document.getElementById("selectResolution");
  const btnSimulate = document.getElementById("btnSimulate");
  const btnRecord = document.getElementById("btnRecord");
  const btnFullscreen = document.getElementById("btnFullscreen");
  const viewport = document.getElementById("viewport");

  let isRecording = false;

  // Connect WebSocket
  function connectWebSocket() {
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      console.log("Connected to AirPlay Telemetry WebSocket");
    };

    socket.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.type === "telemetry") {
          updateDashboard(payload.data);
        }
      } catch (err) {
        console.error("Error parsing WebSocket message:", err);
      }
    };

    socket.onclose = () => {
      console.warn("WebSocket disconnected. Retrying in 3 seconds...");
      setTimeout(connectWebSocket, 3000);
    };

    socket.onerror = (err) => {
      console.error("WebSocket error:", err);
      socket.close();
    };
  }

  // Update Dashboard UI with Telemetry Data
  function updateDashboard(stats) {
    // 1. Status Indicator & Mirror Display Toggles
    if (stats.status === "Streaming" || stats.active_stream) {
      statusDot.className = "pulse-dot active";
      statusText.className = "status-badge streaming";
      statusText.textContent = `Connected: ${stats.connected_device || 'iPhone'}`;

      emptyState.classList.add("hidden");
      mirrorContainer.classList.remove("hidden");

      if (connectedDeviceName) {
        connectedDeviceName.textContent = stats.connected_device || "iPhone 15 Pro";
      }
    } else {
      statusDot.className = "pulse-dot";
      statusText.className = "status-badge idle";
      statusText.textContent = "Searching for iPhone...";

      emptyState.classList.remove("hidden");
      mirrorContainer.classList.add("hidden");
    }

    // 2. Update Stats Values
    valFps.innerHTML = `${stats.fps || 0} <small>FPS</small>`;
    valLatency.innerHTML = `${stats.latency || '0 ms'}`;
    valBitrate.innerHTML = `${stats.bitrate || '0 Mbps'}`;

    if (stats.decoder_backend) {
      valDecoder.textContent = stats.decoder_backend;
    }

    if (stats.device_ip) {
      valIpAddress.textContent = `${stats.device_ip} (Active)`;
    } else {
      valIpAddress.textContent = `Listening on Port 7000`;
    }
  }

  // Resolution Selector Event
  selectResolution.addEventListener("change", (e) => {
    const chosenRes = e.target.value;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        action: "set_resolution",
        resolution: chosenRes
      }));
    }
  });

  // Simulate Connection Button
  btnSimulate.addEventListener("click", () => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        action: "toggle_simulate_connection"
      }));
    }
  });

  // Record Button Toggle
  btnRecord.addEventListener("click", () => {
    isRecording = !isRecording;
    if (isRecording) {
      btnRecord.classList.remove("btn-secondary");
      btnRecord.classList.add("btn-primary");
      btnRecord.querySelector("span").textContent = "Recording...";
      btnRecord.querySelector("i").className = "ri-stop-circle-line";
    } else {
      btnRecord.classList.remove("btn-primary");
      btnRecord.classList.add("btn-secondary");
      btnRecord.querySelector("span").textContent = "Record";
      btnRecord.querySelector("i").className = "ri-record-circle-line";
    }
  });

  // Fullscreen Button Toggle
  btnFullscreen.addEventListener("click", () => {
    if (!document.fullscreenElement) {
      viewport.requestFullscreen().catch(err => {
        console.error(`Error attempting to enable fullscreen: ${err.message}`);
      });
    } else {
      document.exitFullscreen();
    }
  });

  // Initialize Connection
  connectWebSocket();
});
