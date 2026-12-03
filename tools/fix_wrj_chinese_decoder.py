"""Repair the WRJ Chinese test's Shift-JIS classifier, with explicit --apply.

The old classifier splits A0..DF and adds 0400 to EC40..FFFF. Big5 needs
both bytes preserved. Korean strings inspected so far use 81..9F leads.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

from wrj_workspace import GAME, check_tree, child, backup_dir, require_hash
OFFSET = 0xfb5f
OLD = bytes.fromhex('80fc80721580fca0720d80fce0720b3d40ec7203050004f8eb078ac432e4f9eb00c3')
NEW = bytes.fromhex('80fc807202f8c38ac432e4f9c3').ljust(len(OLD), b'\x90')


def patch(data):
    if data[:2] != b'MZ' or int.from_bytes(data[8:10], 'little') * 16 != 0x300:
        raise ValueError('Expected WRJ MZ header')
    if data[OFFSET:OFFSET+len(OLD)] != OLD:
        raise ValueError('Classifier signature mismatch; already patched or unsupported version')
    return data[:OFFSET] + NEW + data[OFFSET+len(OLD):]


def apply():
    check_tree(GAME)
    files = ['KI.EXE', 'KI_light.EXE', 'KI_medium.EXE', 'KI_hard.EXE']
    changes = {name: ((GAME / name).read_bytes(), patch((GAME / name).read_bytes())) for name in files}
    backup = backup_dir(GAME.parent, 'wrj-decoder-backup-')
    report = {}
    for name, (old, new) in changes.items():
        shutil.copyfile(GAME / name, backup / name)
        report[name] = dict(before=hashlib.sha256(old).hexdigest(), after=hashlib.sha256(new).hexdigest(),
                            changed_offsets=[i for i, (a, b) in enumerate(zip(old, new)) if a != b])
    (backup / 'verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    for name, (_, new) in changes.items():
        child(GAME, name).write_bytes(new)
    print(backup)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--apply', action='store_true')
    actions.add_argument('--restore', type=Path)
    parser.add_argument('--game', type=Path, default=GAME, help='Working copy inside local/extracted/')
    args = parser.parse_args()
    GAME = check_tree(args.game)
    if args.restore:
        backup = check_tree(args.restore)
        report = json.loads((backup / 'verification.json').read_text(encoding='utf-8'))
        for name, row in report.items():
            if name not in ['KI.EXE', 'KI_light.EXE', 'KI_medium.EXE', 'KI_hard.EXE']:
                parser.error('Unexpected backup file: ' + name)
            require_hash(child(GAME, name), row['after'])
            require_hash(child(backup, name), row['before'])
        for name in report:
            shutil.copyfile(child(backup, name), child(GAME, name))
        print('Restored original executable classifiers; other files unchanged.')
    else:
        apply()
