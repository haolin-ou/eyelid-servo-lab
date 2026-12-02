#!/usr/bin/env python
#
# Blink both eyes with constant but different speeds.
# Left eye: 2000, Right eye: 800.
#

import os
import sys
import time

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)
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
    "open_upper": 1699,
    "open_lower": 2453,
}
RIGHT_EYE = {
    "upper_id": 3,
    "lower_id": 4,
    "close_upper": 3724,
    "close_lower": 1498,
    "open_upper": 2915,
    "open_lower": 1620,
}

LEFT_SPEED = 150
RIGHT_SPEED = 100
TORQUE = 8888
MOVE_TIMEOUT_SEC = 2.0


def wait_until_idle(packet_handler, scs_ids, timeout_sec, poll_sec=0.01):
    start = time.time()
    while (time.time() - start) < timeout_sec:
        all_idle = True
        for scs_id in scs_ids:
            moving, scs_comm_result, scs_error = packet_handler.ReadMoving(scs_id)
            if scs_comm_result != COMM_SUCCESS or scs_error != 0:
                all_idle = False
                break
            if moving != 0:
                all_idle = False
                break
        if all_idle:
            return True
        time.sleep(poll_sec)
    return False


def sync_move_multi(packet_handler, moves, speed, accel, torque):
    for scs_id, position in moves:
        ok = packet_handler.SyncWritePosEx(scs_id, position, speed, accel, torque)
        if ok != True:
            print("[ID:%03d] groupSyncWrite addparam failed" % scs_id)

    scs_comm_result = packet_handler.groupSyncWrite.txPacket()
    if scs_comm_result != COMM_SUCCESS:
        print("%s" % packet_handler.getTxRxResult(scs_comm_result))

    packet_handler.groupSyncWrite.clearParam()


def move_eyes(packet_handler, closing):
    left_upper = LEFT_EYE["close_upper"] if closing else LEFT_EYE["open_upper"]
    left_lower = LEFT_EYE["close_lower"] if closing else LEFT_EYE["open_lower"]
    right_upper = RIGHT_EYE["close_upper"] if closing else RIGHT_EYE["open_upper"]
    right_lower = RIGHT_EYE["close_lower"] if closing else RIGHT_EYE["open_lower"]
    left_moves = [
        (LEFT_EYE["upper_id"], left_upper),
        (LEFT_EYE["lower_id"], left_lower),
    ]
    right_moves = [
        (RIGHT_EYE["upper_id"], right_upper),
        (RIGHT_EYE["lower_id"], right_lower),
    ]
    sync_move_multi(packet_handler, left_moves, LEFT_SPEED, 0, TORQUE)
    sync_move_multi(packet_handler, right_moves, RIGHT_SPEED, 0, TORQUE)
    # Do not wait; allow different speeds to finish at different times.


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
        for _ in range(3):
            move_eyes(packet_handler, True)
            move_eyes(packet_handler, False)
    except KeyboardInterrupt:
        pass
    finally:
        port_handler.closePort()


if __name__ == "__main__":
    main()
