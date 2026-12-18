#!/usr/bin/env python3
import argparse
import logging
import numpy as np
import sys
from caproto.server import (
    PVGroup,
    ioc_arg_parser,
    pvproperty,
    run,
)

from hdx_driver import OceanHDXEthernetDriver, DEFAULT_PORT

logging.basicConfig(
    filename="spectrometer_ioc.log",
    filemode="a",
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(name="IOClog")

N_PIXELS = 2068


class SpecGroup(PVGroup):
    """Group of PVs for an Ocean Insight HDX Spectrometer, controlled via Ethernet (OBP/TCP)."""

    integration_time = pvproperty(
        value=6,
        dtype=int,
        units="ms",
        read_only=False,
        doc="Setting Integration time (ms)",
    )

    read_integration_time = pvproperty(
        value=6,
        dtype=int,
        units="ms",
        read_only=False,
        doc="Reading Integration time (ms)",
    )

    scans_average = pvproperty(
        value=5,
        dtype=int,
        read_only=False,
        doc="Setting scans to average",
    )

    scans_average_read = pvproperty(
        value=5,
        dtype=int,
        read_only=False,
        doc="Reading scans to average",
    )

    wavelength = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="nm",
        read_only=False,
        max_length=N_PIXELS,
        doc="Reading Wavelength",
    )

    intensity = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="counts",
        read_only=False,
        max_length=N_PIXELS,
        doc="Reading intensity",
    )

    dark_intensity = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="counts",
        read_only=False,
        max_length=N_PIXELS,
        doc="Dark intensity",
    )

    dark_wavelength = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="nm",
        read_only=False,
        max_length=N_PIXELS,
        doc="Dark wavelength",
    )

    bg_intensity = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="counts",
        read_only=False,
        max_length=N_PIXELS,
        doc="Background intensity",
    )

    bg_wavelength = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="nm",
        read_only=False,
        max_length=N_PIXELS,
        doc="Background wavelength",
    )

    trigger_dark = pvproperty(
        value=0,
        dtype=int,
        read_only=False,
        doc="Trigger for dark intensity (write 1 for single shot)",
    )

    trigger_spectra = pvproperty(
        value=0,
        dtype=int,
        read_only=False,
        doc="Trigger to take single spectrum",
    )

    trigger_bg = pvproperty(
        value=0,
        dtype=int,
        read_only=False,
        doc="Trigger to take background spectrum (write 1 for single shot)",
    )

    absorbance = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="a.u",
        read_only=False,
        max_length=N_PIXELS,
        doc="Absorbance value",
    )

    absorbance_wavelength = pvproperty(
        value=[0.0] * N_PIXELS,
        dtype=float,
        units="nm",
        read_only=False,
        max_length=N_PIXELS,
        doc="Wavelength for absorbance",
    )

    def __init__(self, prefix, ip, port=DEFAULT_PORT, *args, **kwargs):
        super().__init__(prefix=prefix, *args, **kwargs)
        self.driver = None
        self._scans_to_average = 5
        self._integration_time_ms = 6

        try:
            self.driver = OceanHDXEthernetDriver(host=ip, port=port)
            # Apply default integration time on startup (ms -> us)
            self.driver.set_integration_time_us(self._integration_time_ms * 1000)
            logger.info(f"Connected to Ocean HDX at {ip}:{port} ({self.driver.n_pixels} pixels)")
        except Exception as e:
            logger.error(f"Failed to initialize Ocean HDX at {ip}:{port}: {e}")
            self.driver = None

    def _acquire_averaged_spectrum(self):
        """Acquire a single spectrum, software-averaging `scans_to_average` frames."""
        if self.driver is None:
            raise RuntimeError("Ocean HDX driver is not connected.")

        n_avg = max(1, int(self._scans_to_average))
        frames = [self.driver.acquire_spectrum().copy() for _ in range(n_avg)]
        avg_intensity = np.mean(frames, axis=0)
        wl = self.driver.wavelengths.copy()
        return wl, avg_intensity

    @trigger_dark.putter
    async def trigger_dark(self, instance, value):
        if int(value) != 1:
            return 0

        wl, dark_spec = self._acquire_averaged_spectrum()
        await self.dark_intensity.write(dark_spec)
        await self.dark_wavelength.write(wl)
        logger.info("Dark spectrum taken and recorded")
        return 0

    @trigger_bg.putter
    async def trigger_bg(self, instance, value):
        if int(value) != 1:
            return 0

        wl, bg_spec = self._acquire_averaged_spectrum()
        await self.bg_intensity.write(bg_spec)
        await self.bg_wavelength.write(wl)
        logger.info("Background spectrum taken and recorded")
        return 0

    @trigger_spectra.putter
    async def trigger_spectra(self, instance, value):
        if int(value) != 1:
            return 0

        wl, spec = self._acquire_averaged_spectrum()
        await self.intensity.write(spec)
        await self.wavelength.write(wl)

        dark = np.asarray(self.dark_intensity.value, dtype=float)
        bg = np.asarray(self.bg_intensity.value, dtype=float)

        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.divide(spec - dark, bg - dark)
            absorbance_intensity = -np.log10(ratio)
        absorbance_intensity = np.nan_to_num(
            absorbance_intensity, nan=0.0, posinf=0.0, neginf=0.0
        )

        await self.absorbance.write(absorbance_intensity)
        await self.absorbance_wavelength.write(wl)
        logger.info("Spectrum and absorbance taken and recorded")
        return 0

    @integration_time.putter
    async def integration_time(self, instance, value):
        int_time_ms = max(1, int(value))
        if self.driver is not None:
            self.driver.set_integration_time_us(int_time_ms * 1000)
        self._integration_time_ms = int_time_ms
        await self.read_integration_time.write(int_time_ms)
        logger.info(f"Integration time changed to {int_time_ms} ms")
        return int_time_ms

    @read_integration_time.scan(30)
    async def read_integration_time(self, instance, async_lib):
        await instance.write(self._integration_time_ms)
        logger.info(f"Integration time is set to {self._integration_time_ms} ms")

    @scans_average.putter
    async def scans_average(self, instance, value):
        scan_number = max(1, int(value))
        self._scans_to_average = scan_number
        await self.scans_average_read.write(scan_number)
        logger.info(f"Scans to average changed to {scan_number}")
        return scan_number

    @scans_average_read.scan(30)
    async def scans_average_read(self, instance, async_lib):
        await instance.write(self._scans_to_average)
        logger.info(f"Scans to average is set to {self._scans_to_average}")


def parse_arguments():
    parser = argparse.ArgumentParser(description="Arguments for Spectrometer IOC")
    parser.add_argument(
        "--ip",
        help="Hostname or IP of the spectrometer",
        required=False,
        default="192.168.0.5",
        type=str,
    )
    parser.add_argument(
        "--port",
        help="TCP port for Ocean Binary Protocol (default: 57357)",
        required=False,
        default=DEFAULT_PORT,
        type=int,
    )
    # Parse only our custom flags; everything else goes to caproto
    args, remaining_args = parser.parse_known_args(sys.argv[1:])
    return args, [sys.argv[0]] + remaining_args


if __name__ == "__main__":
    args, caproto_args = parse_arguments()

    ioc_options, run_options = ioc_arg_parser(
        argv=caproto_args,
        default_prefix="Spec:",
        desc="Spectrometer IOC",
    )

    ioc = SpecGroup(prefix=ioc_options["prefix"], ip=args.ip, port=args.port)
    run(ioc.pvdb, **run_options)
