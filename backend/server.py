"""
Main Backend Application Server.
Integrates mDNS broadcasting, RTSP receiver, WebSockets, and Web UI static file server.
"""

import asyncio
import json
import logging
import os
import sys
import os
import websockets
from http.server import SimpleHTTPRequestHandler
from socketserver import TCPServer
import threading

# Ensure backend directory is in sys.path for relative imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mdns_publisher import AirPlaymDNSService, get_local_ip, get_mac_address
from stream_receiver import AirPlayStreamReceiver


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("AirPlayMainServer")

# Global connected WebSocket clients for dashboard telemetry
connected_ws_clients = set()
stream_receiver = None
mdns_service = None

def broadcast_telemetry(stats):
    """Sends JSON status payload to all connected Web Dashboard UI clients."""
    if not connected_ws_clients:
        return
    message = json.dumps({
        "type": "telemetry",
        "data": stats
    })
    websockets.broadcast(connected_ws_clients, message)

async def ws_handler(websocket, path=None):
    """Handles WebSocket connections from the Dashboard frontend."""
    connected_ws_clients.add(websocket)
    logger.info(f"Web Dashboard connected via WebSocket ({len(connected_ws_clients)} clients)")
    
    # Send initial telemetry snapshot
    if stream_receiver:
        await websocket.send(json.dumps({
            "type": "telemetry",
            "data": stream_receiver.stats
        }))

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                action = data.get("action")
                
                if action == "set_resolution":
                    res = data.get("resolution", "1920x1080")
                    if stream_receiver:
                        stream_receiver.stats["resolution"] = res
                        stream_receiver.notify_telemetry()
                        
                elif action == "toggle_simulate_connection":
                    if stream_receiver:
                        is_connected = stream_receiver.stats["status"] == "Streaming"
                        if is_connected:
                            stream_receiver.stats["status"] = "Idle"
                            stream_receiver.stats["connected_device"] = None
                            stream_receiver.stats["device_ip"] = None
                            stream_receiver.stats["active_stream"] = False
                            stream_receiver.stats["fps"] = 0
                            stream_receiver.stats["bitrate"] = "0 Mbps"
                            stream_receiver.stats["latency"] = "0 ms"
                        else:
                            stream_receiver.stats["status"] = "Streaming"
                            stream_receiver.stats["connected_device"] = "iPhone 15 Pro"
                            stream_receiver.stats["device_ip"] = "1920.168.1.45"
                            stream_receiver.stats["active_stream"] = True
                            stream_receiver.stats["fps"] = 60
                            stream_receiver.stats["bitrate"] = "14.2 Mbps"
                            stream_receiver.stats["latency"] = "15 ms"
                        stream_receiver.notify_telemetry()
            except Exception as ex:
                logger.error(f"Error handling WS command: {ex}")

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        connected_ws_clients.remove(websocket)
        logger.info("Web Dashboard disconnected from WebSocket")

def run_http_server(frontend_path, port=3000):
    """Serves the static Frontend web files."""
    class CustomHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=frontend_path, **kwargs)

        def do_GET(self):
            if self.path == '/favicon.ico':
                self.send_response(204)
                self.end_headers()
                return
            super().do_GET()

        def log_message(self, format, *args):
            if args and isinstance(args[0], str) and "favicon.ico" in args[0]:
                return
            super().log_message(format, *args)



    TCPServer.allow_reuse_address = True
    with TCPServer(("0.0.0.0", port), CustomHandler) as httpd:
        logger.info(f"Web Dashboard UI accessible at http://localhost:{port} or http://{get_local_ip()}:{port}")
        httpd.serve_forever()

async def main():
    global stream_receiver, mdns_service
    
    # 1. Start mDNS Service asynchronously
    mdns_service = AirPlaymDNSService(device_name="WinAirPlay-Display", port=7000)
    await mdns_service.start()
    
    # 2. Start RTSP Stream Receiver
    stream_receiver = AirPlayStreamReceiver(port=7000, on_telemetry_update=broadcast_telemetry)
    await stream_receiver.start()

    # 3. Start HTTP Server for Web Dashboard UI
    frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
    http_thread = threading.Thread(target=run_http_server, args=(frontend_dir, 3000), daemon=True)
    http_thread.start()

    # 4. Start WebSocket Server for UI Telemetry
    async with websockets.serve(ws_handler, "0.0.0.0", 8080):
        logger.info("WebSocket Telemetry Server running on port 8080")
        logger.info("=============================================================")
        logger.info(f" AirPlay Receiver Ready! Name: 'WinAirPlay-Display'")
        logger.info(f" PC Local IP: {get_local_ip()} | MAC: {get_mac_address()}")
        logger.info(f" Open Dashboard: http://localhost:3000")
        logger.info("=============================================================")
        try:
            await asyncio.Future()  # Run forever
        finally:
            if mdns_service:
                await mdns_service.stop()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Stopping AirPlay Receiver...")
        sys.exit(0)

