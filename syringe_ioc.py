#!/usr/bin/env python3
import logging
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
from science_jubilee.Machine import Machine
from typing import Optional
from duetwebapi import DuetWebAPI
# from caproto.server.autosave import AutosaveHelper, RotatingFileManager, autosaved
import pathlib
import numpy as np
import time

logging.basicConfig(filename='syringe_pump.log',
                             filemode='a',
                             format='%(asctime)s - %(name)s - %(levelname)s\
                                - %(message)s',
                             level=logging.INFO)

logger = logging.getLogger(name='syringepumps')


class SyringeGroup(PVGroup):
    "group of PVs for a Spectrometer, controlled via ethernet"

    tubing_type = pvproperty(
        value='PTFE',
        string_encoding='utf-8',
        #precision=1,
        report_as_string=True,
        doc="Type of tubing used", 
    )

    tubing_inner_dia = pvproperty(
        value=0.79,
        dtype=float,
        units="mm", 
        #precision=1,
        read_only=False,
        doc="Diameter of the tubing used", 
    )

    diameter = pvproperty(
        value=20.1,
        dtype=float,
        units="mm",
        #precision=1,
        read_only=False,
        doc="Diameter of the syringe",
    )

    motor_current = pvproperty(
        value=1600.0,
        dtype=float,
        units="mA",
        #precision=1,
        read_only=False,
        doc="Setting motor current",
    )

    acceleration = pvproperty(
        value=0.01,
        dtype=float,
        units="mm/s2",
        #precision=1,
        read_only=False,
        doc="Acceleration",
    )

    steps_ul = pvproperty(
        value=1.01,
        dtype=float,
        units="n/ul",
        #precision=1,
        read_only=False,
        doc="Steps per microliter",
    )

    dispensed_volume_s1 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    dispensed_volume_s2 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    dispensed_volume_s3 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    dispensed_volume_s4 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    dispensed_volume_s5 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    volume_fraction_s1 = pvproperty(
        value=1.01,
        dtype=float,
        units="ratio",
        #precision=1,
        read_only=False,
        doc="Ratio of ",
    )

    volume_fraction_s2 = pvproperty(
        value=1.01,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="Reading instesity",
    )

    volume_fraction_s3 = pvproperty(
        value=0,
        dtype=float,
        units="nm",
        #precision=1,
        read_only=False,
        doc="Reading instesity",
    )

    trigger = pvproperty(
        value=0,
        #precision=1,
        read_only=False,
        doc="Reading instesity",
    )

    delay_time = pvproperty(
        value=1,
        units='s',
        dtype=float,
        read_only=False,
        doc="Delay time between syringe dispensation",
    )

    compile = pvproperty(
        value=0,
        #precision=1,
        read_only=False,
        doc="To set the steps before trigger",
    )
    

    def __init__(self, prefix, ip, *args, **kwargs):
        super().__init__(prefix=prefix, *args, **kwargs)
        
        self.syringe_controller  = 0

        try:
            syringe_controller = DuetWebAPI(f'{ip}'
            )
            self.syringe_controller = syringe_controller
            logger.info(f"Connected to {self.syringe_controller.send_code('M408')} at {ip}")

        except Exception as e:
            logger.error(f'Failed to initialize the syringe controller')
            self.syringe_controller = None


    @motor_current.putter
    async def motor_current(self, instance, value):

        current = value

        if self.syringe_controller:
            motor_current_value = self.syringe_controller.send_code(f"M906 X{current} Y{current} Z{current} U{current} V{current}")
            if motor_current_value:
                #instance._value = current
                #instance.write(current)
                logger.info(f"Motor current set to: {current} mA")
                return value
            else:
                logger.error(f"Motor current couldn't be set to {current} mA")
        else:
            logger.error("Syringe controller could not be initialized")


    @acceleration.putter
    async def acceleration(self, instance, value):

        acceleration = value

        if self.syringe_controller:
            acceleration_value = self.syringe_controller.send_code(f"M201 X{acceleration} Y{acceleration} Z{acceleration} U{acceleration} V{acceleration}")
            if acceleration_value:
                #instance._value = acceleration
                #instance.write(acceleration)
                logger.info(f"Motor acceleration set to: {acceleration} mm/s2")
                return acceleration
            else:
                logger.error(f"Motor acceleration couldn't be set to {acceleration} mm/s2")
        else:
            logger.error("Syringe controller could not be initialized")
    
    @trigger.putter
    async def trigger(self, instance, value):
        if value:
            #instance._value = value
            #instance.write(value)
            logger.info(f"Syringe trigger changed to {value}")
        else:
            logger.info("The value for syringe trigger cannot be set")
        
        return value

    @trigger.scan(0.1)
    async def trigger(self, instance, asyncio):

        if instance.value == 1:

            x_dispense = self.dispensed_volume_s1.value
            y_dispense = self.dispensed_volume_s2.value
            z_dispense = self.dispensed_volume_s3.value
            u_dispense = self.dispensed_volume_s4.value
            v_dispense = self.dispensed_volume_s5.value

            self.syringe_controller.send_code(f"G0 X-{x_dispense} Y-{y_dispense} Z-{z_dispense} U-{u_dispense} V-{v_dispense}")
            self.syringe_controller.send_code("G92 X0 Y0 Z0 U0 V0")
            await asyncio.sleep(self.delay_time.value)

        elif instance.value == 0:
            self.syringe_controller.send_code("M0")

    @tubing_type.putter
    async def tubing_type(self, instance, value):

        if value:
            instance.write(value)
            logger.info(f"The tubing type has been changed to {instance.value}")
        else:
            logger.info(" The tubing type could not be set")
        
        return value

    @tubing_inner_dia.putter
    async def tubing_inner_dia(self, instance, value):

        if value:
            #instance.write(value)
            logger.info(f"The tubing diameter has been changed to {instance.value}")
        else:
            logger.info(" The tubing diameter could not be set")

        return value
    
    @compile.putter
    async def compile(self, instance, value):
            
            if instance.value == 1:
        
                c1 = 2.28139481
                c2 = -0.21253642
                c3 = 1.05759282

                x_dispense = self.dispensed_volume_s1.value
                adjustment_factor_x = c1*np.exp(c2*x_dispense*1000)+c3
                logger.info(f"The adjustment factor of x is set to {adjustment_factor_x}")
                steps_x = round(np.divide(self.steps_ul.value, adjustment_factor_x))

                y_dispense = self.dispensed_volume_s2.value
                adjustment_factor_y = c1*np.exp(c2*y_dispense*1000)+c3
                logger.info(f"The adjustment factor of y is set to {adjustment_factor_y}")
                steps_y = round(np.divide(self.steps_ul.value, adjustment_factor_y))

                z_dispense = self.dispensed_volume_s3.value
                adjustment_factor_z = c1*np.exp(c2*z_dispense*1000)+c3
                logger.info(f"The adjustment factor of z is set to {adjustment_factor_z}")
                steps_z = round(np.divide(self.steps_ul.value, adjustment_factor_z))

                u_dispense = self.dispensed_volume_s4.value
                adjustment_factor_u = c1*np.exp(c2*u_dispense*1000)+c3
                logger.info(f"The adjustment factor of u is set to {adjustment_factor_u}")
                steps_u = round(np.divide(self.steps_ul.value, adjustment_factor_u))

                v_dispense = self.dispensed_volume_s5.value
                adjustment_factor_v = c1*np.exp(c2*v_dispense*1000)+c3
                logger.info(f"The adjustment factor of v is set to {adjustment_factor_v}")
                steps_v = round(np.divide(self.steps_ul.value, adjustment_factor_v))
                
                logger.info("Sending the steps command")

                self.syringe_controller.send_code(f'M92 X{steps_x} Y{steps_y} Z{steps_z} U{steps_u} V{steps_v}')
                
                logger.info(self.syringe_controller.send_code('M92'))
            
            elif instance.value == 0:
                self.syringe_controller.send_code("M0")


    @delay_time.putter
    async def delay_time(self, instance, value):

        if value:
            #instance.write(value)
            logger.info(f"The delay time changed to {instance.value}")
        else:
            logger.info(" The delay time could not be set")
        
        return value


    @dispensed_volume_s1.putter
    async def dispensed_volume_s1(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()
                                              
            logger.info(f"The volume dispensed from Syringe # 1 is {instance.value}")
        else:
            logger.info("Syringe # 1 is not initialized")
        
        return value


    @dispensed_volume_s2.putter
    async def dispensed_volume_s2(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()

            logger.info(f"The volume dispensed from Syringe # 2 is {instance.value}")
            
        else:
            logger.info("Syringe # 3 is not initialized")
        
        return value

    @dispensed_volume_s3.putter
    async def dispensed_volume_s3(self, instance, value):

        if value:
            #instance.write(value)
            #await instance.changed()

            logger.info(f"The volume dispensed from Syringe # 3 is {instance.value}")
        else:
            logger.info("Syringe # 3 is not initialized")

        return value

    @dispensed_volume_s4.putter
    async def dispensed_volume_s4(self, instance, value):

        if value:
            #instance.write(value)
            #await instance.changed()


            logger.info(f"The volume dispensed from Syringe # 4 is {instance.value}")
        else:
            logger.info("Syringe # 4 is not initialized")
        
        return value

    @dispensed_volume_s5.putter
    async def dispensed_volume_s5(self, instance, value):

        if value:
            #instance.write(value)
            #await instance.changed()
            logger.info(f"The volume dispensed from Syringe # 5 is {instance.value}")
        else:
            logger.info("Syringe # 5 is not initialized")
        
        return value

    @diameter.putter
    async def diameter(self, instance, value):
        self.dia = value

        self.area  = np.pi*np.power(np.divide(self.dia, 2), 2)

        self.step_angle = 1.8
        self.microstepping = 32
        self.pitch = 0.8

        self.steps_mm = (360/self.step_angle)*self.microstepping/self.pitch
        logger.info(f'The steps_mm are {self.steps_mm}')
        self.volume_mm = self.area/1000.      #this takes care of the conversion from mm to micometer
        self.volume_step = self.volume_mm/self.steps_mm

        self.steps_ml = 1/self.volume_step
        # self.steps_ml = round(self.steps_ml)

        logger.info(f'The steps_ml are {self.steps_ml}')

        await self.steps_ul.write(np.divide(self.steps_ml, 1.0))

        logger.info(f'The steps_ml are {self.steps_ul.value}')

        # self.steps_ul = round(self.steps_ul)

        if value:
            logger.info(f"The diameter for pumps is set to {instance.value}")
        #    self.syringe_controller.send_code(f'M92 X{self.steps_ul} Y{self.steps_ul} Z{self.steps_ul} U{self.steps_ul} V{self.steps_ul}')
        else:
            logger.info("The required diameter couldn't be assingned to the syringe controller")
        
        return value


def parse_arguments():
    
    parser = argparse.ArgumentParser(description="Arguments for Syringe IOC")

    parser.add_argument(
        "--ip", 
        help="Hostname or IP of the spectrometer", 
        required=False, 
        default='192.168.0.3',
        type=str,
    )

    # print(parser.parse_known_args())
    
    args, remaining_args = parser.parse_known_args()

    return args, remaining_args
    

if __name__ == "__main__":
    """ Primary command-line entry point """
   
    args, caproto_args = parse_arguments()

    ioc_options, run_options = ioc_arg_parser(argv=caproto_args, default_prefix='Syringe:',
                                              desc='Syringe Pump IOC')
    

    ioc = SyringeGroup(prefix=ioc_options['prefix'], ip=args.ip)

    run(ioc.pvdb, **run_options)