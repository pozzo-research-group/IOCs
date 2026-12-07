import asyncio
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
    EPICS Caproto IOC for the Ocean Insight HDX Spectrometer.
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
        value=1,
        enum_strings=["Stop", "Acquire"],
        dtype=ChannelType.ENUM,
        doc="Start or stop continuous acquisition",
    )

    single_shot = pvproperty(
        value=0,
        dtype=int,
        doc="Write 1 to trigger a single spectrum acquisition when stopped",
    )

    spectrum = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.uint16),
        dtype=int,
        max_length=MAX_PIXELS,
        read_only=True,
        units="counts",
        doc="Raw pixel intensity spectrum",
    )

    wavelengths = pvproperty(
        value=np.zeros(MAX_PIXELS, dtype=np.float64),
        dtype=float,
        max_length=MAX_PIXELS,
        read_only=True,
        units="nm",
        precision=3,
        doc="Calibrated pixel wavelength axis",
    )

    max_counts = pvproperty(
        value=0,
        dtype=int,
        read_only=True,
        units="counts",
        doc="Peak intensity count in the current spectrum",
    )

    def __init__(self, *args, serial_number: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._serial_number = serial_number
        self.spec: OceanHDX | None = None
        self._usb_lock = threading.Lock()

    def _connect_and_init(self) -> tuple[str, np.ndarray, np.ndarray]:
        """Blocking hardware initialization executed in a worker thread."""
        with self._usb_lock:
            self.spec = OceanHDX(serial_number=self._serial_number)
            init_micros = int(self.integration_time.value * 1000)
            self.spec.set_integration_time_micros(init_micros)
            counts = self.spec.get_intensities()
            wl = self.spec.get_wavelengths(num_pixels=len(counts))
            return str(self.spec.serial), counts, wl

    def _set_integration_blocking(self, ms: float) -> None:
        with self._usb_lock:
            if self.spec is not None:
                self.spec.set_integration_time_micros(int(ms * 1000))

    def _acquire_blocking(self) -> np.ndarray | None:
        with self._usb_lock:
            if self.spec is not None:
                return self.spec.get_intensities()
            return None

    def _close_blocking(self) -> None:
        with self._usb_lock:
            if self.spec is not None:
                self.spec.close()
                self.spec = None

    async def _push_spectrum(self, counts: np.ndarray) -> None:
        await self.spectrum.write(counts.astype(int))
        await self.max_counts.write(int(counts.max()))

    @acquire.startup
    async def acquire(self, instance, async_lib):
        """Connects to the spectrometer on startup and runs the continuous acquisition loop."""
        try:
            serial_str, initial_counts, wl = await asyncio.to_thread(self._connect_and_init)
            await self.serial.write(serial_str)
            await self.wavelengths.write(wl)
            await self._push_spectrum(initial_counts)
            await self.status.write("Acquiring")
            logger.info("Connected to Ocean HDX (Serial: %s)", serial_str)
        except Exception as exc:
            logger.error("Failed to initialize Ocean HDX: %s", exc)
            await self.status.write(f"Init Error: {exc}"[:39])
            return

        while True:
            if self.acquire.value == "Acquire":
                try:
                    counts = await asyncio.to_thread(self._acquire_blocking)
                    if counts is not None:
                        await self._push_spectrum(counts)
                        if self.status.value != "Acquiring":
                            await self.status.write("Acquiring")
                except Exception as exc:
                    logger.error("Acquisition error: %s", exc)
                    await self.status.write(f"Read Error: {exc}"[:39])
                    await asyncio.sleep(0.5)
                await asyncio.sleep(0.005)
            else:
                await asyncio.sleep(0.05)

    @acquire.putter
    async def acquire(self, instance, value):
        if value == "Stop":
            await self.status.write("Idle")
        elif value == "Acquire":
            await self.status.write("Acquiring")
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
        if value == 1 and self.acquire.value == "Stop":
            try:
                await self.status.write("Acquiring Single")
                counts = await asyncio.to_thread(self._acquire_blocking)
                if counts is not None:
                    await self._push_spectrum(counts)
                await self.status.write("Idle")
            except Exception as exc:
                logger.error("Single-shot error: %s", exc)
                await self.status.write(f"Read Error: {exc}"[:39])
        return 0

    @acquire.shutdown
    async def acquire(self, instance, async_lib):
        await asyncio.to_thread(self._close_blocking)
        logger.info("Ocean HDX USB interface closed.")


if __name__ == "__main__":
    ioc_options, run_options = ioc_arg_parser(
        default_prefix="HDX:",
        desc="Caproto IOC for Ocean Insight HDX Spectrometer",
    )
    ioc = OceanHDXIOC(**ioc_options)
    run(ioc.pvdb, **run_options)