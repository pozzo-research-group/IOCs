#!/bin/bash

source ~/anaconda3/etc/profile.d/conda.sh

conda activate caproto

python temperature_controller_ioc.py &
python syringe_extruder.py &
python syringe_extruder.py --ip '192.168.0.6' --prefix 'Syringe1:' &
python spectrometer_ioc.py &
python spectrometer_usb_PL_ioc.py &
