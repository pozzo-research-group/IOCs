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
from typing import Optional
from duetwebapi import DuetWebAPI
# from caproto.server.autosave import AutosaveHelper, RotatingFileManager, autosaved
import pathlib
import numpy as np
import math
import time

logging.basicConfig(filename='syringe_pump.log',
                             filemode='a',
                             format='%(asctime)s - %(name)s - %(levelname)s\
                                - %(message)s',
                             level=logging.INFO)

logger = logging.getLogger(name='syringepumps')


class SyringeGroup(PVGroup):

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

    flow_rate_s1 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL/s",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    flow_rate_s2 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL/s",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    flow_rate_s3 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL/s",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    flow_rate_s4 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL/s",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    flow_rate_s5 = pvproperty(
        value=0.01,
        dtype=float,
        units="uL/s",             # microliters
        #precision=1,
        read_only=False,
        doc="Dispensing volume",
    )

    run_pumps = pvproperty(
        value=0,
        #precision=1,
        read_only=False,
        doc="Reading instesity",
    )

    residence_time = pvproperty(
        value=0,
        #precision=1,
        units="s",  
        read_only=False,
        doc="Residence times",
    )

    n_residence_time = pvproperty(
        value=0,
        #precision=1,
        units="s",  
        read_only=False,
        doc="Number of Residence times",
    )

    steps_count = pvproperty(
        value=1.01,
        dtype=float,
        units="n/mm",
        #precision=1,
        read_only=False,
        doc="Steps per milimeter of linear motion",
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


    @flow_rate_s1.putter
    async def flow_rate_s1(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()
                                              
            logger.info(f"The volume dispensed from Syringe # 1 is {instance.value}")
        else:
            logger.info("Syringe # 1 is not initialized")
        
        return value

    @flow_rate_s2.putter
    async def flow_rate_s2(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()
                                              
            logger.info(f"The volume dispensed from Syringe # 2 is {instance.value}")
        else:
            logger.info("Syringe # 2 is not initialized")
        
        return value
    
    @flow_rate_s3.putter
    async def flow_rate_s3(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()
                                              
            logger.info(f"The volume dispensed from Syringe # 3 is {instance.value}")
        else:
            logger.info("Syringe # 3 is not initialized")
        
        return value
    
    @flow_rate_s4.putter
    async def flow_rate_s4(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()
                                              
            logger.info(f"The volume dispensed from Syringe # 4 is {instance.value}")
        else:
            logger.info("Syringe # 4 is not initialized")
        
        return value
    

    @flow_rate_s5.putter
    async def flow_rate_s5(self, instance, value):

        if value:
            # instance.write(value)
            #await instance.changed()
                                              
            logger.info(f"The volume dispensed from Syringe # 5 is {instance.value}")
        else:
            logger.info("Syringe # 5 is not initialized")
        
        return value
    
    @residence_time.putter
    async def residence_time(self, instance, value):

        if value:
            return value
        
        else:
            logger.info('Residence time could not be set')


    @n_residence_time.putter
    async def n_residence_time(self, instance, value):

        if value:
            return value
        
        else:
            logger.info('Number of residence time could not be set')
        

    @run_pumps.putter
    async def run_pumps(self, instance, value):
        if value:

            duration = self.residence_time.value*self.n_residence_time.value

            area = math.pi*(self.diameter.value/2)**2

            total_vol_mm3 = 650 * 1000 * self.n_residence_time.value

            flow_distribution = [self.flow_rate_s1, self.flow_rate_s2, self.flow_rate_s3,
                                 self.flow_rate_s4, self.flow_rate_s5]
            
            total_ratio = sum(flow_distribution)

            # --- 2. Calculate distances for each extruder (mm) ---
            # Formula: (Total Vol * Share) / Area
            distances = [(total_vol_mm3 * (r / total_ratio)) / area if r > 0 else 0.0 for r in flow_distribution]

            # --- 3. Calculate Vector Feedrate for Duet 3 ---
            # Duet's F command for E-only moves = sqrt(sum of squares) / total time
            vector_dist = math.sqrt(sum(d**2 for d in distances))
            feedrate_f = vector_dist / duration_min # mm/min

            # --- 4. Format the G-code string ---
            e_string = ":".join([f"{d:.4f}" for d in distances])

            gcode = [
                "M82",                         # Absolute extrusion mode
                "G92 E0:0:0:0:0",              # Reset all extruder positions to zero
                f"G1 E{e_string} F{feedrate_f:.4f}" 
            ]

            logger.info(f"Starting pumps for {duration} minutes...")
            for line in gcode:
                self.syringe_controller.send_code(line)
            
            
            time.sleep(1) # Give the board a moment to register the command
            while True:
                status = self.syringe_controller.get_status()
                # Check if the board is 'idle'. If it's 'busy' or 'processing', keep waiting.
                state = status.get('state', {}).get('status', 'idle')
                
                if state == 'idle':
                    logger.info("Pumping completed physically.")
                    break
                
                # Optional: logger.info("Pumping in progress...")
                time.sleep(5)

            #instance._value = value
            #instance.write(value)
            logger.info(f"Syringe trigger changed to {value}")
        else:
            logger.info("The value for syringe trigger cannot be set")
        
        return value
    

    @diameter.putter
    async def diameter(self, instance, value):
        self.dia = value

        self.area  = np.pi*np.power(np.divide(self.dia, 2), 2)

        logger.info(f"The area of the syringe is {self.area}")

        self.step_angle = 1.8
        self.microstepping = 16
        self.pitch = 0.8

        self.steps_mm = round((360/self.step_angle)*self.microstepping/self.pitch)
        logger.info(f'The steps_mm are {self.steps_mm}')

        self.volume_mm = np.divide(self.area, 1000)

        #self.volume_mm = np.divide(1, self.mL_mm)

        logger.info(f"The volume dispensed per mm is {self.volume_mm}")

        self.steps_ml = round(np.divide(self.steps_mm, self.volume_mm))
        
        self.syringe_controller.send_code(f'M92 U{self.steps_ml} V{self.steps_ml} W{self.steps_ml} A{self.steps_ml} B{self.steps_ml}')

        logger.info(f'The steps_mm are {self.steps_ml}')

        await self.steps_count.write(np.divide(self.steps_ml, 1.0))

        if value:
            logger.info(f"The diameter for pumps is set to {instance.value}")
 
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