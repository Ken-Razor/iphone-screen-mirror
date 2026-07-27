"""
mDNS Zeroconf Service Publisher for AirPlay Screen Mirroring.
Broadcasts _airplay._tcp and _raop._tcp services over local network using AsyncZeroconf.
Supports multi-interface binding (Wi-Fi, Ethernet, Mobile Hotspot).
"""

import socket
import logging
import asyncio
from zeroconf import ServiceInfo
from zeroconf.asyncio import AsyncZeroconf

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AirPlaymDNS")

def get_local_ips():
    """Returns all active IPv4 addresses of the machine (Hotspot, Wi-Fi, LAN)."""
    ips = []
    
    # 1. Primary socket IP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        primary_ip = s.getsockname()[0]
        if not primary_ip.startswith('127.'):
            ips.append(primary_ip)
        s.close()
    except Exception:
        pass

    # 2. Hostname resolution IPs (Hotspot / secondary adapters)
    try:
        hostname = socket.gethostname()
        for item in socket.getaddrinfo(hostname, None):
            ip = item[4][0]
            if ':' not in ip and not ip.startswith('127.') and ip not in ips:
                ips.append(ip)
    except Exception:
        pass

    if not ips:
        ips.append('127.0.0.1')
    return ips

def get_local_ip():
    ips = get_local_ips()
    return ips[0]

def get_mac_address():
    """Generates/retrieves MAC address for AirPlay device identification."""
    import uuid
    mac_num = uuid.getnode()
    mac_hex = f"{mac_num:012x}"
    formatted_mac = ":".join(mac_hex[i:i+2] for i in range(0, 12, 2))
    return formatted_mac.upper()

class AirPlaymDNSService:
    def __init__(self, device_name="WinAirPlay-Receiver", port=7000, raop_port=5000):
        self.device_name = device_name
        self.port = port
        self.raop_port = raop_port
        self.aiozeroconf = None
        self.airplay_info = None
        self.raop_info = None
        self.ips = get_local_ips()
        self.mac = get_mac_address()

    async def start(self):
        """Register AirPlay mDNS services asynchronously across all network interfaces."""
        self.aiozeroconf = AsyncZeroconf(interfaces=self.ips)
        ip_bytes_list = [socket.inet_aton(ip) for ip in self.ips]


        
        # AirPlay (_airplay._tcp.local.) TXT records
        airplay_properties = {
            b'deviceid': self.mac.encode('utf-8'),
            b'features': b'0x5A7FFFF7,0x1E',  # Screen Mirroring + Video + Audio support
            b'flags': b'0x4',
            b'model': b'AppleTV5,3',
            b'pk': b'b07727a3c30a844919597793e7d5d28e74ba0156d68b92b6eb2d603a111a91e5',
            b'srcvers': b'220.68',
            b'vv': b'2',
        }

        self.airplay_info = ServiceInfo(
            "_airplay._tcp.local.",
            f"{self.device_name}._airplay._tcp.local.",
            addresses=ip_bytes_list,
            port=self.port,
            properties=airplay_properties,
            server=f"{self.device_name}.local."
        )

        # RAOP (_raop._tcp.local.) TXT records for audio streaming
        raop_name = f"{self.mac.replace(':', '')}@{self.device_name}"
        raop_properties = {
            b'ch': b'2',
            b'cn': b'0,1,2,3',
            b'et': b'0,3,5',
            b'md': b'0,1,2',
            b'media': b'char,video',
            b'pw': b'false',
            b'sr': b'44100',
            b'ss': b'16',
            b'stat': b'0',
            b'tp': b'UDP',
            b'vn': b'65537',
            b'vs': b'220.68',
        }

        self.raop_info = ServiceInfo(
            "_raop._tcp.local.",
            f"{raop_name}._raop._tcp.local.",
            addresses=ip_bytes_list,
            port=self.raop_port,
            properties=raop_properties,
            server=f"{self.device_name}.local."
        )

        logger.info(f"Registering AirPlay Service '{self.device_name}' on IPs: {self.ips} Ports: {self.port}/{self.raop_port} (MAC: {self.mac})")
        await self.aiozeroconf.async_register_service(self.airplay_info)
        await self.aiozeroconf.async_register_service(self.raop_info)

    async def stop(self):
        """Unregister mDNS services asynchronously."""
        if self.aiozeroconf:
            logger.info("Unregistering AirPlay mDNS services...")
            if self.airplay_info:
                await self.aiozeroconf.async_unregister_service(self.airplay_info)
            if self.raop_info:
                await self.aiozeroconf.async_unregister_service(self.raop_info)
            await self.aiozeroconf.async_close()
            self.aiozeroconf = None

if __name__ == "__main__":
    async def run_standalone():
        service = AirPlaymDNSService()
        await service.start()
        print("Broadcasting AirPlay receiver service. Press Ctrl+C to stop.")
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            await service.stop()

    try:
        asyncio.run(run_standalone())
    except KeyboardInterrupt:
        pass
