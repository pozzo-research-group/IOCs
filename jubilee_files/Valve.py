import json
import logging
import os
from typing import Tuple, Union
import time

from science_jubilee.labware.Labware import Labware, Location, Well
from science_jubilee.tools.Tool import Tool
from science_jubilee.tools.Tool import requires_active_tool


class Valve(Tool):
    """
    """

    def __init__(self, index, name: str, waste=None):
        """

        """
        super().__init__(index, name)


    @classmethod
    def from_config(
        cls,
        index,
        config_file: str,
        path: str = os.path.join(os.path.dirname(__file__), "configs"),
    ):
        """Initialize the pipette object from a config file

        :param index: The tool index of the dispenser_head on the machine
        :type index: int
        :param config_file: The name of the config file containign the dispenser tool parameters
        :type config_file: str
        :returns: A :class:`PumpDispenser` object
        :rtype: :class:`PumpDispenser`
        """
        config = os.path.join(path, config_file)
        with open(config) as f:
            kwargs = json.load(f)
        print(kwargs)
        kwargs["index"] = index

        return cls(**kwargs)

    def post_load(self):
        """Query the object model after loading the tool to find the extruder number of this syringe."""

        # To read the position of an extruder, we need to know which extruder number to look at
        # Query the object model to find this
        tool_info = json.loads(self._machine.gcode('M409 K"tools[]"'))["result"]
        for tool in tool_info:
            if tool["number"] == self.index:

                # self.e_drive = (
                #     f"E{tool['extruders'][0]}"  # Syringe tool has only 1 extruder
                # )
                print('tool check complete')
            else:
                continue


    @requires_active_tool
    def _dispense(self, time_s):
        """Dispense a certain volume in milliliters. Used only to move the syringe; to dispense into a particular well, see dispense()

        :param vol: Volume to dispense, in milliliters
        :type vol: float
        :param s: Speed at which to dispense in mm/min, defaults to 2000
        :type s: int, optional
        """

        #change the valve direction
        self._machine.gcode("M42 P0 S1")
        time.sleep(time_s)
        self._machine.gcode("M42 P0 S0")


    @requires_active_tool
    def flushtubing(self, time_s, location: Union[Well, Tuple, Location]):

        # this location is for the waste container

        time_for_flushing = time_s*0.10

        x, y, z = Labware._getxyz(location)
        self._machine.safe_z_movement()
        self._machine.move_to(x=x, y=y)
        self._machine.move_to(z=z)

        self._dispense(time_for_flushing)

    
    @requires_active_tool
    def dispense(
        self, vol: float, location: Union[Well, Tuple, Location], time_s
    ):
        """Dispense a certain volume into a given well.

        :param vol:  Volume to dispense, in milliliters
        :type vol: float
        :param location: The location to dispense the liquid into.
        :type location: Union[Well, Tuple, Location]
        :type s: int, optional

        """
        x, y, z = Labware._getxyz(location)

        self._machine.safe_z_movement()
        self._machine.move_to(x=x, y=y)
        self._machine.move_to(z=z)
        self._dispense(time_s)

