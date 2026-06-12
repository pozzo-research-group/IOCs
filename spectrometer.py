import oceandirect
import time
import numpy as np
from oceandirect.od_logger import od_logger
from oceandirect.OceanDirectAPI import OceanDirectAPI, OceanDirectError, FeatureID

import logging

logging.basicConfig(filename='spectromter.log',
                             filemode='a',
                             format='%(asctime)s - %(name)s - %(levelname)s\
                                - %(message)s',
                             level=logging.INFO)

logger = logging.getLogger(name='SpectromterLog')


class Spectrometer:

    def __init__(self, ip='192.168.0.5', mode='Ethernet'):

        if mode == 'Ethernet':
            self.ip = ip
            self.od = OceanDirectAPI()

            self.device_count = self.od.add_network_device(ipAddress=self.ip,
                                                    deviceType="OceanHDX")
        
            self.device_ids = self.od.get_device_ids()

            (self.major, self.minor, self.point) = self.od.get_api_version_numbers()

            logger.info("API Version: %d.%d.%d" % (self.major, self.minor, self.point))
            logger.info("Total Devices: %d  \n" % self.device_count)

            for ids in self.device_ids:
                self.device = self.od.open_device(ids)
                self.serialNumber = self.device.get_serial_number()
                
                logger.info("Device: %d" % ids)
                logger.info("Serial Number: %s" % self.serialNumber)
            
            if self.device:
                logger.info("Connected to the spectrometer")

            else:
                raise ConnectionError("Cannot connect to the spectromter")
        
        else:
            self.od = OceanDirectAPI()
            self.device_count = self.od.find_usb_devices()
            self.device_ids = self.od.get_device_ids()

            self.device_count = len(self.device_ids)
            (major, minor, point) = self.od.get_api_version_numbers()

            print("API Version  : %d.%d.%d " % (major, minor, point))
            print("Total Device : %d     \n" % self.device_count)

            if self.device_count == 0:
                print("No device found.")
            else:
                for id in self.device_ids:
                    self.device       = self.od.open_device(id)
            
            if self.device:
                logger.info("Connected to the spectrometer")

            else:
                raise ConnectionError("Cannot connect to the spectromter")
                    # serialNumber = self.device.get_serial_number()
    

    def set_integration_time(self, int_time):
        '''
        time: time in miliseconds
        '''
        int_time = int_time * 1000  # converting time in microseconds
        logger.info(f'The integration time is {int_time}')
        self.device.set_integration_time(int_time)
        logger.info(f'The device set integration time is {self.device.get_integration_time()}')
    

    def scan_integration_time(self):

        int_time = self.device.get_integration_time()

        if int_time:
            logger.info(f"The integration time is {int_time}")
        else:
            logger.info("Integration time couldn't be acquired")
    
        return np.divide(int_time, 1000)
    

    def set_scans_average(self, average):

        set_average = self.device.set_scans_to_average(average)

        read_scan_average = self.device.get_scans_to_average()
        if read_scan_average == average:
            logger.info("Scan average set successfully")
        else:
            raise


    def get_scans_average(self):

        scan_average = self.device.get_scans_to_average()

        return scan_average
    

    def get_dark_spectra(self):

        self.device.Advanced.set_enable_lamp(False)

        dark_intensity = self.device.get_formatted_spectrum()[10:-10]
        dark_wavelength = self.device.get_wavelengths()[10:-10]

        self.device.Advanced.set_enable_lamp(False)

        return dark_wavelength, dark_intensity


    def get_spectra(self):

        self.device.Advanced.set_enable_lamp(True)

        intensity = self.device.get_formatted_spectrum()[10:-10]
        wavelength = self.device.get_wavelengths()[10:-10]

        self.device.Advanced.set_enable_lamp(False)

        return wavelength, intensity
    

# if __name__ == "__main__":
#     Spectrometer() 