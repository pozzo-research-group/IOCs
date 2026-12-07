import struct
import usb.core
import usb.util
import numpy as np


class OceanHDX:
    VID = 0x2457
    PID = 0x2003
    EP_OUT = 0x01
    EP_IN = 0x81

    # Verified OBP Constants for HDX firmware v1.18
    PROTO_VERSION            = 0x1100
    FLAG_DEFAULT             = 0x0000
    FLAG_NACK                = 0x0008

    # Verified OBP Message Types
    MSG_SET_INTEGRATION_TIME = 0x00110010
    MSG_GET_SPECTRUM         = 0x00101000
    MSG_GET_WL_COEFF_COUNT   = 0x00180100
    MSG_GET_WL_COEFF         = 0x00180101

    def __init__(self, serial_number: str | None = None):
        if serial_number:
            self.dev = usb.core.find(
                idVendor=self.VID,
                idProduct=self.PID,
                custom_match=lambda d: d.serial_number == serial_number,
            )
        else:
            self.dev = usb.core.find(idVendor=self.VID, idProduct=self.PID)

        if self.dev is None:
            raise RuntimeError("Ocean HDX (2457:2003) not found on USB bus.")

        if self.dev.is_kernel_driver_active(0):
            self.dev.detach_kernel_driver(0)

        self.dev.set_configuration()
        usb.util.claim_interface(self.dev, 0)

        self.flush_buffer()
        self.serial = self.dev.serial_number
        self._integration_ms = 20

    def flush_buffer(self) -> None:
        """Reads and discards any unread packets sitting in the USB bulk IN FIFO."""
        try:
            while True:
                self.dev.read(self.EP_IN, 512, timeout=20)
        except usb.core.USBTimeoutError:
            pass

    def _build_obp_packet(self, msg_type: int, immediate_data: bytes = b"") -> bytes:
        if len(immediate_data) > 16:
            raise ValueError("Immediate payload cannot exceed 16 bytes.")
        imm_len = len(immediate_data)
        imm_padded = immediate_data.ljust(16, b"\x00")
        bytes_remaining = 20  # 16-byte checksum + 4-byte footer

        header = struct.pack(
            "<2sHHHII6sBB16sI",
            b"\xc1\xc0",        # 1: Start bytes
            self.PROTO_VERSION, # 2: 0x1100
            self.FLAG_DEFAULT,  # 3: 0x0000
            0x0000,             # 4: Error number
            msg_type,           # 5: Message type
            0,                  # 6: Regarding
            b"\x00" * 6,        # 7: Reserved
            0,                  # 8: Checksum type (0 = none)
            imm_len,            # 9: Immediate data length
            imm_padded,         # 10: Immediate data (16 bytes)
            bytes_remaining,    # 11: Bytes remaining after header (20)
        )
        footer = b"\x00" * 16 + b"\xc5\xc4\xc3\xc2"
        return header + footer

    def _send_only(self, msg_type: int, immediate_data: bytes = b"", timeout_ms: int = 2000) -> None:
        """Sends a fire-and-forget setter command (no response frame returned)."""
        pkt = self._build_obp_packet(msg_type, immediate_data)
        self.dev.write(self.EP_OUT, pkt, timeout=timeout_ms)

    def _query(self, msg_type: int, immediate_data: bytes = b"", timeout_ms: int = 2000) -> bytes:
        """Sends a query command and reads the full multi-chunk OBP response frame."""
        pkt = self._build_obp_packet(msg_type, immediate_data)
        self.dev.write(self.EP_OUT, pkt, timeout=timeout_ms)

        raw = bytearray(self.dev.read(self.EP_IN, 512, timeout=timeout_ms))
        if len(raw) < 44 or raw[:2] != b"\xc1\xc0":
            raise IOError(f"Invalid OBP header received: {bytes(raw[:16]).hex()}")

        _, _, flags, err_num, resp_type, _, _, _, imm_len, imm_data, bytes_rem = struct.unpack(
            "<2sHHHII6sBB16sI", raw[:44]
        )
        if (flags & self.FLAG_NACK) or err_num != 0:
            raise IOError(f"HDX OBP error 0x{err_num:04x} (flags=0x{flags:04x}) for msg 0x{msg_type:08x}")

        total_expected = 44 + bytes_rem
        while len(raw) < total_expected:
            to_read = max(512, total_expected - len(raw))
            chunk = self.dev.read(self.EP_IN, to_read, timeout=timeout_ms)
            raw.extend(chunk)

        raw_bytes = bytes(raw[:total_expected])
        if raw_bytes[-4:] != b"\xc5\xc4\xc3\xc2":
            raise IOError(f"OBP footer mismatch: {raw_bytes[-4:].hex()}")

        if imm_len > 0:
            return imm_data[:imm_len]
        payload_len = bytes_rem - 20
        return raw_bytes[44 : 44 + payload_len]

    def set_integration_time_micros(self, micros: int) -> None:
        self._integration_ms = max(1, int(micros // 1000))
        payload = struct.pack("<I", int(micros))
        self._send_only(self.MSG_SET_INTEGRATION_TIME, immediate_data=payload)

    def get_wavelengths(self, num_pixels: int = 2068) -> np.ndarray:
        """Reads the 4 EEPROM wavelength polynomial coefficients and computes pixel wavelengths."""
        count_raw = self._query(self.MSG_GET_WL_COEFF_COUNT)
        n_coeffs = count_raw[0] if count_raw else 4
        coeffs = []
        for idx in range(n_coeffs):
            c_raw = self._query(self.MSG_GET_WL_COEFF, immediate_data=struct.pack("<B", idx))
            coeffs.append(struct.unpack("<f", c_raw[:4])[0])
        pixels = np.arange(num_pixels, dtype=np.float64)
        wl = np.zeros_like(pixels)
        for power, c in enumerate(coeffs):
            wl += c * (pixels ** power)
        return wl

    def get_intensities(self) -> np.ndarray:
        """Acquires one spectrum and returns a 1D uint16 NumPy array of pixel counts."""
        timeout = max(2000, self._integration_ms + 1500)
        raw_spec = self._query(self.MSG_GET_SPECTRUM, timeout_ms=timeout)
        return np.frombuffer(raw_spec, dtype="<u2")

    def close(self) -> None:
        if self.dev is not None:
            usb.util.release_interface(self.dev, 0)
            usb.util.dispose_resources(self.dev)
            self.dev = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()