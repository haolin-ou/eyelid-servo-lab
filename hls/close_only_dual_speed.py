#!/usr/bin/env python
#
# Close both eyes once with different constant speeds.
# Left eye: 100, Right eye: 120.
#

import sys

sys.path.append("..")
from scservo_sdk import *  # Uses FTServo SDK library


# Serial config
DEVICENAME = "COM3"
BAUDRATE = 1000000

# Eye positions
LEFT_EYE = {
    "upper_id": 1,
    "lower_id": 2,
    "close_upper": 907,
    "close_lower": 2614,
}
RIGHT_EYE = {
    "upper_id": 3,
    "lower_id": 4,
    "close_upper": 3724,
    "close_lower": 1498,
}

LEFT_SPEED = 100
RIGHT_SPEED = 120
TORQUE = 8888


def sync_move_multi(packet_handler, moves, speed, accel, torque):
    for scs_id, position in moves:
        ok = packet_handler.SyncWritePosEx(scs_id, position, speed, accel, torque)
        if ok != True:
            print("[ID:%03d] groupSyncWrite addparam failed" % scs_id)

    scs_comm_result = packet_handler.groupSyncWrite.txPacket()
    if scs_comm_result != COMM_SUCCESS:
        print("%s" % packet_handler.getTxRxResult(scs_comm_result))

    packet_handler.groupSyncWrite.clearParam()


def main():
    port_handler = PortHandler(DEVICENAME)
    packet_handler = hls(port_handler)

    if not port_handler.openPort():
        print("Failed to open the port")
        return
    if not port_handler.setBaudRate(BAUDRATE):
        print("Failed to change the baudrate")
        return

    try:
        left_moves = [
            (LEFT_EYE["upper_id"], LEFT_EYE["close_upper"]),
            (LEFT_EYE["lower_id"], LEFT_EYE["close_lower"]),
        ]
        right_moves = [
            (RIGHT_EYE["upper_id"], RIGHT_EYE["close_upper"]),
            (RIGHT_EYE["lower_id"], RIGHT_EYE["close_lower"]),
        ]
        sync_move_multi(packet_handler, left_moves, LEFT_SPEED, 0, TORQUE)
        sync_move_multi(packet_handler, right_moves, RIGHT_SPEED, 0, TORQUE)
    finally:
        port_handler.closePort()


if __name__ == "__main__":
    main()
