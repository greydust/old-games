"""Exercise WRJ staging/apply/restore without writing any original game file."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from wrj_workspace import ROOT, SOURCE, writable, child
from fix_wrj_chinese_decoder import patch, OFFSET, OLD, NEW
from wrj_text import encode, decode


def hashes(folder):
    return {p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob('*') if p.is_file()}


def verify():
    results=ROOT/'local/extracted/WDRAGON/workspace-validation'
    results.mkdir(parents=True,exist_ok=True)
    run=writable(Path(tempfile.mkdtemp(prefix='run-',dir=results)))
    baseline=ROOT/'local/extracted/WDRAGON/wrj-zh-backup-20261020-021346/game'
    cn=ROOT/'local/binary/WDRAGON'
    sources=[SOURCE,cn,baseline,ROOT/'local/binary/Dragon hydeeric2002 ptt']
    before={str(p):hashes(p) for p in sources}
    checks=[]
    def command(tool,*args,ok=True,optimize=False):
        result=subprocess.run([sys.executable,*(['-O'] if optimize else []),str(ROOT/'tools'/tool),*map(str,args)],
                              cwd=ROOT,env=dict(os.environ,PYTHONIOENCODING='utf-8'),capture_output=True,encoding='utf-8')
        log=run/f'{len(checks):02d}-{tool}.log'
        log.write_text(result.stdout+result.stderr,encoding='utf-8')
        if (result.returncode==0)!=ok:
            raise AssertionError(f'{tool}: unexpected exit {result.returncode}\n{result.stdout}\n{result.stderr}')
        checks.append(dict(tool=tool,args=list(map(str,args)),passed=True,expected_success=ok))
        return result
    # Refusals must remain active with Python assertions disabled.
    for tool in ['prepare_wrj_chinese_test.py','fix_wrj_chinese_decoder.py','localize_wrj_chinese.py']:
        command(tool,'--apply','--game',SOURCE,ok=False,optimize=True)
        command(tool,'--restore',run/'missing','--game',SOURCE,ok=False)
    for tool in ['verify_wrj_chinese_render.py','verify_wrj_full_chinese.py']:
        command(tool,'--output',SOURCE,ok=False)
    for path in [SOURCE,ROOT/'tools',ROOT/'local/extracted']:
        try:writable(path)
        except ValueError:pass
        else:raise AssertionError(f'Unsafe output accepted: {path}')
    for name in ['../escape','C:/escape','C:escape','/escape']:
        try:child(run,name)
        except ValueError:pass
        else:raise AssertionError(f'Manifest traversal accepted: {name}')
    original=bytearray(OFFSET+len(OLD));original[:2]=b'MZ';original[8:10]=(0x30).to_bytes(2,'little')
    original[OFFSET:]=OLD
    updated=patch(bytes(original))
    assert updated[:OFFSET]==original[:OFFSET] and updated[OFFSET:]==NEW
    try:patch(updated)
    except ValueError:pass
    else:raise AssertionError('Already patched executable accepted')
    assert decode(b'\x81\x40')=='　'
    assert decode(encode('군주 曹操'))=='군주 曹操'
    try:decode(b'\x81')
    except UnicodeError:pass
    else:raise AssertionError('Truncated font code accepted')

    game=run/'game';package=run/'package-build'
    command('prepare_wrj_chinese_test.py','--apply','--source',baseline,'--game',game)
    partial=hashes(game)
    command('fix_wrj_chinese_decoder.py','--apply','--game',game)
    decoder_backup=sorted(run.glob('wrj-decoder-backup-*'))[-1]
    command('fix_wrj_chinese_decoder.py','--restore',decoder_backup,'--game',game)
    assert hashes(game)==partial
    command('fix_wrj_chinese_decoder.py','--apply','--game',game)
    before_full=hashes(game)
    command('localize_wrj_chinese.py','--game',game,'--output',package,'--original',baseline)
    command('localize_wrj_chinese.py','--apply','--game',game,'--output',package)
    command('localize_wrj_chinese.py','--verify','--game',game,'--output',package,'--original',baseline)
    verification=json.loads((package/'verification.json').read_text('utf-8'))
    assert verification['original_renderer_ui_verified'] is False
    command('verify_wrj_chinese_render.py','--game',game,'--output',run/'decoder-render')
    command('verify_wrj_full_chinese.py','--game',game,'--package-output',package,'--output',run/'full-runtime')
    # An edited save must stop restoration before any localized files are overwritten.
    full_backup=sorted(package.glob('backup-*'))[-1]
    save=(game/'SAVE.DAT').read_bytes();(game/'SAVE.DAT').write_bytes(save+b'progress')
    with_progress=hashes(game)
    command('localize_wrj_chinese.py','--restore',full_backup,'--game',game,'--output',package,ok=False)
    assert hashes(game)==with_progress
    (game/'SAVE.DAT').write_bytes(save)
    command('localize_wrj_chinese.py','--restore',full_backup,'--game',game,'--output',package)
    assert hashes(game)==before_full
    decoder_backup=sorted(run.glob('wrj-decoder-backup-*'))[-1]
    command('fix_wrj_chinese_decoder.py','--restore',decoder_backup,'--game',game)
    first_backup=sorted(run.glob('wrj-zh-backup-*'))[-1]
    (game/'KEEP.TXT').write_bytes(b'unrelated file')
    command('prepare_wrj_chinese_test.py','--restore',first_backup,'--game',game)
    assert (game/'KEEP.TXT').read_bytes()==b'unrelated file'
    assert {k:v for k,v in hashes(game).items() if k!='KEEP.TXT'}==hashes(baseline)
    assert before=={str(p):hashes(p) for p in sources},'Read-only source files changed'
    report=dict(passed=True,commands=checks,source_files_unchanged=sum(map(len,before.values())),
                full_translation=verification,runtime_retested=False)
    (run/'checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(passed=True,commands=len(checks),source_files_unchanged=report['source_files_unchanged'],
                         translated_fields=verification['translated_fields'],evidence=str(run)),ensure_ascii=False))


if __name__=='__main__':verify()
