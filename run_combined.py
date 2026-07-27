"""
Combined AirPlay 2 Receiver with Raw mDNS Broadcaster.
Uses raw UDP multicast for service discovery (bypasses broken zeroconf)
and runs the ap2-receiver engine for actual AirPlay protocol handling.
"""
import socket
import struct
import time
import threading
import sys
import os

def get_pc_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    finally:
        s.close()

def build_dns_name(name):
    """Encode a DNS name into wire format."""
    parts = name.rstrip('.').split('.')
    result = b''
    for part in parts:
        encoded = part.encode('utf-8')
        result += bytes([len(encoded)]) + encoded
    result += b'\x00'
    return result

def build_txt_record(props):
    """Build DNS TXT record from dict."""
    result = b''
    for key, value in props.items():
        if isinstance(key, str):
            key = key.encode()
        if isinstance(value, (str, int)):
            value = str(value).encode()
        entry = key + b'=' + value
        result += bytes([len(entry)]) + entry
    return result

def build_airplay_announcement(device_name, ip, port, mac):
    """Build complete mDNS announcement for AirPlay service."""
    
    service_type = "_airplay._tcp.local."
    full_name = f"{device_name}.{service_type}"
    host_name = f"{mac.replace(':','')}.local."
    
    device_id = mac
    
    txt_props = {
        "acl": "0",
        "deviceid": device_id,
        "features": "0x780b81,0x8030040",
        "flags": "0x4",
        "gid": "5dccfd20-b166-49cc-a593-6abd5f724ddb",
        "model": "AppleTV3,2",
        "manufacturer": "OpenAirplay",
        "name": device_name,
        "pi": "aa5cb8df-7f14-4249-901a-5e748ce57a93",
        "pk": "b07727d6f6cd6e08b58ede525ec3cdeaa252ad9f683b1c65a39a6c4b020a1e8f",
        "protovers": "1.1",
        "srcvers": "366.0",
        "vv": "2",
    }
    
    # Build mDNS response
    header = struct.pack('!HHHHHH',
        0x0000,  # Transaction ID
        0x8400,  # Flags: Response, Authoritative
        0,       # Questions
        4,       # Answer RRs (PTR + SRV + TXT + A)
        0,       # Authority RRs
        0        # Additional RRs
    )
    
    records = b''
    
    # PTR Record: _airplay._tcp.local. -> name._airplay._tcp.local.
    records += build_dns_name(service_type)
    records += struct.pack('!HHI', 0x000C, 0x0001, 4500)  # PTR, IN, TTL
    ptr_rdata = build_dns_name(full_name)
    records += struct.pack('!H', len(ptr_rdata)) + ptr_rdata
    
    # SRV Record: name._airplay._tcp.local. -> host:port
    records += build_dns_name(full_name)
    srv_target = build_dns_name(host_name)
    srv_rdata = struct.pack('!HHH', 0, 0, port) + srv_target
    records += struct.pack('!HHI', 0x0021, 0x8001, 120)  # SRV, IN+flush, TTL
    records += struct.pack('!H', len(srv_rdata)) + srv_rdata
    
    # TXT Record
    records += build_dns_name(full_name)
    txt_rdata = build_txt_record(txt_props)
    records += struct.pack('!HHI', 0x0010, 0x8001, 4500)  # TXT, IN+flush, TTL
    records += struct.pack('!H', len(txt_rdata)) + txt_rdata
    
    # A Record: host.local. -> IP
    records += build_dns_name(host_name)
    a_rdata = socket.inet_aton(ip)
    records += struct.pack('!HHI', 0x0001, 0x8001, 120)  # A, IN+flush, TTL
    records += struct.pack('!H', len(a_rdata)) + a_rdata
    
    return header + records

def parse_dns_name(data, offset):
    """Parse a DNS name from wire format, handling compression."""
    labels = []
    while offset < len(data):
        length = data[offset]
        if length == 0:
            offset += 1
            break
        if (length & 0xC0) == 0xC0:  # Pointer
            ptr = struct.unpack('!H', data[offset:offset+2])[0] & 0x3FFF
            name, _ = parse_dns_name(data, ptr)
            labels.append(name)
            offset += 2
            return '.'.join(labels), offset
        else:
            offset += 1
            labels.append(data[offset:offset+length].decode('utf-8', errors='replace'))
            offset += length
    return '.'.join(labels), offset

def mdns_responder(ip, port, device_name, mac, stop_event):
    """Listen for mDNS queries and respond with our AirPlay service."""
    
    MDNS_ADDR = '224.0.0.251'
    MDNS_PORT = 5353
    
    announcement = build_airplay_announcement(device_name, ip, port, mac)
    
    # Create sending socket
    send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    send_sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
    send_sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    send_sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    
    # Create receiving socket
    recv_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    recv_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        recv_sock.bind(('', MDNS_PORT))
    except OSError:
        recv_sock.bind((ip, MDNS_PORT))
    
    mreq = struct.pack('4s4s', socket.inet_aton(MDNS_ADDR), socket.inet_aton(ip))
    try:
        recv_sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
    except OSError:
        pass
    
    recv_sock.settimeout(1.0)
    
    print(f"[mDNS] Responder active on {ip}")
    print(f"[mDNS] Listening for queries on {MDNS_ADDR}:{MDNS_PORT}")
    
    # Send initial announcements (burst of 3)
    for i in range(3):
        send_sock.sendto(announcement, (MDNS_ADDR, MDNS_PORT))
        time.sleep(0.5)
    print(f"[mDNS] Sent 3 initial announcements")
    
    last_announce = time.time()
    
    while not stop_event.is_set():
        try:
            data, addr = recv_sock.recvfrom(4096)
            
            # Check if this is a query (QR=0)
            if len(data) >= 12:
                flags = struct.unpack('!H', data[2:4])[0]
                is_query = (flags & 0x8000) == 0
                
                if is_query:
                    # Parse question section
                    qdcount = struct.unpack('!H', data[4:6])[0]
                    offset = 12
                    
                    for _ in range(qdcount):
                        if offset >= len(data):
                            break
                        qname, offset = parse_dns_name(data, offset)
                        if offset + 4 <= len(data):
                            qtype, qclass = struct.unpack('!HH', data[offset:offset+4])
                            offset += 4
                            
                            # Respond to AirPlay queries
                            if '_airplay._tcp.local' in qname:
                                send_sock.sendto(announcement, (MDNS_ADDR, MDNS_PORT))
                                print(f"[mDNS] Responded to query from {addr[0]} for {qname}")
        except socket.timeout:
            pass
        except Exception as e:
            if not stop_event.is_set():
                pass
        
        # Periodic re-announcement every 20 seconds
        if time.time() - last_announce > 20:
            send_sock.sendto(announcement, (MDNS_ADDR, MDNS_PORT))
            last_announce = time.time()
    
    send_sock.close()
    recv_sock.close()
    print("[mDNS] Responder stopped")

def main():
    ip = get_pc_ip()
    mac = "d4:e9:8a:55:e4:9d"
    device_name = "WinAirPlay-Display"
    port = 7000
    
    print("=" * 60)
    print("  AirPlay 2 Receiver with Raw mDNS Discovery")
    print("=" * 60)
    print(f"  Device Name : {device_name}")
    print(f"  IP Address  : {ip}")
    print(f"  Port        : {port}")
    print(f"  MAC         : {mac}")
    print("=" * 60)
    print()
    
    # Start mDNS responder thread
    stop_event = threading.Event()
    mdns_thread = threading.Thread(
        target=mdns_responder,
        args=(ip, port, device_name, mac, stop_event),
        daemon=True
    )
    mdns_thread.start()
    
    print()
    print("=" * 60)
    print("  On your iPhone: Control Center > Screen Mirroring")
    print(f"  Select: {device_name}")
    print("=" * 60)
    print()
    
    # Start the AirPlay 2 receiver engine as subprocess
    engine_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine")
    
    import netifaces as ni
    # Find the GUID for our IP
    iface_guid = None
    for i in ni.interfaces():
        addrs = ni.ifaddresses(i)
        if ni.AF_INET in addrs:
            if addrs[ni.AF_INET][0].get("addr") == ip:
                iface_guid = i
                break
    
    if not iface_guid:
        print(f"[!] Could not find network interface for {ip}")
        stop_event.set()
        return
    
    import subprocess
    engine_script = os.path.join(engine_dir, "ap2-receiver.py")
    
    try:
        proc = subprocess.Popen(
            [sys.executable, engine_script, "-m", device_name, "-n", iface_guid, "--debug"],
            cwd=engine_dir,
        )
        proc.wait()
    except KeyboardInterrupt:
        print("\n[*] Shutting down...")
        proc.terminate()
    finally:
        stop_event.set()
        mdns_thread.join(timeout=2)

if __name__ == "__main__":
    main()

