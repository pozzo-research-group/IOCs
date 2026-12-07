import asyncio
import datetime
import logging
import threading
import numpy as np
from caproto import ChannelType
from caproto.server import (
    PVGroup,
    pvproperty,
    ioc_arg_parser,
    run,
)
from ocean_hdx import OceanHDX

logger = logging.getLogger("caproto.ocean_hdx")

MAX_PIXELS = 2068


class OceanHDXIOC(PVGroup):
    """
    EPICS Caproto IOC for the Ocean Insight HDX Spectrometer (Single-Shot Mode).
    """

    serial = pvproperty(
        value="Unknown",
        dtype=ChannelType.STRING,
        read_only=True,
        doc="Spectrometer USB serial number",
    )

    status = pvproperty(
        value="Disconnected",
        dtype=ChannelType.STRING,
        read_only=True,
        doc="Current acquisition or error status",
    )

    timestamp = pvproperty(
        value="Never",
        dtype=ChannelType.STRING,
        read_only=True,
        doc="ISO timestamp when the last single-shot spectrum was acquired",
    )

    scan_count = pvproperty(
        value=0,
        dtype=int,
        read_only=True,
        doc="Incrementing counter for every completed spectrum acquisition",
    )

    integration_time = pvproperty(
        value=50.0,
        dtype=float,
        units="ms",
        precision=2,
        lower_ctrl_limit=0.01,
        upper_ctrl_limit=10000.0,
        doc="Integration time in milliseconds",
    )

    acquire = pvproperty(
        value=0,
        enum_strings=["Stop", "Acquire"],
        dtype=ChannelType.ENUM,
        doc="Continuous mode (0=Stop [default], 1=Acquire)",
    )

    single_shot = pvproperty(
        value=0,
        dtype=int,
        doc="Write 1 to trigger a single sample spectrum acquisition",
    )

    acquire_bg = pvproperty(
        value=0,
        dtype=int,
        doc="Write 1 to trigger a single background spectrum acquisition",
    )

    spectrum = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.int32),
        dtype=ChannelType.LONG,
        max_length=MAX_PIXELS,
        read_only=True,
        units="counts",
        doc="Raw pixel intensity spectrum",
    )

    wavelengths = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.float64),
        dtype=ChannelType.DOUBLE,
        max_length=MAX_PIXELS,
        read_only=True,
        units="nm",
        precision=3,
        doc="Calibrated pixel wavelength axis for sample spectrum",
    )

    bg_spectrum = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.int32),
        dtype=ChannelType.LONG,
        max_length=MAX_PIXELS,
        read_only=True,
        units="counts",
        doc="Stored background pixel intensity spectrum",
    )

    bg_wavelengths = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.float64),
        dtype=ChannelType.DOUBLE,
        max_length=MAX_PIXELS,
        read_only=True,
        units="nm",
        precision=3,
        doc="Calibrated pixel wavelength axis for background spectrum",
    )

    net_spectrum = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.int32),
        dtype=ChannelType.LONG,
        max_length=MAX_PIXELS,
        read_only=True,
        units="counts",
        doc="Background-subtracted spectrum (spectrum - bg_spectrum)",
    )

    max_counts = pvproperty(
        value=0,
        dtype=int,
        read_only=True,
        units="counts",
        doc="Peak intensity count in the current sample spectrum",
    )

    def __init__(self, *args, serial_number: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._serial_number = serial_number
        self.spec: OceanHDX | None = None
        self._usb_lock = threading.Lock()
        self._acquiring = False

    def _connect_and_init(self) -> tuple[str, np.ndarray]:
        with self._usb_lock:
            self.spec = OceanHDX(serial_number=self._serial_number)
            init_micros = int(self.integration_time.value * 1000)
            self.spec.set_integration_time_micros(init_micros)
            self.spec.flush_buffer()
            wl = self.spec.get_wavelengths(num_pixels=MAX_PIXELS).copy()
            return str(self.spec.serial), wl

    def _set_integration_blocking(self, ms: float) -> None:
        with self._usb_lock:
            if self.spec is not None:
                self.spec.set_integration_time_micros(int(ms * 1000))
                self.spec.flush_buffer()

    def _acquire_blocking(self, flush: bool = True) -> np.ndarray | None:
        with self._usb_lock:
            if self.spec is not None:
                if flush:
                    self.spec.flush_buffer()
                return self.spec.get_intensities().astype(np.int32).copy()
            return None

    def _close_blocking(self) -> None:
        with self._usb_lock:
            if self.spec is not None:
                self.spec.close()
                self.spec = None

    @staticmethod
    def _now_str() -> str:
        return datetime.datetime.now().isoformat(sep=" ", timespec="milliseconds")

    async def _push_sample_spectrum(self, counts: np.ndarray) -> None:
        await self.spectrum.write(counts)
        bg = np.asarray(self.bg_spectrum.value, dtype=np.int32)
        if len(bg) == len(counts):
            await self.net_spectrum.write((counts - bg).astype(np.int32))
        await self.max_counts.write(int(counts.max()))
        await self.timestamp.write(self._now_str())
        await self.scan_count.write(self.scan_count.value + 1)

    async def _push_bg_spectrum(self, counts: np.ndarray) -> None:
        await self.bg_spectrum.write(counts)
        wl = np.asarray(self.wavelengths.value, dtype=np.float64).copy()
        await self.bg_wavelengths.write(wl)
        sample = np.asarray(self.spectrum.value, dtype=np.int32)
        if len(sample) == len(counts):
            await self.net_spectrum.write((sample - counts).astype(np.int32))
        await self.timestamp.write(self._now_str())
        await self.scan_count.write(self.scan_count.value + 1)

    @acquire.startup
    async def acquire(self, instance, async_lib):
        try:
            serial_str, wl = await asyncio.to_thread(self._connect_and_init)
            await self.serial.write(serial_str)
            await self.wavelengths.write(wl)
            await self.bg_wavelengths.write(wl.copy())
            await self.status.write("Idle")
            logger.info("Connected to Ocean HDX (Serial: %s) in single-shot mode", serial_str)
        except Exception as exc:
            logger.error("Failed to initialize Ocean HDX: %s", exc)
            await self.status.write(f"Init Error: {exc}"[:39])
            return

        while True:
            if self._acquiring:
                try:
                    counts = await asyncio.to_thread(self._acquire_blocking, False)
                    if counts is not None:
                        await self._push_sample_spectrum(counts)
                        if self.status.value != "Acquiring":
                            await self.status.write("Acquiring")
                except Exception as exc:
                    logger.error("Acquisition error: %s", exc)
                    await self.status.write(f"Read Error: {exc}"[:39])
                    await asyncio.sleep(0.5)
                await asyncio.sleep(0.01)
            else:
                await asyncio.sleep(0.05)

    @acquire.putter
    async def acquire(self, instance, value):
        is_acquiring = value in (1, "Acquire")
        self._acquiring = is_acquiring
        await self.status.write("Acquiring" if is_acquiring else "Idle")
        return value

    @integration_time.putter
    async def integration_time(self, instance, value):
        try:
            await asyncio.to_thread(self._set_integration_blocking, value)
        except Exception as exc:
            logger.error("Failed to set integration time: %s", exc)
            await self.status.write(f"Set Error: {exc}"[:39])
        return value

    @single_shot.putter
    async def single_shot(self, instance, value):
        if value == 1 and not self._acquiring:
            try:
                await self.status.write("Acquiring Single")
                counts = await asyncio.to_thread(self._acquire_blocking, True)
                if counts is not None:
                    await self._push_sample_spectrum(counts)
                await self.status.write("Idle")
            except Exception as exc:
                logger.error("Single-shot error: %s", exc)
                await self.status.write(f"Read Error: {exc}"[:39])
        return 0

    @acquire_bg.putter
    async def acquire_bg(self, instance, value):
        if value == 1 and not self._acquiring:
            try:
                await self.status.write("Acquiring BG")
                counts = await asyncio.to_thread(self._acquire_blocking, True)
                if counts is not None:
                    await self._push_bg_spectrum(counts)
                await self.status.write("Idle")
            except Exception as exc:
                logger.error("Background acquisition error: %s", exc)
                await self.status.write(f"BG Error: {exc}"[:39])
        return 0

    @acquire.shutdown
    async def acquire(self, instance, async_lib):
        self._acquiring = False
        await asyncio.to_thread(self._close_blocking)
        logger.info("Ocean HDX USB interface closed.")


if __name__ == "__main__":
    ioc_options, run_options = ioc_arg_parser(
        default_prefix="HDX:",
        desc="Caproto IOC for Ocean Insight HDX Spectrometer",
    )
    ioc = OceanHDXIOC(**ioc_options)
    run(ioc.pvdb, **run_options)