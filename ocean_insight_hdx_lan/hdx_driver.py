import socket
import struct
import numpy as np

DEFAULT_HOST = "192.168.0.5"
DEFAULT_PORT = 57357

# Exact wire constants from tcpdump (little-endian struct values)
HEADER_MAGIC = 0xC0C1       # Wire bytes: c1 c0
FOOTER_MAGIC = 0xC2C3C4C5   # Wire bytes: c5 c4 c3 c2
PROTOCOL_VERSION = 0x0000   # Wire bytes: 00 00

# OBP Message Types (HDX Ethernet)

# OBP Message Types (HDX Ethernet)
MSG_GET_WAVELENGTH_COEFF_COUNT = 0x00180100
MSG_GET_WAVELENGTH_COEFF = 0x00180101
MSG_GET_INTEGRATION_TIME = 0x00110000
MSG_SET_INTEGRATION_TIME = 0x00110010
MSG_GET_SPECTRUM_WITH_META = 0x00100980



def build_obp_packet(
    msg_type: int,
    payload: bytes = b"",
    immediate: int = 0,
    flags: int = 0x0000,
) -> bytes:
    """Construct an exact 44-byte header + payload + 20-byte footer OBP packet."""
    err = 0
    payload_len = len(payload)
    imm_bytes = payload[:16].ljust(16, b"\x00") if immediate else b"\x00" * 16
    imm_len = len(payload) if immediate else 0
    rem_bytes = 20 if immediate else (payload_len + 20)

    header = struct.pack(
        "<HHHHII6sBB16sI",
        HEADER_MAGIC,
        PROTOCOL_VERSION,
        flags,
        err,
        msg_type,
        0,
        b"\x00" * 6,
        0,          # Checksum type: none
        imm_len,
        imm_bytes,
        rem_bytes,
    )
    body = b"" if immediate else payload
    footer = struct.pack("<16sI", b"\x00" * 16, FOOTER_MAGIC)
    return header + body + footer


class OceanHDXEthernetDriver:
    def __init__(self, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, timeout: float = 2.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock = None
        self.connect()
        self.wavelengths = self._read_wavelengths()
        self.n_pixels = len(self.wavelengths)

    def connect(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.flush_buffer()

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def flush_buffer(self):
        """Drain any stale bytes sitting in the TCP receive buffer."""
        self.sock.settimeout(0.02)
        while True:
            try:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
            except (socket.timeout, BlockingIOError):
                break
        self.sock.settimeout(self.timeout)

    def _recv_exact(self, n_bytes: int) -> bytes:
        buf = bytearray()
        while len(buf) < n_bytes:
            chunk = self.sock.recv(n_bytes - len(buf))
            if not chunk:
                raise ConnectionError("TCP connection closed by Ocean HDX.")
            buf.extend(chunk)
        return bytes(buf)

    def _transact(self, packet: bytes) -> bytes:
        self.flush_buffer()
        self.sock.sendall(packet)

        # Read 44-byte OBP header
        header = self._recv_exact(44)
        start_bytes, _, _, err_num, _, _, _, _, imm_len, imm_data, bytes_rem = struct.unpack(
            "<HHHHII6sBB16sI", header
        )
        if start_bytes != HEADER_MAGIC:
            raise IOError(f"Invalid OBP header magic: {hex(start_bytes)}")
        if err_num != 0:
            raise IOError(f"OBP device returned error code: {err_num}")

        # Read remaining payload + 20-byte footer
        data = self._recv_exact(bytes_rem)
        if imm_len > 0:
            return imm_data[:imm_len]
        return data[:-20]

    def set_integration_time_us(self, us: int):
        pkt = build_obp_packet(
            MSG_SET_INTEGRATION_TIME,
            struct.pack("<I", int(us)),
            immediate=1,
            flags=0x0004,  # Request ACK
        )
        self._transact(pkt)

    def get_integration_time_us(self) -> int:
        raw = self._transact(build_obp_packet(MSG_GET_INTEGRATION_TIME))
        return struct.unpack("<I", raw[:4])[0]


    def _read_wavelengths(self) -> np.ndarray:
        """Read polynomial wavelength calibration coefficients from HDX."""
        raw_count = self._transact(build_obp_packet(MSG_GET_WAVELENGTH_COEFF_COUNT))
        n_coeffs = struct.unpack("<B", raw_count[:1])[0]

        coeffs = []
        for i in range(n_coeffs):
            pkt = build_obp_packet(
                MSG_GET_WAVELENGTH_COEFF, struct.pack("<B", i), immediate=1
            )
            raw = self._transact(pkt)
            coeffs.append(struct.unpack("<f", raw[:4])[0])

        pixels = np.arange(2068, dtype=np.float64)
        wavelengths = np.zeros_like(pixels)
        for power, c in enumerate(coeffs):
            wavelengths += c * (pixels ** power)
        return wavelengths

    def acquire_spectrum(self) -> np.ndarray:
        """Send exact GET_SPECTRUM_WITH_META request and parse 2068 uint16 pixels."""
        pkt = build_obp_packet(
            MSG_GET_SPECTRUM_WITH_META, struct.pack("<I", 1), immediate=1
        )
        raw = self._transact(pkt)
        # Skip 64-byte metadata + 4-byte padding so we get exact 2068 uint16 pixels (4136 bytes)
        spec_bytes = raw[68 : 68 + 4136]
        return np.frombuffer(spec_bytes, dtype=np.uint16).astype(np.float64).copy()
