#!/usr/bin/env python
#
# Simulate a human-like blink with one eye (upper + lower eyelid).
#

import os
import random
import sys
import time

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)
from scservo_sdk import *  # Uses FTServo SDK library


# Serial config
DEVICENAME = "COM3"
BAUDRATE = 1000000

# Which eye(s) to blink: "left", "right", "both", or "random"
EYE_MODE = "both"

# Positions from your table:
# - closed: fully closed, looks natural
# - open:   natural open
EYE_CONFIGS = {
    "left": {
        "upper_id": 1,
        "lower_id": 2,
        "close_upper": 1400,
        "close_lower": 2140,
        "open_upper": 1821,
        "open_lower": 2060,
    },
    "right": {
        "upper_id": 3,
        "lower_id": 4,
        "close_upper": 2700,
        "close_lower": 1943,
        "open_upper": 2280,
        "open_lower": 2023,
    },
}

# Blink tuning (no acceleration; simulate with staged speeds)
TORQUE = 8888
CLOSE_SPEED_FAST = 120
CLOSE_SPEED_MID = 120
CLOSE_SPEED_SLOW = 120
OPEN_SPEED_FAST = 120
OPEN_SPEED_MID = 120
OPEN_SPEED_SLOW = 120
SPEED_JITTER_PCT = 0.03
HOLD_CLOSED_SEC = 0.0
HOLD_JITTER_SEC = 0.0
STAGE_PAUSE_SEC = 0.01
STAGE_PAUSE_JITTER_SEC = 0.004
MIN_INTERVAL_SEC = 1.2
MAX_INTERVAL_SEC = 2.8
DOUBLE_BLINK_PROB = 0.08
RANDOM_WINK_PROB = 0.2
MOVE_TIMEOUT_SEC = 1.4

# Stage profiles:
# - "shift_distance": time 20/40/40, distance 40/40/20 (fast -> mid -> slow)
# - "shift_time": distance 10/60/30, time 5/45/50 (fast -> mid -> slow)
STAGE_PROFILE_CLOSE = "shift_distance"
STAGE_PROFILE_OPEN = "shift_time"

# Subtle realism tuning (option 1 + 4):
# - eye desync: tiny left/right timing offset per stage
# - position jitter: small per-blink offset of open/close positions
# - settle: tiny post-open settle toward close then back to open
EYE_DESYNC_PROB = 0.5
EYE_DESYNC_MAX_SEC = 0.018
EYE_POS_JITTER_TICKS = 5
UPPER_LOWER_LAG_SEC = 0.02
UPPER_LOWER_LAG_JITTER_SEC = 0.006
BLINK_SPEED_SCALE_PCT = 0.12
HOLD_SCALE_PCT = 0.0
LOWER_CURVE_ENABLE = False
LOWER_STAGE_T_SCALE_CLOSE = 0.7
LOWER_STAGE_T_OFFSET_CLOSE = 0.04
LOWER_STAGE_T_SCALE_OPEN = 0.8
LOWER_STAGE_T_OFFSET_OPEN = 0.02
UPPER_LAST_SEGMENT_SCALE = 1.0
SETTLE_ENABLE = False
SETTLE_T = 0.97
SETTLE_SPEED_RATIO = 0.25
SETTLE_PAUSE_SEC = 0.03

# Per-profile stage endpoints (distance) and relative speed ratios (derived from time splits).
STAGE_PROFILES = {
    "shift_distance": {
        "steps": [0.05, 0.80, 1.00],
        "speed_ratio": [0.25, 1.0, 0.7],
    },
    "shift_time": {
        "steps": [0.10, 0.70, 1.00],
        "speed_ratio": [0.25, 1.0, 0.7],
    },
}


def clamp(value, low, high):
    return max(low, min(high, value))


def jitter(value, pct):
    span = value * pct
    return value + random.uniform(-span, span)


def lerp(a, b, t):
    return int(a + (b - a) * t)


def clamp_pos(value):
    return max(0, min(4095, value))


def jitter_eye_positions(eyes):
    if EYE_POS_JITTER_TICKS <= 0:
        return eyes
    jittered = []
    for cfg in eyes:
        cfg_j = dict(cfg)
        upper_delta = random.randint(-EYE_POS_JITTER_TICKS, EYE_POS_JITTER_TICKS)
        lower_delta = random.randint(-EYE_POS_JITTER_TICKS, EYE_POS_JITTER_TICKS)
        cfg_j["open_upper"] = clamp_pos(cfg["open_upper"] + upper_delta)
        cfg_j["close_upper"] = clamp_pos(cfg["close_upper"] + upper_delta)
        cfg_j["open_lower"] = clamp_pos(cfg["open_lower"] + lower_delta)
        cfg_j["close_lower"] = clamp_pos(cfg["close_lower"] + lower_delta)
        jittered.append(cfg_j)
    return jittered


def select_eyes():
    if EYE_MODE in ("left", "right"):
        return [EYE_CONFIGS[EYE_MODE]]
    if EYE_MODE == "both":
        return [EYE_CONFIGS["left"], EYE_CONFIGS["right"]]
    if EYE_MODE == "random":
        if random.random() < RANDOM_WINK_PROB:
            return [EYE_CONFIGS[random.choice(["left", "right"])]]
        return [EYE_CONFIGS["left"], EYE_CONFIGS["right"]]
    return [EYE_CONFIGS["left"]]


def collect_ids(eyes):
    ids = []
    for cfg in eyes:
        ids.append(cfg["upper_id"])
        ids.append(cfg["lower_id"])
    return ids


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


def build_stage_moves(eyes, t, closing):
    moves = []
    for cfg in eyes:
        if closing:
            up = lerp(cfg["open_upper"], cfg["close_upper"], t)
            low = lerp(cfg["open_lower"], cfg["close_lower"], t)
        else:
            up = lerp(cfg["close_upper"], cfg["open_upper"], t)
            low = lerp(cfg["close_lower"], cfg["open_lower"], t)
        moves.append((cfg["upper_id"], up))
        moves.append((cfg["lower_id"], low))
    return moves


def build_stage_moves_split(eyes, t, closing):
    moves_upper = []
    moves_lower = []
    for cfg in eyes:
        if closing:
            up = lerp(cfg["open_upper"], cfg["close_upper"], t)
            low = lerp(cfg["open_lower"], cfg["close_lower"], t)
        else:
            up = lerp(cfg["close_upper"], cfg["open_upper"], t)
            low = lerp(cfg["close_lower"], cfg["open_lower"], t)
        moves_upper.append((cfg["upper_id"], up))
        moves_lower.append((cfg["lower_id"], low))
    return moves_upper, moves_lower


def build_stage_moves_split_curve(eyes, t_upper, t_lower, closing):
    moves_upper = []
    moves_lower = []
    for cfg in eyes:
        if closing:
            up = lerp(cfg["open_upper"], cfg["close_upper"], t_upper)
            low = lerp(cfg["open_lower"], cfg["close_lower"], t_lower)
        else:
            up = lerp(cfg["close_upper"], cfg["open_upper"], t_upper)
            low = lerp(cfg["close_lower"], cfg["open_lower"], t_lower)
        moves_upper.append((cfg["upper_id"], up))
        moves_lower.append((cfg["lower_id"], low))
    return moves_upper, moves_lower


def lower_stage_t(t, closing):
    if not LOWER_CURVE_ENABLE:
        return t
    if closing:
        return clamp(t * LOWER_STAGE_T_SCALE_CLOSE + LOWER_STAGE_T_OFFSET_CLOSE, 0.0, 1.0)
    return clamp(t * LOWER_STAGE_T_SCALE_OPEN + LOWER_STAGE_T_OFFSET_OPEN, 0.0, 1.0)


def run_stages(packet_handler, eyes, ids, steps, closing, stage_pause):
    use_desync = (
        len(eyes) == 2
        and EYE_DESYNC_MAX_SEC > 0
        and random.random() < EYE_DESYNC_PROB
    )
    upper_lower_lag = UPPER_LOWER_LAG_SEC + random.uniform(
        -UPPER_LOWER_LAG_JITTER_SEC,
        UPPER_LOWER_LAG_JITTER_SEC,
    )
    upper_lower_lag = clamp(upper_lower_lag, 0.0, 0.05)
    if use_desync:
        lead_eye = random.choice(eyes)
        lag_eye = eyes[1] if lead_eye == eyes[0] else eyes[0]
        lag_delay = random.uniform(0.0, EYE_DESYNC_MAX_SEC)
        for idx, (t, spd) in enumerate(steps):
            is_last = idx == len(steps) - 1
            spd_upper = int(clamp(spd * UPPER_LAST_SEGMENT_SCALE, 1, 5000)) if is_last else spd
            t_lower = lower_stage_t(t, closing)
            if upper_lower_lag > 0.0:
                moves_upper, moves_lower = build_stage_moves_split_curve(
                    [lead_eye],
                    t,
                    t_lower,
                    closing,
                )
                sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                time.sleep(upper_lower_lag)
                sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
            else:
                if LOWER_CURVE_ENABLE:
                    moves_upper, moves_lower = build_stage_moves_split_curve(
                        [lead_eye],
                        t,
                        t_lower,
                        closing,
                    )
                    sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                    sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
                else:
                    if is_last and UPPER_LAST_SEGMENT_SCALE < 1.0:
                        moves_upper, moves_lower = build_stage_moves_split([lead_eye], t, closing)
                        sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                        sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
                    else:
                        moves = build_stage_moves([lead_eye], t, closing)
                        sync_move_multi(packet_handler, moves, spd, 0, TORQUE)
            time.sleep(lag_delay)
            if upper_lower_lag > 0.0:
                moves_upper, moves_lower = build_stage_moves_split_curve(
                    [lag_eye],
                    t,
                    t_lower,
                    closing,
                )
                sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                time.sleep(upper_lower_lag)
                sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
            else:
                if LOWER_CURVE_ENABLE:
                    moves_upper, moves_lower = build_stage_moves_split_curve(
                        [lag_eye],
                        t,
                        t_lower,
                        closing,
                    )
                    sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                    sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
                else:
                    if is_last and UPPER_LAST_SEGMENT_SCALE < 1.0:
                        moves_upper, moves_lower = build_stage_moves_split([lag_eye], t, closing)
                        sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                        sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
                    else:
                        moves = build_stage_moves([lag_eye], t, closing)
                        sync_move_multi(packet_handler, moves, spd, 0, TORQUE)
            if idx < len(steps) - 1:
                time.sleep(stage_pause)
            else:
                wait_until_idle(packet_handler, ids, MOVE_TIMEOUT_SEC)
        return

    for idx, (t, spd) in enumerate(steps):
        is_last = idx == len(steps) - 1
        spd_upper = int(clamp(spd * UPPER_LAST_SEGMENT_SCALE, 1, 5000)) if is_last else spd
        t_lower = lower_stage_t(t, closing)
        if upper_lower_lag > 0.0:
            moves_upper, moves_lower = build_stage_moves_split_curve(
                eyes,
                t,
                t_lower,
                closing,
            )
            sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
            time.sleep(upper_lower_lag)
            sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
        else:
            if LOWER_CURVE_ENABLE:
                moves_upper, moves_lower = build_stage_moves_split_curve(
                    eyes,
                    t,
                    t_lower,
                    closing,
                )
                sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
            else:
                if is_last and UPPER_LAST_SEGMENT_SCALE < 1.0:
                    moves_upper, moves_lower = build_stage_moves_split(eyes, t, closing)
                    sync_move_multi(packet_handler, moves_upper, spd_upper, 0, TORQUE)
                    sync_move_multi(packet_handler, moves_lower, spd, 0, TORQUE)
                else:
                    moves = build_stage_moves(eyes, t, closing)
                    sync_move_multi(packet_handler, moves, spd, 0, TORQUE)
        if idx < len(steps) - 1:
            time.sleep(stage_pause)
        else:
            wait_until_idle(packet_handler, ids, MOVE_TIMEOUT_SEC)


def blink_once(packet_handler, eyes, hold_override=None):
    eyes = jitter_eye_positions(eyes)
    blink_speed_scale = 1.0 + random.uniform(-BLINK_SPEED_SCALE_PCT, BLINK_SPEED_SCALE_PCT)
    close_fast = int(clamp(jitter(CLOSE_SPEED_FAST, SPEED_JITTER_PCT), 1, 5000))
    close_mid = int(clamp(jitter(CLOSE_SPEED_MID, SPEED_JITTER_PCT), 1, 5000))
    close_slow = int(clamp(jitter(CLOSE_SPEED_SLOW, SPEED_JITTER_PCT), 1, 5000))
    open_fast = int(clamp(jitter(OPEN_SPEED_FAST, SPEED_JITTER_PCT), 1, 5000))
    open_mid = int(clamp(jitter(OPEN_SPEED_MID, SPEED_JITTER_PCT), 1, 5000))
    open_slow = int(clamp(jitter(OPEN_SPEED_SLOW, SPEED_JITTER_PCT), 1, 5000))
    hold = HOLD_CLOSED_SEC + random.uniform(-HOLD_JITTER_SEC, HOLD_JITTER_SEC)
    hold *= 1.0 + random.uniform(-HOLD_SCALE_PCT, HOLD_SCALE_PCT)
    hold = clamp(hold if hold_override is None else hold_override, 0.0, 0.12)
    stage_pause = STAGE_PAUSE_SEC + random.uniform(-STAGE_PAUSE_JITTER_SEC, STAGE_PAUSE_JITTER_SEC)
    stage_pause = clamp(stage_pause, 0.0, 0.06)

    ids = collect_ids(eyes)
    close_profile = STAGE_PROFILES.get(STAGE_PROFILE_CLOSE, STAGE_PROFILES["shift_distance"])
    open_profile = STAGE_PROFILES.get(STAGE_PROFILE_OPEN, STAGE_PROFILES["shift_time"])
    close_steps = close_profile["steps"]
    close_ratios = close_profile["speed_ratio"]
    open_steps = open_profile["steps"]
    open_ratios = open_profile["speed_ratio"]
    close_steps = [
        (close_steps[0], int(clamp(close_fast * close_ratios[0] * blink_speed_scale, 1, 5000))),
        (close_steps[1], int(clamp(close_mid * close_ratios[1] * blink_speed_scale, 1, 5000))),
        (close_steps[2], int(clamp(close_slow * close_ratios[2] * blink_speed_scale, 1, 5000))),
    ]
    run_stages(packet_handler, eyes, ids, close_steps, True, stage_pause)
    time.sleep(hold)

    open_steps = [
        (open_steps[0], int(clamp(open_fast * open_ratios[0] * blink_speed_scale, 1, 5000))),
        (open_steps[1], int(clamp(open_mid * open_ratios[1] * blink_speed_scale, 1, 5000))),
        (open_steps[2], int(clamp(open_slow * open_ratios[2] * blink_speed_scale, 1, 5000))),
    ]
    run_stages(packet_handler, eyes, ids, open_steps, False, stage_pause)

    if SETTLE_ENABLE:
        settle_t = clamp(SETTLE_T, 0.9, 1.0)
        settle_speed = int(clamp(open_slow * SETTLE_SPEED_RATIO, 1, 5000))
        settle_steps = [
            (settle_t, settle_speed),
            (1.0, settle_speed),
        ]
        run_stages(packet_handler, eyes, ids, settle_steps, False, SETTLE_PAUSE_SEC)


def sync_move(packet_handler, upper_id, lower_id, upper_pos, lower_pos, speed, accel, torque):
    ok = packet_handler.SyncWritePosEx(upper_id, upper_pos, speed, accel, torque)
    if ok != True:
        print("[ID:%03d] groupSyncWrite addparam failed" % upper_id)
    ok = packet_handler.SyncWritePosEx(lower_id, lower_pos, speed, accel, torque)
    if ok != True:
        print("[ID:%03d] groupSyncWrite addparam failed" % lower_id)

    scs_comm_result = packet_handler.groupSyncWrite.txPacket()
    if scs_comm_result != COMM_SUCCESS:
        print("%s" % packet_handler.getTxRxResult(scs_comm_result))

    packet_handler.groupSyncWrite.clearParam()


def main():
    port_handler = PortHandler(DEVICENAME)
    packet_handler = hls(port_handler)

    if port_handler.openPort():
        print("Succeeded to open the port")
    else:
        print("Failed to open the port")
        return

    if port_handler.setBaudRate(BAUDRATE):
        print("Succeeded to change the baudrate")
    else:
        print("Failed to change the baudrate")
        return

    try:
        # Ensure we start from a natural open state
        open_moves = build_stage_moves(
            [EYE_CONFIGS["left"], EYE_CONFIGS["right"]],
            1.0,
            closing=False,
        )
        sync_move_multi(packet_handler, open_moves, OPEN_SPEED_SLOW_LEFT, 0, TORQUE)
        wait_until_idle(
            packet_handler,
            collect_ids([EYE_CONFIGS["left"], EYE_CONFIGS["right"]]),
            MOVE_TIMEOUT_SEC,
        )

        while True:
            time.sleep(random.uniform(MIN_INTERVAL_SEC, MAX_INTERVAL_SEC))
            eyes = select_eyes()
            blink_once(packet_handler, eyes)

            if random.random() < DOUBLE_BLINK_PROB:
                time.sleep(0.06)
                blink_once(packet_handler, eyes, hold_override=0.015)

    except KeyboardInterrupt:
        pass
    finally:
        port_handler.closePort()


if __name__ == "__main__":
    main()
