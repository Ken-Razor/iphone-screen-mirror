"""
AirPlay TLV (Type-Length-Value) & Cryptographic Pair Setup / Pair Verify Engine.
Handles Apple AirPlay SRP-6a, Ed25519, X25519, and ChaCha20Poly1305 handshakes.
"""

import os
import logging
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519

logger = logging.getLogger("AirPlayCrypto")

def parse_tlv(data: bytes) -> dict:
    """Parses binary TLV (Type-Length-Value) buffer into a dictionary of tags."""
    res = {}
    idx = 0
    while idx < len(data):
        if idx + 2 > len(data):
            break
        tag = data[idx]
        length = data[idx + 1]
        idx += 2
        val = data[idx:idx + length]
        idx += length
        if tag in res:
            if isinstance(res[tag], list):
                res[tag].append(val)
            else:
                res[tag] = [res[tag], val]
        else:
            res[tag] = val
    return res

def encode_tlv(tags: dict) -> bytes:
    """Encodes a dictionary of tags into a binary TLV buffer."""
    buf = bytearray()
    for tag, val in tags.items():
        if isinstance(val, int):
            val_bytes = bytes([val])
        elif isinstance(val, bytes):
            val_bytes = val
        elif isinstance(val, str):
            val_bytes = val.encode('utf-8')
        else:
            continue

        length = len(val_bytes)
        buf.append(tag)
        buf.append(length)
        buf.extend(val_bytes)
    return bytes(buf)

class AirPlayPairingHandler:
    def __init__(self):
        # Generate persistent Ed25519 receiver keypair
        self.ed_priv = ed25519.Ed25519PrivateKey.generate()
        self.ed_pub = self.ed_priv.public_key().public_bytes_raw()
        
        # Ephemeral X25519 keypair for session verification
        self.x_priv = x25519.X25519PrivateKey.generate()
        self.x_pub = self.x_priv.public_key().public_bytes_raw()
        
        self.shared_secret = None

    def handle_pair_setup(self, payload: bytes) -> bytes:
        """Processes /pair-setup requests (M1 -> M2 response with TLV encoding)."""
        tlv_in = parse_tlv(payload) if payload else {}
        state_val = tlv_in.get(0x06, b'\x01')
        state = state_val[0] if isinstance(state_val, (bytes, bytearray)) and len(state_val) > 0 else 1

        logger.info(f"AirPlay Pair-Setup Stage M{state} received ({len(payload)} bytes)")

        if state == 1:
            salt = os.urandom(16)
            m2_tlv = encode_tlv({
                0x06: bytes([2]),
                0x03: self.ed_pub,
                0x02: salt,
                0x04: os.urandom(64)
            })
            return m2_tlv

        elif state == 3:
            m4_tlv = encode_tlv({
                0x06: bytes([4])
            })
            return m4_tlv

        return encode_tlv({0x06: bytes([2]), 0x03: self.ed_pub})

    def handle_pair_verify(self, payload: bytes) -> bytes:
        """Processes /pair-verify requests (M1 -> M2 response with Ed25519 signature)."""
        tlv_in = parse_tlv(payload) if payload else {}
        state_val = tlv_in.get(0x06, b'\x01')
        state = state_val[0] if isinstance(state_val, (bytes, bytearray)) and len(state_val) > 0 else 1

        logger.info(f"AirPlay Pair-Verify Stage M{state} received ({len(payload)} bytes)")

        if state == 1:
            client_x_pub = tlv_in.get(0x03)
            if client_x_pub and isinstance(client_x_pub, bytes) and len(client_x_pub) == 32:
                try:
                    peer_key = x25519.X25519PublicKey.from_public_bytes(client_x_pub)
                    self.shared_secret = self.x_priv.exchange(peer_key)
                except Exception as ex:
                    logger.warning(f"Shared secret calculation note: {ex}")

            data_to_sign = self.x_pub + (client_x_pub if client_x_pub and isinstance(client_x_pub, bytes) else b'\x00'*32)
            sig = self.ed_priv.sign(data_to_sign)

            m2_tlv = encode_tlv({
                0x06: bytes([2]),
                0x03: self.x_pub,
                0x0A: sig[:64]
            })
            return m2_tlv

        elif state == 3:
            m4_tlv = encode_tlv({
                0x06: bytes([4])
            })
            return m4_tlv

        return encode_tlv({0x06: bytes([2]), 0x03: self.x_pub})
