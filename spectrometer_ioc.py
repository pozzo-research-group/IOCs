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
        value=1.01,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="Reading Wavelength",
    )

    intensity = pvproperty(
        value=1.01,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="Reading instesity",
    )

    wavelength = pvproperty(
            value=1.01,
            dtype=float,
            units="nm",
            #precision=1,
            read_only=False,
            doc="Reading Wavelength",
        )

    dark_intensity = pvproperty(
        value=1.01,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="dark instesity",
    )

    dark_wavelength = pvproperty(
        value=1.01,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="dark instesity",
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

    def __init__(self, prefix, ip, *args, **kwargs):
        super().__init__(prefix=prefix, *args, **kwargs)
        
        self.spectrometer = 0

        try:
            spectrometer = Spectrometer(
                ip = ip
            )
            self.spectrometer = spectrometer
            logger.info(f"Connected to {self.spectrometer.device.get_serial_number()} at {ip}")

        except Exception as e:
            logger.error(f'Failed to initialize Spectrometer')
            self.spectrometer = None

    @trigger_dark.putter
    async def trigger_dark(self, instance, value):
        if value == 1:
            self.dark_intensity.value, self.dark_wavelength.value = Spectrometer.get_dark_spectra()

        value = 0
        instance._value = value
        instance.changed()
        logging.INFO('Dark Spectra taken and recorded')
    

    @trigger_spectra.putter
    async def trigger_spectra(self, instance, value):
        if value == 1:
            self.dark_intensity.value, self.dark_wavelength.value = Spectrometer.get_dark_spectra()

        value = 0
        instance._value = value
        instance.changed()
        logging.INFO('Spectra taken and recorded')

    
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

    ioc_options, run_options = ioc_arg_parser(argv=caproto_args, default_prefix='Spec: ',
                                              desc='Spectrometer IOC')
    

    ioc = SpecGroup(prefix=ioc_options['prefix'], ip=args.ip)

    run(ioc.pvdb, **run_options)



