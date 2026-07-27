"""
Register AirPlay service using Apple's Bonjour (mDNSResponder) via pybonjour/ctypes.
Falls back to raw mDNS packet sending if Bonjour API unavailable.
"""
import socket
import struct
import time
import ctypes
import ctypes.wintypes

def get_pc_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    finally:
        s.close()

def build_mdns_name(name):
    """Encode a DNS name into mDNS wire format."""
    parts = name.split('.')
    result = b''
    for part in parts:
        if part:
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
        if isinstance(value, str):
            value = value.encode()
        if isinstance(value, int):
            value = str(value).encode()
        entry = key + b'=' + value
        result += bytes([len(entry)]) + entry
    return result

def build_mdns_response(service_name, service_type, hostname, ip, port, txt_props):
    """Build a complete mDNS response packet advertising an AirPlay service."""
    
    transaction_id = b'\x00\x00'
    flags = b'\x84\x00'  # Response, Authoritative
    questions = b'\x00\x00'
    answer_rrs = b'\x00\x04'  # 4 answer records
    authority_rrs = b'\x00\x00'
    additional_rrs = b'\x00\x00'
    
    header = transaction_id + flags + questions + answer_rrs + authority_rrs + additional_rrs
    
    full_name = f"{service_name}.{service_type}.local."
    type_name = f"{service_type}.local."
    host_name = f"{hostname}.local."
    
    records = b''
    
    # 1. PTR Record: _airplay._tcp.local. -> ServiceName._airplay._tcp.local.
    ptr_name = build_mdns_name(type_name)
    ptr_rdata = build_mdns_name(full_name)
    records += ptr_name
    records += b'\x00\x0c'  # TYPE PTR
    records += b'\x00\x01'  # CLASS IN
    records += b'\x00\x00\x11\x94'  # TTL 4500
    records += struct.pack('!H', len(ptr_rdata))
    records += ptr_rdata
    
    # 2. SRV Record: ServiceName._airplay._tcp.local. -> host:port
    srv_name = build_mdns_name(full_name)
    srv_target = build_mdns_name(host_name)
    srv_rdata = struct.pack('!HHH', 0, 0, port) + srv_target
    records += srv_name
    records += b'\x00\x21'  # TYPE SRV
    records += b'\x80\x01'  # CLASS IN, cache flush
    records += b'\x00\x00\x00\x78'  # TTL 120
    records += struct.pack('!H', len(srv_rdata))
    records += srv_rdata
    
    # 3. TXT Record
    txt_name = build_mdns_name(full_name)
    txt_rdata = build_txt_record(txt_props)
    records += txt_name
    records += b'\x00\x10'  # TYPE TXT
    records += b'\x80\x01'  # CLASS IN, cache flush
    records += b'\x00\x00\x11\x94'  # TTL 4500
    records += struct.pack('!H', len(txt_rdata))
    records += txt_rdata
    
    # 4. A Record: hostname.local. -> IP
    a_name = build_mdns_name(host_name)
    a_rdata = socket.inet_aton(ip)
    records += a_name
    records += b'\x00\x01'  # TYPE A
    records += b'\x80\x01'  # CLASS IN, cache flush
    records += b'\x00\x00\x00\x78'  # TTL 120
    records += struct.pack('!H', len(a_rdata))
    records += a_rdata
    
    return header + records

def send_mdns_announcement(ip, port=7000, device_name="WinAirPlay-Display", mac="d4e98a55e49d"):
    """Send raw mDNS multicast announcement packets."""
    
    MDNS_ADDR = '224.0.0.251'
    MDNS_PORT = 5353
    
    hostname = mac.replace(':', '')
    
    txt_props = {
        "deviceid": mac[0:2]+':'+mac[2:4]+':'+mac[4:6]+':'+mac[6:8]+':'+mac[8:10]+':'+mac[10:12],
        "features": "0x5A7FFFF7,0x1E",
        "flags": "0x4",
        "model": "AppleTV3,2",
        "name": device_name,
        "pi": "aa5cb8df-7f14-4249-901a-5e748ce57a93",
        "pk": "b07727d6f6cd6e08b58ede525ec3cdeaa252ad9f683b1c65a39a6c4b020a1e8f",
        "srcvers": "366.0",
        "vv": "2",
    }
    
    # Build mDNS response packet
    packet = build_mdns_response(device_name, "_airplay._tcp", hostname, ip, port, txt_props)
    
    # Create UDP socket for multicast
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    # Set multicast interface to our IP
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
    
    # Set TTL
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    
    # Enable multicast loopback (for self-test)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    
    print(f"[mDNS] Broadcasting AirPlay service: {device_name}")
    print(f"[mDNS] IP: {ip}, Port: {port}")
    print(f"[mDNS] Multicast group: {MDNS_ADDR}:{MDNS_PORT}")
    print(f"[mDNS] Packet size: {len(packet)} bytes")
    print()
    
    # Send announcement repeatedly (mDNS requires periodic announcements)
    count = 0
    try:
        while True:
            sock.sendto(packet, (MDNS_ADDR, MDNS_PORT))
            count += 1
            if count <= 5:
                print(f"[mDNS] Sent announcement #{count}")
            elif count == 6:
                print(f"[mDNS] Continuing to broadcast every 2 seconds...")
                print(f"[mDNS] Check your iPhone now: Control Center > Screen Mirroring")
            time.sleep(2)
    except KeyboardInterrupt:
        print(f"\n[mDNS] Stopped after {count} announcements")
    finally:
        sock.close()

if __name__ == "__main__":
    ip = get_pc_ip()
    print("=" * 55)
    print(" Raw mDNS AirPlay Broadcaster")
    print(" (Bypasses zeroconf library completely)")
    print("=" * 55)
    print()
    send_mdns_announcement(ip)
