"""
Test mDNS after stopping conflicting services.
Stops Bonjour and Windows mDNS, then tests zeroconf.
"""
import subprocess
import socket
import time
import sys

pc_ip = None
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    s.connect(('8.8.8.8', 80))
    pc_ip = s.getsockname()[0]
finally:
    s.close()

print(f"PC IP: {pc_ip}")
print()

# Stop Bonjour service
print("[1] Stopping Bonjour Service (mDNSResponder)...")
r = subprocess.run(["net", "stop", "Bonjour Service"], capture_output=True, text=True)
print(f"    {r.stdout.strip() or r.stderr.strip()}")

# Stop Windows mDNS Responder  
print("[2] Stopping Windows mDNS (dnscache)...")
# Don't stop dnscache, it will break DNS. Just note it.
print("    (Skipping - stopping DNS Client would break DNS resolution)")

time.sleep(1)

# Now test zeroconf
print()
print("[3] Testing Zeroconf mDNS broadcast...")
from zeroconf import Zeroconf, ServiceInfo, ServiceBrowser, IPVersion

found = []

class Listener:
    def add_service(self, zc, type_, name):
        found.append(name)
        print(f"    FOUND: {name}")
    def remove_service(self, zc, type_, name):
        pass
    def update_service(self, zc, type_, name):
        pass

zc = Zeroconf(interfaces=[pc_ip], ip_version=IPVersion.V4Only)

info = ServiceInfo(
    "_airplay._tcp.local.",
    "TestAirPlay._airplay._tcp.local.",
    addresses=[socket.inet_aton(pc_ip)],
    port=7000,
    properties={b'deviceid': pc_ip.encode(), b'features': b'0x5A7FFFF7,0x1E'},
)
zc.register_service(info)
print(f"    Registered TestAirPlay on {pc_ip}:7000")

browser = ServiceBrowser(zc, "_airplay._tcp.local.", Listener())
print(f"    Browsing for 5 seconds...")
time.sleep(5)

if found:
    print(f"\n    === SUCCESS! mDNS is now working! ===")
else:
    print(f"\n    === STILL FAILED ===")
    print(f"    The issue is NOT Bonjour conflict.")
    print(f"    Your network may block multicast traffic.")

zc.unregister_service(info)
zc.close()

# Restart Bonjour
print()
print("[4] Restarting Bonjour Service...")
r = subprocess.run(["net", "start", "Bonjour Service"], capture_output=True, text=True)
print(f"    {r.stdout.strip() or r.stderr.strip()}")
