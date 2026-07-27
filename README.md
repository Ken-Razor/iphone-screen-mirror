# iPhone to Windows Screen Mirroring Receiver

A feature-rich open-source AirPlay screen mirroring receiver for Windows with a modern web dashboard.

![AirPlay Receiver](frontend/index.html)

## Features

- 📱 **AirPlay mDNS Discovery**: Automatically advertises `_airplay._tcp` and `_raop._tcp` over Wi-Fi so iPhones discover the Windows PC.
- ⚡ **Low-Latency Streaming**: RTSP protocol handler with hardware-accelerated H.264 decoding pipeline support (GStreamer / FFmpeg).
- 🖥️ **Glassmorphism Web Dashboard**: Live telemetry monitoring FPS, latency, bitrate, connected device IP, and stream resolution controls.
- 🔴 **Screen Recording & Controls**: One-click screen recording toggle and full-screen view.

---

## Prerequisites (Windows)

1. **Python 3.9+** installed on Windows.
2. *(Optional for Native H.264 Acceleration)*: **GStreamer for Windows** (MSVC 64-bit runtime/SDK) or **FFmpeg**.

---

## Quick Setup & Installation

### Option A: One-Click Windows Batch Launcher

Double-click `run.bat` in the root folder. It will install Python dependencies automatically and start both the AirPlay Receiver Server and the Web Dashboard.

### Option B: Manual Setup

1. **Install Dependencies**:
   ```cmd
   cd backend
   pip install -r requirements.txt
   ```

2. **Start the Receiver Server**:
   ```cmd
   python server.py
   ```

3. **Open the Web Dashboard**:
   Open `http://localhost:3000` in your web browser.

---

## How to Connect Your iPhone

1. Make sure your **iPhone** and **Windows PC** are connected to the **same Wi-Fi network**.
2. On your iPhone, swipe down to open **Control Center**.
3. Tap **Screen Mirroring** (two overlapping rectangles icon).
4. Select **WinAirPlay-Display** from the list.
5. Your iPhone screen will start mirroring instantly on Windows!

---

## Project Structure

```text
iphone-screen-mirror/
├── backend/
│   ├── server.py              # Main entry point (HTTP + WebSocket server)
│   ├── mdns_publisher.py      # Zeroconf mDNS AirPlay service publisher
│   ├── stream_receiver.py     # RTSP stream handler & telemetry metrics
│   └── requirements.txt       # Python dependencies
├── frontend/
│   ├── index.html             # Web dashboard UI layout
│   ├── style.css              # Glassmorphism dark mode styling
│   └── app.js                 # WebSocket client & dashboard controller
├── run.bat                    # One-click Windows batch launcher
└── README.md                  # Documentation
```
