"""
Network Diagnostic Script for AirPlay Discovery - v2
Tests mDNS broadcasting with interface-specific binding
"""
import socket
import struct
import time

def check_mdns():
    print("=" * 55)
    print(" AirPlay Network Diagnostics v2")
    print("=" * 55)
    
    # 1. Get PC IP
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        pc_ip = s.getsockname()[0]
    finally:
        s.close()
    print(f"\n[1] PC IP Address: {pc_ip}")

    # 2. Test zeroconf with SPECIFIC interface binding
    print("\n[2] Testing Zeroconf with interface-specific binding...")
    try:
        from zeroconf import Zeroconf, ServiceInfo, ServiceBrowser, IPVersion

        found_services = []
        
        class MyListener:
            def add_service(self, zc, type_, name):
                found_services.append(name)
                print(f"    DISCOVERED: {name}")
            def remove_service(self, zc, type_, name):
                pass
            def update_service(self, zc, type_, name):
                pass

        # Bind to SPECIFIC interface IP (not all)
        zc = Zeroconf(interfaces=[pc_ip], ip_version=IPVersion.V4Only)
        print(f"    Zeroconf bound to interface: {pc_ip}")
        
        # Register test AirPlay service
        info = ServiceInfo(
            "_airplay._tcp.local.",
            "DiagTest._airplay._tcp.local.",
            addresses=[socket.inet_aton(pc_ip)],
            port=7000,
            properties={
                b'deviceid': pc_ip.encode(),
                b'features': b'0x5A7FFFF7,0x1E',
                b'model': b'AppleTV3,2',
                b'srcvers': b'220.68',
            },
        )
        zc.register_service(info)
        print(f"    Registered: DiagTest._airplay._tcp.local.")
        
        # Browse for AirPlay services
        browser = ServiceBrowser(zc, "_airplay._tcp.local.", MyListener())
        print(f"    Browsing for _airplay._tcp.local. services (5 seconds)...")
        time.sleep(5)
        
        if found_services:
            print(f"\n    === SUCCESS === Found {len(found_services)} AirPlay service(s)!")
            print(f"    mDNS is WORKING. iPhone should be able to discover this.")
        else:
            print(f"\n    === FAILED === Could NOT discover the test service!")
            print(f"    mDNS multicast is still blocked.")
            print(f"    Possible fixes:")
            print(f"      1. Disable Windows Firewall temporarily:")
            print(f"         netsh advfirewall set allprofiles state off")
            print(f"      2. Or check if router blocks multicast")
        
        zc.unregister_service(info)
        zc.close()
        
    except Exception as e:
        print(f"    ERROR: {e}")
        import traceback
        traceback.print_exc()

    # 3. Check if iPhone can reach PC
    print(f"\n[3] Connectivity test:")
    print(f"    On your iPhone, open Safari and go to:")
    print(f"    http://{pc_ip}:7000")
    print(f"    If you see ANY response, the network path is open.")
    print()

if __name__ == "__main__":
    check_mdns()
