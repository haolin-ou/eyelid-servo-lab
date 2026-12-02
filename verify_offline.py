"""Verify preserved control logic with an SDK stub; never open a serial port."""
import ast
import hashlib
import json
import runpy
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class FakePacket:
    def __init__(self):
        self.pending = []
        self.sent = []
        self.groupSyncWrite = self

    def SyncWritePosEx(self, *args):
        self.pending.append(args)
        return True

    def txPacket(self):
        self.sent.append(self.pending[:])
        return 0

    def clearParam(self):
        self.pending.clear()


def main():
    for row in json.loads((ROOT / 'evidence/source-manifest.json').read_text()):
        assert hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256']
    files = list((ROOT / 'hls').glob('*.py')) + list((ROOT / 'scservo_sdk').glob('*.py'))
    for path in files:
        ast.parse(path.read_text(encoding='utf-8-sig'), filename=path.name)
    stub = types.ModuleType('scservo_sdk')
    stub.COMM_SUCCESS = 0
    def forbidden(*args, **kwargs):
        raise AssertionError('Hardware access is forbidden in offline verification')
    stub.PortHandler = forbidden
    stub.hls = forbidden
    sys.modules['scservo_sdk'] = stub
    namespace = runpy.run_path(str(ROOT / 'hls/blink_dual_speed_120_100_20.py'))
    packet = FakePacket()
    namespace['move_eyes'](packet, True)
    namespace['move_eyes'](packet, False)
    assert packet.sent == [
        [(1, 1400, 80, 0, 8800), (2, 2140, 80, 0, 8800)],
        [(3, 2700, 100, 0, 8800), (4, 1943, 100, 0, 8800)],
        [(1, 1821, 80, 0, 8800), (2, 2060, 80, 0, 8800)],
        [(3, 2280, 100, 0, 8800), (4, 2023, 100, 0, 8800)],
    ]
    assert not packet.pending
    packet.ReadMoving = lambda servo_id: (0, 0, 0)
    assert namespace['wait_until_idle'](packet, [1, 2], .1)
    packet.ReadMoving = lambda servo_id: (0, -1, 0)
    assert not namespace['wait_until_idle'](packet, [1, 2], .02, .001)
    packet.ReadMoving = lambda servo_id: (1, 0, 0)
    assert not namespace['wait_until_idle'](packet, [1, 2], .02, .001)
    print(json.dumps({
        'source_hashes': 'pass', 'python_files_parsed': len(files),
        'close_open_packet_mapping': 'pass', 'queue_cleared': 'pass',
        'idle_success': 'pass', 'communication_error_timeout': 'pass',
        'moving_timeout': 'pass', 'hardware_opened': False,
        'scope': 'Mock control logic only; no serial protocol or physical performance validation',
    }, indent=2))


if __name__ == '__main__':
    main()
