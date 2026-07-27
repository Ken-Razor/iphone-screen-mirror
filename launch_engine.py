"""Launcher for OpenAirPlay AirPlay2 receiver engine."""
import sys
import os

# Set working directory to engine folder for ap2 module resolution
engine_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine")
os.chdir(engine_dir)
sys.path.insert(0, engine_dir)

# Patch sys.argv for the engine
sys.argv = [
    os.path.join(engine_dir, "ap2-receiver.py"),
    "-m", "WinAirPlay-Display",
    "-n", "{74BB0E24-3A28-446D-A269-E2E83C83010E}",
]



# Execute the engine
exec(open(os.path.join(engine_dir, "ap2-receiver.py")).read())
