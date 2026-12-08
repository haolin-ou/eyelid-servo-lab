# Eyelid servo experiments

[English README](README.en.md)

Recovered four-servo eyelid control experiments using the [Feetech FTServo Python SDK](https://github.com/ftservo/FTServo_Python). This is control and parameter tuning, not a learned policy.

## Provenance

The SDK retains the upstream MIT license and copyright. The current comparison snapshot is `9e6e342f6011dc727ba7144fc835bca5357b3ca9`; this is **not** a proven original download revision. Local SDK differences are recorded, not automatically attributed as personal contributions. Four local eyelid scripts are absent from that comparison snapshot. Their contributions include eyelid position calibration, per-eye speed selection, staged blinking and experimental completion polling. Retained evidence does not establish sole authorship or hardware performance.

Original scripts and SDK bytes are preserved in this release copy. See `evidence/source-manifest.json` and `evidence/upstream-comparison.json`.

## Known experimental limitations

- `blink_dual_speed_120_100_20.py` actually configures left speed 80, right speed 100 and 10 cycles, despite its filename/header.
- That script intentionally sends phases without waiting for completion. Its final left/right completion checks are sequential, so the printed difference is not a simultaneous timing measurement.
- Position and torque fields are device-specific raw values. No conversion to physical torque is demonstrated here.
- `close_only_dual_speed.py` uses a different calibration from the blinking scripts.
- `blink_dual_speed_2000_800.py` actually uses speeds 150/100 and three immediate close/open cycles. Its filename is not the active configuration.
- `blink_one_eye.py` defaults to both eyes and runs continuously until interrupted. Not all its randomized/staged branches have offline coverage.
- Existing scripts return after a baud-rate setup failure before entering their cleanup block; that failure path may leave an already opened port unclosed. Original behavior is retained and documented.
- No hardware was actuated during portfolio preparation. Hardware video, repeatability measurements and mechanical calibration evidence are not included.

## Reproduce the offline checks

With Python 3.11, run from the repository root:

```console
python verify_offline.py
```

No extra packages or device connection are required. The check replaces the SDK with a stub that refuses port creation. On Python 3.11.15, all source hashes matched, 13 Python files parsed, close/open packet mappings and queue clearing passed, and idle, communication-error and moving-timeout cases passed. Results are in `evidence/offline-verification.json`. This does not test serial packets, timing accuracy, physical motion or every blinking mode.

## SDK differences and hardware reproduction limits

`evidence/sdk-differences.patch` records two substantive differences from the comparison snapshot: the local SDK lacks the IMU import and calls `serial.flush()` instead of `reset_input_buffer()` in `clearPort`. These may reflect upstream version differences; they are not claimed as original work. Flushing outgoing bytes is not equivalent to discarding received bytes.

Hardware scripts depend on `pyserial` and use COM3 at 1,000,000 baud. Retained servo positions and torque fields are bench-specific, and the physical servo model, power setup and calibration procedure are not verified here. Do not treat these files as a plug-and-play deployment. The close-only script also expects execution from `hls` because of its relative SDK import. No demonstration video is included; none has been substituted or fabricated.
