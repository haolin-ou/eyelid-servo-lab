#!/usr/bin/env python
#
# Blink both eyes with constant speeds for a fixed number of cycles.
# Left eye: 120, Right eye: 100, Torque: 8800, Cycles: 20.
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
    "close_upper": 1400,
    "close_lower": 2140,
    "open_upper": 1821,
    "open_lower": 2060,
}
RIGHT_EYE = {
    "upper_id": 3,
    "lower_id": 4,
    "close_upper": 2700,
    "close_lower": 1943,
    "open_upper": 2280,
    "open_lower": 2023,
}

LEFT_SPEED = 80
RIGHT_SPEED = 100
TORQUE = 8800
CYCLES = 10
OPEN_PAUSE_SEC = 0.1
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
    # Do not wait; start next phase immediately for limit testing.


def wait_eye_idle(packet_handler, eye_cfg, timeout_sec=5.0, poll_sec=0.01):
    upper_id = eye_cfg["upper_id"]
    lower_id = eye_cfg["lower_id"]
    start = time.time()
    while (time.time() - start) < timeout_sec:
        moving_upper, res_u, err_u = packet_handler.ReadMoving(upper_id)
        moving_lower, res_l, err_l = packet_handler.ReadMoving(lower_id)
        if res_u == COMM_SUCCESS and res_l == COMM_SUCCESS and err_u == 0 and err_l == 0:
            if moving_upper == 0 and moving_lower == 0:
                return time.time()
        time.sleep(poll_sec)
    return None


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
        for _ in range(CYCLES):
            move_eyes(packet_handler, True)
            time.sleep(OPEN_PAUSE_SEC)
            move_eyes(packet_handler, False)
        t_left_done = wait_eye_idle(packet_handler, LEFT_EYE)
        t_right_done = wait_eye_idle(packet_handler, RIGHT_EYE)
        if t_left_done is not None and t_right_done is not None:
            if t_left_done < t_right_done:
                print("Left eye finished first by %.3fs" % (t_right_done - t_left_done))
            elif t_right_done < t_left_done:
                print("Right eye finished first by %.3fs" % (t_left_done - t_right_done))
            else:
                print("Both eyes finished at the same time")
        else:
            print("Could not determine finish time (timeout).")
    finally:
        port_handler.closePort()


if __name__ == "__main__":
    main()
