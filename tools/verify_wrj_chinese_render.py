"""Build isolated DOSBox harnesses using WRJ's actual string-render routine.

No game originals are changed. Harness EXEs retain the original renderer but
replace the entrypoint, draw a known Big5 string, dump VGA planes, then exit.
"""
from pathlib import Path
import json
import shutil
import struct
from prepare_wrj_chinese_test import Com, ROOT, GAME
from fix_wrj_chinese_decoder import patch
from wrj_workspace import check_tree

OUT = ROOT / 'local/extracted/WDRAGON/wrj-chinese-work/decoder-render'
ORIGINAL = ROOT / 'local/extracted/WDRAGON/wrj-zh-backup-20261020-021346/game/KI.EXE'


def harness(data):
    c = Com()  # Entry at CS:0100, independent of the game's startup.
    c.emit('b8 12 00 cd 10 0e 1f')
    c.jump('e8', 'font_init')
    c.addr('be', 'text')
    c.emit('b8 00 0f bb 28 00 ba 28 00')
    c.jump('e8', 'render')
    c.emit('0e 1f')
    c.addr('ba', 'filename')
    c.emit('33 c9 b4 3c cd 21')
    c.addr('a3', 'handle')
    # Read each VGA plane through the graphics controller's read-map register.
    for plane in range(4):
        c.emit('ba ce 03 b8 04 ' + f'{plane:02x}' + ' ef')
        c.emit('1e b8 00 a0 8e d8 33 d2 b9 00 96')
        c.addr('2e 8b 1e', 'handle')
        c.emit('b4 40 cd 21 1f')
    c.addr('8b 1e', 'handle')
    c.emit('b4 3e cd 21 b8 03 00 cd 10 b8 00 4c cd 21')
    c.label('handle')
    c.emit('00 00')
    c.label('filename')
    c.code.extend(b'SCREEN.BIN\0')
    c.label('text')
    c.code.extend('臥龍傳　袁胤　曹操　劉備　北'.encode('big5') + b'\0')
    c.labels['font_init'] = 0xf6f6
    c.labels['render'] = 0xf6b2
    code = c.finish()
    result = bytearray(data)
    struct.pack_into('<H', result, 6, 0)  # The harness uses no static relocations.
    struct.pack_into('<H', result, 20, 0x100)
    result[0x400:0x400+len(code)] = code
    return result


def prepare():
    check_tree(OUT);check_tree(GAME)
    OUT.mkdir(parents=True,exist_ok=False)
    for label, exe in [('before', ORIGINAL.read_bytes()), ('after', patch(ORIGINAL.read_bytes()))]:
        folder = OUT / label
        folder.mkdir()
        for name in ['SGM.COM', 'GARYO.FNT', 'CAPKR.COM', 'MIXFONT.COM', 'ZHSTR.EXE', 'END_S13.DAT', 'END_S14.DAT']:
            shutil.copyfile(GAME / name, folder / name)
        (folder / 'RENDER.EXE').write_bytes(harness(exe))
        (folder / 'TEST.BAT').write_bytes(b'@echo off\r\nsgm -f garyo.fnt -tj >nul\r\nCAPKR.COM\r\nZHSTR.EXE\r\nMIXFONT.COM\r\nRENDER.EXE\r\n')
        config = '[sdl]\noutput=surface\n[cpu]\ncore=normal\n[dosv]\ndosv=off\n[dos]\ncountry=1,437\n[ttf]\nautodbcs=false\ndosvfunc=false\n[autoexec]\nmount c "' + str(folder) + '"\nc:\nCHCP 437\nTEST.BAT\nexit\n'
        (OUT / (label+'.conf')).write_text(config, encoding='ascii')
    print(OUT)


def inspect():
    check_tree(OUT)
    from unpack_toco import png, EGA
    for label in ['before', 'after']:
        raw = (OUT / label / 'SCREEN.BIN').read_bytes()
        assert len(raw) == 4 * 38400, (label, len(raw))
        pixels = bytearray(640*480)
        for y in range(480):
            for x in range(640):
                index = y*80+x//8
                color = sum(((raw[p*38400+index] >> (7-x%8)) & 1) << p for p in range(4))
                pixels[y*640+x] = color
        png(OUT / (label+'.png'), 640, 480, pixels, EGA)
    print('Saved before/after renderer images.')


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect',action='store_true')
    parser.add_argument('--game',type=Path,default=GAME)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--original',type=Path,default=ORIGINAL,help='Read-only unpatched KI.EXE')
    args=parser.parse_args()
    GAME=check_tree(args.game);OUT=check_tree(args.output);ORIGINAL=args.original.resolve()
    inspect() if args.inspect else prepare()
