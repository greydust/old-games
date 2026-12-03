"""Stage the complete language package and build an original-renderer UI sheet."""
from pathlib import Path
import json
import shutil
import struct
from localize_wrj_chinese import ROOT, GAME, OUT
from prepare_wrj_chinese_test import Com
from wrj_workspace import check_tree,stage,child,require_hash

TEST = ROOT/'local/extracted/WDRAGON/wrj-chinese-work/full-runtime'


def prepare():
    check_tree(TEST);check_tree(GAME);check_tree(OUT)
    TEST.mkdir(parents=True,exist_ok=True)
    folder=TEST/'game'
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    for relative,row in manifest.items():
        if not relative.startswith('_'):
            require_hash(child(OUT/'package',relative),row['after'])
            child(folder,relative)
    stage(GAME,folder)
    for relative,row in manifest.items():
        if not relative.startswith('_'):
            target=child(folder,relative);target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(child(OUT/'package',relative),target)
    rows=manifest['KI.EXE']['fields']
    selected=['系統選單','資料　儲存','畫面模式　','音樂聲　','戰略速度','戰術速度','結束遊戲　',
              '　 建言　人事　財政　編成　軍團　據點　武將　勢力 　',
              '據點名　生產力　上昇率　防災　城兵　內政官',
              '武將名　武術 統率 政治　　勢力　　　身分',
              '勢力名　武將　據點　首都　　國交　　外交官',
              '最高速','開始新遊戲']
    c=Com()
    c.emit('b8 12 00 cd 10 0e 1f')
    c.jump('e8','font_init')
    for i,text in enumerate(selected):
        row=next(row for row in rows if row['chinese']==text)
        c.emit('be '+struct.pack('<H',row['offset']-0x300).hex())
        c.emit('b8 00 0f bb '+struct.pack('<H',i*20).hex()+' ba 10 00')
        c.jump('e8','render')
    # Draw names and extra map locations from the localized scenario itself.
    c.addr('be','names')
    c.emit('b8 00 0f bb 50 01 ba 10 00')
    c.jump('e8','render')
    c.emit('0e 1f')
    c.addr('ba','filename');c.emit('33 c9 b4 3c cd 21');c.addr('a3','handle')
    for plane in range(4):
        c.emit('ba ce 03 b8 04 '+f'{plane:02x}'+' ef 1e b8 00 a0 8e d8 33 d2 b9 00 96')
        c.addr('2e 8b 1e','handle');c.emit('b4 40 cd 21 1f')
    c.addr('8b 1e','handle');c.emit('b4 3e cd 21 b8 03 00 cd 10 b8 00 4c cd 21')
    c.label('handle');c.emit('00 00')
    c.label('filename');c.code.extend(b'SCREEN.BIN\0')
    c.label('names');c.code.extend('高延優　乙巴素　劉屋句　遼東　臨渝關　牂牁'.encode('big5')+b'\0')
    c.labels['font_init']=0xf6f6;c.labels['render']=0xf6b2
    code=c.finish()
    assert len(code)<0x1800
    data=bytearray((folder/'KI.EXE').read_bytes())
    struct.pack_into('<H',data,6,0);struct.pack_into('<H',data,20,0x100)
    data[0x400:0x400+len(code)]=code
    (folder/'UISHEET.EXE').write_bytes(data)
    (folder/'TEST.BAT').write_bytes(b'@echo off\r\nsgm -f garyo.fnt -tj >nul\r\nCAPKR.COM\r\nZHSTR.EXE\r\nMIXFONT.COM\r\nUISHEET.EXE\r\n')
    config=(folder/'dosbox-x.conf').read_text(encoding='ascii').split('[autoexec]')[0]
    config+='[autoexec]\nmount c "'+str(folder)+'"\nc:\nCHCP 437\nTEST.BAT\nexit\n'
    (TEST/'ui.conf').write_text(config,encoding='ascii')
    print(TEST/'ui.conf')


def inspect():
    check_tree(TEST)
    from unpack_toco import png,EGA
    raw=(TEST/'game/SCREEN.BIN').read_bytes()
    assert len(raw)==153600
    pixels=bytearray(640*480)
    for y in range(480):
        for x in range(640):
            index=y*80+x//8
            pixels[y*640+x]=sum(((raw[p*38400+index]>>(7-x%8))&1)<<p for p in range(4))
    assert any(pixels)
    png(TEST/'ui.png',640,480,pixels,EGA)
    print(TEST/'ui.png')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect',action='store_true')
    parser.add_argument('--game',type=Path,default=GAME)
    parser.add_argument('--package-output',type=Path,default=OUT)
    parser.add_argument('--output',type=Path,default=TEST)
    args=parser.parse_args()
    GAME=check_tree(args.game);OUT=check_tree(args.package_output);TEST=check_tree(args.output)
    inspect() if args.inspect else prepare()
