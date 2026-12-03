"""Experimental bilingual WRJ test in a separate local/extracted working copy.

Original games are read-only. --apply and --restore only change the working copy.
"""
from pathlib import Path
from collections import defaultdict
import argparse
import hashlib
import json
import shutil
import struct

from wrj_workspace import ROOT, GAME, SOURCE, check_tree, child, stage, backup_dir, require_hash
CN = ROOT / 'local/binary/WDRAGON'


class Com:
    def __init__(self):
        self.code = bytearray()
        self.labels = {}
        self.fixups = []

    def emit(self, value):
        self.code.extend(bytes.fromhex(value))

    def label(self, name):
        self.labels[name] = len(self.code) + 0x100

    def addr(self, prefix, name):
        self.emit(prefix)
        self.fixups.append((len(self.code), name, False))
        self.emit('00 00')

    def jump(self, prefix, name):
        self.emit(prefix)
        self.fixups.append((len(self.code), name, True))
        self.emit('00 00')

    def finish(self):
        for offset, name, relative in self.fixups:
            value = self.labels[name] - (offset + 0x102) if relative else self.labels[name]
            struct.pack_into('<H', self.code, offset, value & 0xffff)
        return bytes(self.code)


def query(c, kind, target):
    c.emit('b8 00 50 bb ' + ('00 00 ba 10 08' if kind == 0 else '00 01 ba 10 10'))
    c.emit('33 ed cd 15')
    c.jump('0f 82', 'fail')
    c.addr('89 1e', target)
    c.addr('8c 06', target + '_seg')


def font_helpers():
    # Save SGM's two callbacks before installing the Chinese font provider.
    c = Com()
    query(c, 0, 'ascii')
    query(c, 1, 'double')
    c.emit('0e 1f')
    c.addr('ba', 'filename')
    c.emit('33 c9 b4 3c cd 21')
    c.jump('0f 82', 'fail')
    c.emit('8b d8')
    c.addr('ba', 'ascii')
    c.emit('b9 08 00 b4 40 cd 21')
    c.jump('0f 82', 'fail')
    c.emit('3d 08 00')
    c.jump('0f 85', 'fail')
    c.emit('b4 3e cd 21 b8 00 4c cd 21')
    c.label('fail')
    c.emit('b8 01 4c cd 21')
    for name in ['ascii', 'ascii_seg', 'double', 'double_seg']:
        c.label(name)
        c.emit('00 00')
    c.label('filename')
    c.code.extend(b'FONTKR.BIN\0')
    capture = c.finish()

    c = Com()
    c.emit('0e 1f')
    c.addr('ba', 'filename')
    c.emit('b8 00 3d cd 21')
    c.jump('0f 82', 'fail')
    c.emit('8b d8')
    c.addr('ba', 'ascii')
    c.emit('b9 08 00 b4 3f cd 21')
    c.jump('0f 82', 'fail')
    c.emit('3d 08 00')
    c.jump('0f 85', 'fail')
    c.emit('b4 3e cd 21')
    query(c, 1, 'chinese')
    c.emit('b8 15 35 cd 21')
    c.addr('89 1e', 'old')
    c.addr('8c 06', 'old_seg')
    c.emit('0e 1f')
    c.addr('ba', 'handler')
    c.emit('b8 15 25 cd 21')
    c.addr('ba', 'end')
    c.emit('83 c2 0f b1 04 d3 ea b8 00 31 cd 21')
    c.label('fail')
    c.emit('b8 01 4c cd 21')
    c.label('handler')
    c.emit('3d 00 50')
    c.jump('0f 85', 'chain')
    c.emit('83 fb 00')
    c.jump('0f 84', 'answer')
    c.emit('81 fb 00 01')
    c.jump('0f 85', 'chain')
    c.label('answer')
    c.emit('0e 07')
    c.addr('bb', 'dispatch')
    c.emit('b4 00 55 8b ec 83 66 06 fe 5d cf')
    c.label('chain')
    c.addr('2e ff 2e', 'old')
    c.label('dispatch')
    c.emit('80 fd 00')
    c.jump('0f 84', 'latin')
    c.emit('80 fd a1')
    c.jump('0f 82', 'korean')
    c.addr('2e ff 2e', 'chinese')
    c.label('korean')
    c.addr('2e ff 2e', 'double')
    c.label('latin')
    c.addr('2e ff 2e', 'ascii')
    for name in ['ascii', 'ascii_seg', 'double', 'double_seg', 'chinese', 'chinese_seg', 'old', 'old_seg']:
        c.label(name)
        c.emit('00 00')
    c.label('filename')
    c.code.extend(b'FONTKR.BIN\0')
    c.label('end')
    return capture, c.finish()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    global GAME
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--apply', action='store_true')
    actions.add_argument('--restore', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE, help='Read-only unlocalized Korean game')
    parser.add_argument('--game', type=Path, default=GAME, help='Working copy inside local/extracted/')
    args = parser.parse_args()
    GAME = check_tree(args.game)
    if args.restore:
        backup = check_tree(args.restore)
        report = json.loads((backup / 'verification.json').read_text(encoding='utf-8'))
        modified = [name for name, digest in report['after'].items()
                    if digest != report['before'].get(name)]
        for name in modified:
            if Path(name).name != name or sha(child(GAME, name).read_bytes()) != report['after'][name]:
                parser.error('A test file changed after installation; preserve it before restoring: ' + name)
            if name in report['before']:
                require_hash(child(backup / 'game', name), report['before'][name])
        for name in modified:
            if name in report['before']:
                shutil.copyfile(child(backup / 'game', name), child(GAME, name))
            else:
                child(GAME, name).unlink()
        print('Restored modified files; saves and other unmodified files were not touched.')
        return
    if not GAME.exists():
        stage(args.source, GAME)
    if (GAME / 'MIXFONT.COM').exists():
        parser.error('Chinese test already installed. Restore it before applying again.')
    backup = backup_dir(GAME.parent, 'wrj-zh-backup-')
    shutil.copytree(GAME, backup / 'game')
    before = {p.name: sha(p.read_bytes()) for p in GAME.iterdir() if p.is_file()}
    original = (GAME / 'SINARIO_original.DAT').read_bytes()
    chinese = (CN / 'SINARIO.DAT').read_bytes()
    current = bytearray((GAME / 'SINARIO.DAT').read_bytes())
    assert len(original) == len(chinese) == len(current) == 4 * 0x56c0
    # Slot correspondence is an experimental assumption. Exclude ambiguous names
    # and any name changed by the Hell mod relative to its bundled original.
    names = defaultdict(set)
    cities = defaultdict(set)
    for chapter in range(4):
        base = chapter * 0x56c0
        for i in range(127):
            offset = base + 0x42c0 + i * 32
            names[original[offset+2:offset+8]].add(chinese[offset+2:offset+8])
        for i in range(192):
            offset = base + 0x8c0 + i * 32
            if original[offset+8:offset+12] == chinese[offset+8:offset+12]:
                cities[original[offset+2:offset+8]].add(chinese[offset+2:offset+8])
    counts = dict(names=0, cities=0)
    changed = set()
    for chapter in range(4):
        base = chapter * 0x56c0
        for kind, table, total, fields, mapping in [('names', 0x42c0, 127, (2, 8), names), ('cities', 0x8c0, 192, (2,), cities)]:
            for i in range(total):
                record = base + table + i * 32
                for field in fields:
                    offset = record + field
                    name = bytes(current[offset:offset+6])
                    choices = mapping.get(name, set())
                    if len(choices) == 1 and name == original[offset:offset+6]:
                        current[offset:offset+6] = next(iter(choices))
                        changed.update(range(offset, offset+6))
                        counts[kind] += 1
    source = (GAME / 'SINARIO.DAT').read_bytes()
    assert all(a == b or i in changed for i, (a, b) in enumerate(zip(source, current)))
    (GAME / 'SINARIO.DAT').write_bytes(current)
    shutil.copyfile(CN / 'TALK.DAT', GAME / 'TALK.DAT')
    for name in ['END_S13.DAT', 'END_S14.DAT']:
        shutil.copyfile(CN / name, GAME / name)
    loader = (ROOT / 'local/extracted/WDRAGON/font-fix/STR.UNVERIFIED.EXE').read_bytes()
    assert sha(loader) == '26f790ad0c132f56080b6872b6d12bbf6f0f5166933ade45cac5bd756e7f4137'
    (GAME / 'ZHSTR.EXE').write_bytes(loader)
    capture, mixed = font_helpers()
    (GAME / 'CAPKR.COM').write_bytes(capture)
    (GAME / 'MIXFONT.COM').write_bytes(mixed)
    batch = '@echo off\nsgm -f garyo.fnt -tj >nul\nCAPKR.COM\nif errorlevel 1 goto fail\nZHSTR.EXE\nMIXFONT.COM\nif errorlevel 1 goto fail\nYNSOUND /A220 /I7\nYNVSHELL.COM\nYNSOUND /R\ngoto end\n:fail\necho Font setup failed. Restart DOSBox before retrying.\npause\n:end\n'
    (GAME / 'PLAY.BAT').write_bytes(batch.replace('\n', '\r\n').encode('ascii'))
    config = (CN / 'dosbox-x.conf').read_bytes()
    (GAME / 'dosbox-x.conf').write_bytes(config)
    emulator = ROOT / 'local/binary/doxbox-x/mingw-build/mingw/dosbox-x.exe'
    launcher = '@echo off\r\npushd "%~dp0"\r\n"' + str(emulator) + '" -defaultdir "%CD%" -conf "dosbox-x.conf"\r\npopd\r\n'
    (GAME / 'start.cmd').write_text(launcher, encoding='utf-8', newline='')
    for name in ['KI.EXE', 'KI_light.EXE', 'KI_medium.EXE', 'KI_hard.EXE', 'SAVE.DAT', 'BATTLE.MAP', 'MMAP.MAP', 'GRZ.BAT']:
        assert sha((GAME / name).read_bytes()) == before[name], name
    report = dict(backup=str(backup), changed_fields=counts, runtime_verified=False,
                  status='Experimental partial Chinese: dialogue and candidate name mappings; Korean UI retained.',
                  limitations=['Name mapping assumes bundled-original slot correspondence; not fully verified.',
                               'Chinese dialogue indices/control codes require runtime verification.',
                               'Chinese font loader previously failed alone; dual-font adapter is experimental.',
                               'Save files and alternate scenarios retain Korean text.',
                               'No gameplay executable or maps modified.'],
                  before=before, after={p.name: sha(p.read_bytes()) for p in GAME.iterdir() if p.is_file()})
    (backup / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(backup=str(backup), changed_fields=counts), ensure_ascii=False))


if __name__ == '__main__':
    main()
