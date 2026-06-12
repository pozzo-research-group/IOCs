#!/usr/bin/env python3
import logging
from spectrometer import Spectrometer
from caproto.server import (
    pvproperty,
    PVGroup,
    ioc_arg_parser,
    run,
    SubGroup,
    template_arg_parser,
)
import asyncio
import argparse
from typing import Optional
# from caproto.server.autosave import AutosaveHelper, RotatingFileManager, autosaved
import pathlib
import numpy as np

logging.basicConfig(filename='spectrometer_ioc.log',
                             filemode='a',
                             format='%(asctime)s - %(name)s - %(levelname)s\
                                - %(message)s',
                             level=logging.INFO)

logger = logging.getLogger(name='IOClog')


class SpecGroup(PVGroup):
    "group of PVs for a Spectrometer, controlled via ethernet"

    
    integration_time = pvproperty(
        value=6,
        dtype=int,
        units="ms",
        #precision=1,
        read_only=False,
        doc="Setting Integration time",
    )

    read_integration_time = pvproperty(
        value=6,
        dtype=int,
        units="ms",
        #precision=1,
        read_only=False,
        doc="Reading Integration time",
    )

    scans_average = pvproperty(
        value=5,
        dtype=int,
        units="ms",
        #precision=1,
        read_only=False,
        doc="Reading Integration time",
    )

    scans_average_read = pvproperty(
        value=5,
        dtype=int,
        units="ms",
        #precision=1,
        read_only=False,
        doc="Reading Integration time",
    )

    wavelength = pvproperty(
        value=[0]*2048,
        #dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        max_length=2048,
        doc="Reading Wavelength",
    )

    intensity = pvproperty(
        value=[0]*2048,
        #dtype=float,
        units="counts",
        #precision=1,
        read_only=False,
        max_length=2048,
        doc="Reading instesity",
    )

    dark_intensity = pvproperty(
        value=[0]*2048,
        dtype=float,
        units="counts",
        #precision=1,
        read_only=False,
        doc="dark intensity",
    )

    dark_wavelength = pvproperty(
        value=[0]*2048,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="dark wavelength",
    )

    bg_intensity = pvproperty(
        value=[0]*2048,
        dtype=float,
        units="counts",
        #precision=1,
        read_only=False,
        doc="Background intensity",
    )

    bg_wavelength = pvproperty(
        value=[0]*2048,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="Background wavelength",
    )

    trigger_dark = pvproperty(
        value=0,
        dtype=int,
        read_only=False, 
        doc="Trigger for dark Intensity",
    )

    trigger_spectra = pvproperty(
        value=0,
        dtype=int,
        read_only=False,
        doc="Trigger to take Spectra",
    )

    trigger_bg = pvproperty(
        value=0,
        dtype=int,
        read_only=False,
        doc="Trigger to take background",
    )

    absorbance = pvproperty(
        value=[0]*2048,
        dtype=float,
        units="a.u",
        #precision=1,
        read_only=False,
        doc="Absorbance Value",
    )

    absorbance_wavelength = pvproperty(
        value=[0]*2048,
        dtype=float,
        units="a.u",
        #precision=1,
        read_only=False,
        doc="Wavelength for absorbance",
    )

    def __init__(self, prefix, ip, *args, **kwargs):
        super().__init__(prefix=prefix, *args, **kwargs)
        
        self.spectrometer = 0

        try:
            spectrometer = Spectrometer(
                ip = ip,
                mode = 'Ethernet'
            )
            self.spectrometer = spectrometer
            logger.info(f"Connected to {self.spectrometer.device.get_serial_number()} at {ip}")

        except Exception as e:
            logger.error(f'Failed to initialize Spectrometer')
            self.spectrometer = None


    @trigger_dark.putter
    async def trigger_dark(self, instance, value):
        if value == 1:
            dark_spectra = self.spectrometer.get_dark_spectra()

        await self.dark_intensity.write(dark_spectra[1])
        await self.dark_wavelength.write(dark_spectra[0])

        value = 0
        #instance._value = value
        await instance.write(value)
        logger.info('Dark Spectra taken and recorded')


    @trigger_spectra.putter
    async def trigger_spectra(self, instance, value):
        if value == 1:
            self.spectrum = self.spectrometer.get_spectra()
        
        await self.intensity.write(self.spectrum[1])
        await self.wavelength.write(self.spectrum[0])

        absorbance_intensity = np.divide(np.subtract(self.spectrum[1], self.dark_intensity.value),
                                         np.subtract(self.bg_intensity.value, self.dark_intensity.value))
        
        absorbance_intensity = np.multiply(np.log10(absorbance_intensity), -1)
        absorbance_intensity = np.nan_to_num(absorbance_intensity)
        #print(absorbance_intensity)

        await self.absorbance.write(absorbance_intensity)
        await self.absorbance_wavelength.write(self.spectrum[0])
        #print(self.spectrum)
        value = 0
        # instance._value = value
        await instance.write(value)
        logger.info('Spectra and Absorbance taken and recorded')

    @trigger_bg.putter
    async def trigger_bg(self, instance, value):
        if value == 1:
            self.spectrum = self.spectrometer.get_spectra()
        
        await self.bg_intensity.write(self.spectrum[1])
        await self.bg_wavelength.write(self.spectrum[0])
        #print(self.spectrum)

        value = 0
        # instance._value = value
        await instance.write(value)
        logger.info('Spectra taken and recorded')

    @integration_time.putter
    async def integration_time(self, instance, value):
        int_time = value
        time = self.spectrometer.set_integration_time(int_time)
        # instance._value = int_time
        await instance.write(int_time)
        logger.info(f'Integration time changed to {int_time}')


    @read_integration_time.scan(30)
    async def read_integration_time(self, instance, async_lib):

        int_time = self.spectrometer.scan_integration_time()
        # instance._value = int_time
        await instance.write(int_time)
        logger.info(f'Integration time is set to {int_time}')

    @scans_average.putter
    async def scans_average(self, instance, value):
        scan_number = value
        average = self.spectrometer.set_scans_average(int(scan_number))
        # instance._value = int_time
        await instance.write(scan_number)
        logger.info(f'Integration time changed to {scan_number}')


    @scans_average_read.scan(30)
    async def scans_average_read(self, instance, async_lib):

        scans_average = self.spectrometer.get_scans_average()
        # instance._value = int_time
        await instance.write(scans_average)
        logger.info(f'Integration time is set to {scans_average}')


    
def parse_arguments():
    
    parser = argparse.ArgumentParser(description="Arguments for Spectrometer IOC")

    parser.add_argument(
        "--ip", 
        help="Hostname or IP of the spectrometer", 
        required=False, 
        default='192.168.0.5',
        type=str,
    )

    # print(parser.parse_known_args())
    
    args, remaining_args = parser.parse_known_args()

    return args, remaining_args


if __name__ == "__main__":
    """ Primary command-line entry point """
   
    args, caproto_args = parse_arguments()

    ioc_options, run_options = ioc_arg_parser(argv=caproto_args, default_prefix='Spec:',
                                              desc='Spectrometer IOC')

    ioc = SpecGroup(prefix=ioc_options['prefix'], ip=args.ip)

    run(ioc.pvdb, **run_options)



