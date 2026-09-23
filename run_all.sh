#!/bin/bash

cleanup() {
    echo "Terminating child python processes..."
    kill $(jobs -p) 2>/dev/null
    exit
}

source ~/anaconda3/etc/profile.d/conda.sh

conda activate caproto

trap cleanup SIGINT SIGTERM EXIT

python temperature_controller_ioc.py &
python syringe_extruder.py &
python syringe_extruder.py --ip '192.168.0.6' --prefix 'Syringe1:' &
python spectrometer_ioc.py &
python spectrometer_usb_PL_ioc.py &

wait
