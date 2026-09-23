from SpecClient_gevent import SpecMessage
import socket
import yaml
import argparse

spec_server_ip = '10.155.245.47'
spec_server_port = 6510


def connection(spec_server_ip, spec_server_port):

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((spec_server_ip, spec_server_port))

    return s

def set_config(s, distance, resolution):

    detector_setting_string = '_set_acq_mode \"{}\" \"{}\" \"X3 HR\"'.format(resolution, distance)
    rep, mesg = SpecMessage.msg_cmd_with_return(detector_setting_string)
    detector_setting_string = mesg.sendingString()

    s.sendall(detector_setting_string)

def expose(s, desc, time):

    exposure_setting = 'MEAS_DESC=\"{}\"; update_detector_comment(); xcamera_set_ambient_extra(0.0031);\
        set_acqmode saxs; xcamera_set_background_mode("ambient"); lineraser_seton 0; virdet_enable 0;\
            absolute_intensity_enable 0; headers_add_se; multiexp {}'.format(desc, time)
    
    rep, mesg = SpecMessage.msg_cmd_with_return(exposure_setting)
    exposure_setting_string = mesg.sendingString()

    s.sendall(exposure_setting_string)

def set_path(s, location, name, value):

    data_path_string = 'set_saving_opts {} {} {}'.format(location, name, value)
    rep, mesg = SpecMessage.msg_cmd_with_return(data_path_string)
    data_path_string_sent = mesg.sendingString()
    s.sendall(data_path_string_sent)


if __name__ == "__main__":

    #change_config = False
    #measurement = True

    parser = argparse.ArgumentParser(description="To trigger the SAXS")
    parser.add_argument(
        '-f',
        '--filename',
        type=str,
        help="name of the output file",
        required=True,
    )

    args = parser.parse_args()

    saxs_config = open("spec_config.yaml", "r")
    saxs_config_dict = yaml.load(saxs_config)

    time = saxs_config_dict['measurement_time']

    resolution = saxs_config_dict["resolution"]

    distance = saxs_config_dict["configs"]

    location = saxs_config_dict["location"]

    name = args.filename
    value = "0"

    desc = ""
    
    server = connection(spec_server_ip, spec_server_port)

    for i in range(len(distance)):
            
        set_config(server, distance[i], resolution)

        set_path(server, location, name, value)
        expose(server, desc, time[i])


    





