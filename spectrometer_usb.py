import seabreeze
seabreeze.use("pyseabreeze")

from seabreeze.spectrometers import Spectrometer

import logging

logging.basicConfig(filename='spectrometer_usb.log',
                             filemode='a',
                             format='%(asctime)s - %(name)s - %(levelname)s\
                                - %(message)s',
                             level=logging.INFO)

logger = logging.getLogger(name='SpectrometerUSBLog')

class Spectrometer_usb:

    def __init__(self, serial_number='USB2G50122'):

        self.spec_usb = Spectrometer.from_serial_number(serial_number)


    def set_integration_time(self, int_time):
        
        self.spec_usb.integration_time_micros(int_time)

    
    def get_spectra(self):

        spectra = self.spec_usb.spectrum()

        wavelength = spectra[0]
        intensity = spectra[1]

        return wavelength, intensity

