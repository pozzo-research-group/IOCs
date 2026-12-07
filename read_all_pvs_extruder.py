from ophyd import EpicsSignal, Device, Component as cpt
import pandas as pd
import uuid
import yaml
import numpy as np
import h5py
import datetime
import argparse
import time
import os

os.environ['CAPROTO_DEFAULT_TIMEOUT'] = '10.0'

EpicsSignal.set_defaults(connection_timeout = 10)

def read_temperature_controller_pvs():
    
    temperature_1 = EpicsSignal('Temp:t1_temperature', name='heater_1_temperature')
    temperature_2 = EpicsSignal('Temp:t2_temperature', name='heater_2_temperature')
    temperature_3 = EpicsSignal('Temp:t3_temperature', name='heater_3_temperature')

    setpoint_1 = EpicsSignal('Temp:t1_setpoint', name='t1_setpoint')
    setpoint_2 = EpicsSignal('Temp:t2_setpoint', name='t2_setpoint')
    setpoint_3 = EpicsSignal('Temp:t3_setpoint', name='t3_setpoint')

    runmode_1 = EpicsSignal('Temp:t1_runmode', name="t1_runmode")
    runmode_2 = EpicsSignal('Temp:t2_runmode', name="t2_runmode")
    runmode_3 = EpicsSignal('Temp:t3_runmode', name="t3_runmode")

    all_temp_pvs = {'temperature_1': temperature_1._read_pv.value,
                    'temperature_2': temperature_2._read_pv.value,
                    'temperature 3': temperature_3._read_pv.value,
                    'setpoint_1': setpoint_1._read_pv.value,
                    'setpoint_2': setpoint_2._read_pv.value,
                    'setpoint_3': setpoint_3._read_pv.value,
                    'runmode_1': runmode_1._read_pv.value,
                    'runmode_2': runmode_2._read_pv.value,
                    'runmode_3': runmode_3._read_pv.value,
    }
    
    return all_temp_pvs


def read_syringe_pvs():

    tubing_type = EpicsSignal('Syringe:tubing_type', name='tubing_type')
    collection_well = EpicsSignal('Syringe:collection_well', name='collection_well')
    collection_slot = EpicsSignal('Syringe:collection_slot', name='collection_slot')
    tubing_inner_dia = EpicsSignal('Syringe:tubing_inner_dia', name='tubing_inner_dia')
    syringe_diameter = EpicsSignal('Syringe:diameter', name="syringe_diameter")
    motor_current = EpicsSignal('Syringe:motor_current', name="motor_current")
    acceleration = EpicsSignal('Syringe:acceleration', name='acceleartion')
    steps_ul = EpicsSignal('Syringe:steps_count', name='steps_per_ul')
    

    residence_time = EpicsSignal('Syringe:residence_time', name='residence_time')
    reactor_volume = EpicsSignal('Syringe:reactor_volume', name='reactor_volume')
    n_residence_time = EpicsSignal('Syringe:n_residence_time', name='num_of_residence_times')

    fraction_s1 = EpicsSignal('Syringe:fraction_s1', name='fraction_s1')
    fraction_s2 = EpicsSignal('Syringe:fraction_s2', name='fraction_s2')
    fraction_s3 = EpicsSignal('Syringe:fraction_s3', name='fraction_s3')
    fraction_s4 = EpicsSignal('Syringe:fraction_s4', name='fraction_s4')
    fraction_s5 = EpicsSignal('Syringe:fraction_s5', name='fraction_s5')

    # delay_time = EpicsSignal('Syringe:delay_time', name='delay_time')
    trigger_value = EpicsSignal('Syringe:run_pumps', name="run_mode")

    tubing_type_string = np.bytes_(tubing_type._read_pv.value)
    collection_well = np.bytes_(collection_well._read_pv.value)
    collection_slot = np.bytes_(collection_slot._read_pv.value)

    all_syringe_pvs = {'tubing_type': tubing_type_string,
                       'tubing_inner_dia': tubing_inner_dia._read_pv.value,
                       'syringe_dia': syringe_diameter._read_pv.value,
                       'motor_current': motor_current._read_pv.value,
                       'acceleration': acceleration._read_pv.value,
                       'steps_ul': steps_ul._read_pv.value,
                       'fraction_s1': fraction_s1._read_pv.value,
                       'fraction_s2': fraction_s2._read_pv.value,
                       'fraction_s3': fraction_s3._read_pv.value,
                       'fraction_s4': fraction_s4._read_pv.value,
                       'fraction_s5': fraction_s5._read_pv.value,
                       #'delay_time': delay_time._read_pv.value,
                       'residence_time': residence_time._read_pv.value,
                       'reactor_volume': reactor_volume._read_pv.value,
                       'n_residence_times': n_residence_time._read_pv.value,
                       'trigger_value': trigger_value._read_pv.value,
                       'collection_well': collection_well,
                       'collection_slot': collection_slot,
    }
    
    return all_syringe_pvs


def read_spectrometer_pvs():

    integration_time = EpicsSignal('Spec:read_integration_time', name='integration_time')
    scans_average = EpicsSignal('Spec:scans_average_read', name='scans_average')

    dark_wavelength = EpicsSignal('Spec:dark_wavelength', name='dark_wavelength')
    dark_intensity = EpicsSignal('Spec:dark_intensity', name='dark_intensity')

    bg_wavelength = EpicsSignal('Spec:bg_wavelength', name='bg_wavelength')
    bg_intensity = EpicsSignal('Spec:bg_intensity', name='bg_intensity')

    wavelength = EpicsSignal('Spec:wavelength', name='wavelength')
    intensity = EpicsSignal('Spec:intensity', name='intensity')

    all_spec_pvs = {'integration_time': integration_time._read_pv.value,
                    'scans_average': scans_average._read_pv.value,
                    'dark_wavelength': np.array([dark_wavelength._read_pv.value]),
                    'dark_intensity': np.array([dark_intensity._read_pv.value]),
                    'bg_wavelength': np.array([bg_wavelength._read_pv.value]),
                    'bg_instensity': np.array([bg_intensity._read_pv.value]),
                    'wavelength': np.array([wavelength._read_pv.value]),
                    'intensity': np.array([intensity._read_pv.value]),
    }
    
    return all_spec_pvs


def read_PL_pvs():

    integration_time = EpicsSignal('Spec_usb:integration_time', name='integration_time')

    dark_wavelength = EpicsSignal('Spec_usb:dark_wavelength', name='dark_wavelength')
    dark_intensity = EpicsSignal('Spec_usb:dark_intensity', name='dark_intensity')

    #bg_wavelength = EpicsSignal('Spec_usb:bg_wavelength', name='bg_wavelength')
    #bg_intensity = EpicsSignal('Spec_usb:bg_intensity', name='bg_intensity')

    wavelength = EpicsSignal('Spec_usb:wavelength', name='wavelength')
    intensity = EpicsSignal('Spec_usb:intensity', name='intensity')

    integration_time_PL = integration_time.get(timeout=100)
    
    all_PL_pvs = {'PL_integration_time': integration_time_PL,
                  'PL_dark_wavelength': np.array([dark_wavelength._read_pv.value]),
                  'PL_dark_intensity': np.array([dark_intensity._read_pv.value]),
                  #'PL_bg_wavelength': np.array([bg_wavelength._read_pv.value]),
                  #'PL_bg_intensity': np.array([bg_intensity._read_pv.value]),
                  'PL_wavelength': np.array([wavelength._read_pv.value]),
                  'PL_intensity': np.array([intensity._read_pv.value]),
                  'DateTime': np.array([str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))],
                                       dtype=h5py.string_dtype(encoding="utf-8")),
    }

    #print(str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    return all_PL_pvs


def write_dict(group, dictionary):

    for key, val in dictionary.items():
        
        if isinstance(val, dict):
            subgroup = group.create_group(key)
            
            write_dict(subgroup, val)

        else:
            group.create_dataset(key, data=np.array(val))


def capture_all_pvs(file_path: str, file_name: str, iterations: int,
                    delay_time: int):
    
    data_path = file_path

    spec_trigger = EpicsSignal('Spec:trigger_spectra',
                                       write_pv='Spec:trigger_spectra',
                                       name='Spec_trigger')
    spec_usb_trigger = EpicsSignal('Spec_usb:trigger_spectra',
                                    write_pv='Spec_usb:trigger_spectra',
                                    name='Spec_usb_trigger')

    for id in range(iterations):

        try:
            print('Taking UV_Vis')
            spec_trigger.put(1)
            print('Taking PL')
            spec_usb_trigger.put(1)
        except Exception as E:
            pass

        temperature_controller = read_temperature_controller_pvs()
        syringe_controller = read_syringe_pvs()
        uv_vis = read_spectrometer_pvs()
        pl = read_PL_pvs()

        merged_dictionaries = {**temperature_controller, **syringe_controller,
                            **uv_vis, **pl}
        
        generate_experiment_name = 'AM'+str(datetime.date.today().strftime("%Y%m%d"))+file_name+str(id)

        with h5py.File(data_path+generate_experiment_name+'.nxs', "w") as f:
        
            write_dict(f, merged_dictionaries)

        time.sleep(5)
        
    return merged_dictionaries


def main():

    parser = argparse.ArgumentParser(description="Captures PV, UV-Vis, PL data")

    parser.add_argument(
        "-p",
        "--file_path",
        type=str,
        help="path to output file",
        required=True)

    parser.add_argument(
        "-f",
        "--file_name",
        type=str,
        help="name of the output file",
        required=True)

    parser.add_argument(
        "-i",
        "--iterations",
        type=int,
        default = 1,
        help="Number of measurements"
    )

    parser.add_argument(
            "-dt",
            "--delay_time",
            type=int,
            default = 0,
            help="delay time between subsequent measurements"
        )

    args = parser.parse_args()

    args_dict = vars(args)

    capture_all_pvs(**args_dict)


if __name__ == "__main__":

    main()
    #capture_all_pvs('./')
