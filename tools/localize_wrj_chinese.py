"""Prepare Chinese resources and apply them to an extracted WRJ working copy.

Language changes are built in local/extracted first. This tool never patches
arbitrary code-looking byte sequences. UI offsets are explicit, length checked,
and validated against decoded Korean text. Original game directories are read-only.
"""
from pathlib import Path
from collections import defaultdict
import argparse
import hashlib
import json
import shutil
import struct
from wrj_text import decode
from wrj_workspace import ROOT, GAME, check_tree, child, backup_dir, require_hash

CLEAN = ROOT / 'local/binary/Dragon hydeeric2002 ptt/dragon'
BASE = ROOT / 'local/binary/Dragon hydeeric2002 ptt/原劇本/SINARIO.DAT'
ORIGINAL = ROOT / 'local/extracted/WDRAGON/wrj-zh-backup-20261020-021346/game'
OUT = ROOT / 'local/extracted/WDRAGON/wrj-chinese-work/package-build'

WORDS = {
 '군주':'君主', '수도':'首都', '군사':'軍師', '신뢰도':'信賴度', '자금':'資金',
 '예비병':'預備兵', '수입':'收入', '지출':'支出', '금월말':'本月底', '내월':'下月',
 '세율':'稅率', '징병수':'徵兵數', 'ＳＹＳＴＥＭ ＭＥＮＵ':'系統選單',
 '데이터　저장':'資料　儲存', '화면모드　':'畫面模式　', '사운드　':'音樂聲　',
 '전략속도':'戰略速度', '전술속도':'戰術速度', '게임종료　':'結束遊戲　',
 ' ＯＫ ':' 確定 ', '성병사':'城兵數', '생산력':'生產力', '상승치':'上昇值',
 '방재치':'防災值', '장군':'武將', '총병력':'總兵力', '사기치':'士氣值',
 '대장':'主將', '선봉':'先鋒', '좌익':'左翼', '우익':'右翼', '좌비':'左備', '우비':'右備',
 '예비병수':'預備兵數', '결 정':'確 定', '년　월　일':'年　月　日', 'ＹＥＳ':'是', 'Ｎ　Ｏ':'否',
 '수　도':'首　都', '장군수':'武將數', '거점수':'據點數', '작성':'設定', '결정':'確定',
 '군사명':'軍師名', '호칭　':'稱號　', '앞페이지　▲':'上一頁　　▲', '뒷페이지　▼':'下一頁　　▼',
 '전 ▲':'前 ▲', '후 ▼':'後 ▼', '　가　나　다　라　마　바　사　아　자　차　':'　甲　乙　丙　丁　戊　己　庚　辛　壬　癸　',
 '세력일람':'勢力一覽', '１６색':'十六色', ' 액정 ':' 液晶 ', 'ＯＦＦ':'關閉',
 'TYPE 1':'類型１', 'TYPE 2':'類型２', 'TYPE 3':'類型３', 'TYPE 4':'類型４',
 '최고속':'最高速', ' 고속 ':' 高速 ', ' 보통 ':' 普通 ', ' 저속 ':' 低速 ', '최저속':'最低速',
 '　 진언　인사　재정　편성　군단　거점　장군　세력 　':'　 建言　人事　財政　編成　軍團　據點　武將　勢力 　',
 '장군명　총병력　사기치 현재위치 목표거점':'武將名　總兵力　士氣值 現在位置 目標據點',
 '행군중':'行軍中', '거점명　생산력　상승률　방재　성군　내정관':'據點名　生產力　上昇率　防災　城兵　內政官',
 '장군명　무술 통솔 정치　　세력　　　신분':'武將名　武術 統率 政治　　勢力　　　身分',
 '－－－군단장내정관외교관포로　군주　':'－－－軍團長內政官外交官俘虜　君主　',
 '세력명　장군　거점　수도　　국교　　외교관':'勢力名　武將　據點　首都　　國交　　外交官',
 '교전　':'交戰　', '최악　':'最惡　', '험악　':'險惡　', '보통　':'普通　', '양호　':'良好　', '친밀　':'親密　',
 '세력명　군사명　　장군　거점　　수도':'勢力名　軍師名　　武將　據點　　首都',
 '대도시중도시소도시관문　전쟁터수도　중립　':'大都市中都市小都市關門　戰場　首都　中立　',
 '　월　일':'　月　日', '문강도':'門強度', '대　　　전투육상　해상　':'隊　　　戰鬥陸戰　海戰　',
 'ＮＥＷ　ＧＡＭＥ　':'開始新遊戲',
 '빈공간이　부족합니다（약　５６０ＫＢ　필요합니다）':'記憶體空間不足　（約需５６０ＫＢ）',
 '마우스　드라이버가　없습니다　':'未安裝滑鼠驅動程式　',
}

# Historical additions verified in the Korean History Database; names are kept
# distinct from the Chinese-base characters whose slots they replaced.
ADDED_NAMES = {'고연우':'高延優', '을파소':'乙巴素', '유옥구':'劉屋句', '밀우':'密友',
               '유유':'紐由', '고우루':'高優婁', '관구검':'毌丘儉'}
EXTRA_NAMES = {'곽가':'郭嘉', '괴월':'蒯越', '김선':'金旋', '도겸':'陶謙', '동탁':'董卓',
 '손견':'孫堅', '신탐':'申耽', '양봉':'楊奉', '양추':'楊秋', '엄여':'嚴輿', '왕준':'王濬',
 '유랑':'劉琅', '유종':'劉琮', '유현':'劉賢', '육항':'陸抗', '이엄':'李嚴', '이유':'李儒',
 '장노':'張魯', '장막':'張邈', '장수':'張繡', '장요':'張遼', '제갈조':'諸葛肇', '조표':'曹彪',
 '진교':'陳矯', '한복':'韓馥', '한부':'韓福', '화웅':'華雄', '장대호':'張大虎',
 '영포':'英布', '유포':'劉？', '곽찬':'郭？', '기영':'騎？', '엄만':'嚴？', '이희':'李？',
 '적소':'翟？', '징흥':'徵？', '태모':'太？'}
EXTRA_NAMES.update({'조창':'曹彰','염포':'閻圃','장포':'張苞','공명':'孔明','중달':'仲達',
 '서원직':'徐元直','마맹기':'馬孟起','여봉선':'呂奉先','방영명':'龐令明','원본초':'袁本初',
 '유경승':'劉景升','정중덕':'程仲德','법효직':'法孝直','순문약':'荀文若','유현덕':'劉玄德',
 '노자경':'魯子敬','조자렴':'曹子廉','황한승':'黃漢升','동중영':'董仲穎','서공명':'徐公明',
 '정덕모':'程德謀','유계옥':'劉季玉','곽봉효':'郭奉孝','장문원':'張文遠','황공복':'黃公覆',
 '조자룡':'趙子龍','방사원':'龐士元','여자명':'呂子明','육백언':'陸伯言','손문대':'孫文臺',
 '강백약':'姜伯約','허중강':'許仲康','위문장':'魏文長','원공로':'袁公路','손백부':'孫伯符',
 '조맹덕':'曹孟德','관운장':'關雲長','주공근':'周公瑾','조자단':'曹子丹','장익덕':'張翼德',
 '순공달':'荀公達','감흥패':'甘興霸','손중모':'孫仲謀','조자효':'曹子孝','순얇달':'荀公達'})
# These misspellings are identified by the original portrait and matching
# ability/proficiency/graphic fields, rather than by guessing their sounds.
EXTRA_NAMES.update({'곽찬':'郭汜','유포':'劉表','엄만':'嚴顏','태모':'蔡瑁',
                    '징흥':'蔣欽','이희':'李恢','적소':'郝昭','기영':'紀靈',
                    '유랑':'劉璋','한부':'韓遂','제갈조':'諸葛瑾'})
CITY_EXTRAS = {'요동':'遼東','임유관':'臨渝關','삭방':'朔方','상관':'上關','비사성':'卑沙城',
 '무위관':'武威關','영주관':'靈州關','동래':'東萊','제남':'濟南','계교':'界橋','안정':'安定',
 '한하':'漢夏','장가':'牂牁','교지':'交趾'}
TITLE_PHRASES = {'동탁，　소제를　폐하다':'董卓廢少帝', '여포，　죽음이···':'呂布歸天',
 '적벽대전':'赤壁大戰','가자！　촉의　대지에':'進軍蜀地','삼고초려　그　후···':'三顧茅廬之後',
 '유선，　즉위하다':'劉禪即位','형주쟁탈전':'荊州爭奪戰','유비，　한중왕에···':'劉備進位漢中王'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fit(text, length):
    data = text.encode('big5')
    if len(data) > length:
        raise ValueError((text, len(data), length))
    return data + '　'.encode('big5') * ((length-len(data))//2) + b' ' * ((length-len(data))%2)


def localize_exe(data):
    result = bytearray(data)
    spans = []
    def replace(start, length, expected=None):
        old = data[start:start+length]
        korean = decode(old)
        if expected is not None:
            assert korean == expected, (hex(start), korean, expected)
        text = WORDS.get(korean, korean)
        assert not any('\uac00' <= c <= '\ud7a3' for c in text), (hex(start), korean)
        result[start:start+length] = fit(text, length)
        spans.append(dict(offset=start, length=length, korean=korean, chinese=text))
    pos = 0x19da
    while pos < 0x1b9a:
        end = data.index(0, pos)
        replace(pos, end-pos)
        pos = end+1
    for start, length in [(0x1c72,50),(0x1ca7,30),(0x5f02,8),(0x6300,6),(0x6307,6),(0x630e,6),
                          (0x6315,6),(0x631c,6),(0x6323,6),(0x632a,6),(0x6331,6),(0x6338,6),
                          (0x633f,6),(0x6346,6),(0x634d,6),(0x647f,52),(0x73ea,40),(0x7465,6),
                          (0x7676,42),(0x784e,40),(0x78a2,36),(0x7aec,42),
                          (0x7b42,6),(0x7b49,6),(0x7b50,6),(0x7b57,6),(0x7b5e,6),(0x7b65,6),
                          (0x7dc4,36),(0x80f3,42),(0x9b7c,8),(0x9b8c,18),(0xc6c3,6),(0xd716,24)]:
        replace(start, length)
    # Placeholder rows contain the Korean font's dash and space cells as well.
    for start in [0x7413,0x76a1,0x7877,0x7b17,0x7de9]:
        end = data.index(0,start)
        try:
            text = decode(data[start:end])
            if set(text) <= set('－　 -'):
                replace(start,end-start)
        except (UnicodeError, ValueError):
            pass
    allowed = set(i for row in spans for i in range(row['offset'],row['offset']+row['length']))
    assert len(result) == len(data)
    assert all(a == b or i in allowed for i,(a,b) in enumerate(zip(data,result)))
    return bytes(result), spans


def mappings():
    cn = BASE.read_bytes()
    kr = (ORIGINAL/'SINARIO_original.DAT').read_bytes()
    names = defaultdict(set)
    cities = defaultdict(set)
    coords = {}
    for chapter in range(4):
        base = chapter*0x56c0
        for i in range(128):
            o=base+0x42c2+i*32
            names[decode(kr[o:o+6]).strip('　\0 ')].add(cn[o:o+6].decode('big5').strip('　\0 '))
        for i in range(192):
            o=base+0x8c2+i*32
            coords[cn[o+6:o+10]]=cn[o:o+6].decode('big5').strip('　\0 ')
    for i in range(192):
        o=0x8c2+i*32
        name=decode(kr[o:o+6]).strip('　\0 ')
        if kr[o+6:o+10] in coords:
            cities[name].add(coords[kr[o+6:o+10]])
    return names,cities,coords


def localize_scenario(data, name_map, city_map, coords):
    result=bytearray(data)
    changes=[]
    def field(offset, length, translation, source):
        result[offset:offset+length]=fit(translation,length)
        changes.append(dict(offset=offset,length=length,korean=source,chinese=translation))
    for chapter in range(4):
        base=chapter*0x56c0
        title=data[base+64:base+128].split(b'\0')[0]
        if title and title[0]<0xa1:
            decoded=decode(title).strip('　 ')
            number,phrase=decoded.split('장．　',1)
            translated='第'+number+'章．　'+TITLE_PHRASES[phrase.strip('　 ')]
            raw=translated.encode('big5')
            result[base+64:base+128]=raw+b'\0'*(64-len(raw))
            changes.append(dict(offset=base+64,length=64,korean=decoded,chinese=translated))
        for i in range(192):
            o=base+0x8c2+i*32
            raw=data[o:o+6]
            if raw[0]>=0xa1 or not raw.strip(b'\0 '):continue
            decoded=decode(raw).strip('　\0 ')
            # Coordinates disambiguate duplicate Korean names such as 낙성.
            translated=coords.get(data[o+6:o+10])
            if translated is None:
                choices=city_map.get(decoded,set())
                translated=next(iter(choices)) if len(choices)==1 else CITY_EXTRAS[decoded]
            field(o,6,translated,decoded)
        for i in range(128):
            for add in [2,8]:
                o=base+0x42c0+i*32+add
                raw=data[o:o+6]
                if raw[0]>=0xa1 or not raw.strip(b'\0 '):continue
                decoded=decode(raw).strip('　\0 ')
                choices=name_map.get(decoded,set())
                if decoded in ADDED_NAMES:translated=ADDED_NAMES[decoded]
                elif len(choices)==1:translated=next(iter(choices))
                elif decoded in EXTRA_NAMES:translated=EXTRA_NAMES[decoded]
                else:raise ValueError(('Unknown character',decoded,hex(o)))
                field(o,6,translated,decoded)
    allowed=set(i for row in changes for i in range(row['offset'],row['offset']+row['length']))
    assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(data,result)))
    return bytes(result),changes


def build():
    check_tree(GAME);check_tree(OUT)
    assert not list(OUT.glob('backup-*')), 'Package was applied; preserve its manifest.'
    OUT.mkdir(parents=True,exist_ok=True)
    package=OUT/'package'
    package.mkdir(exist_ok=True)
    report={}
    names,cities,coords=mappings()
    files=[GAME/'SINARIO.DAT',GAME/'SINARIO_original.DAT',GAME/'SAVE.DAT']
    files+=sorted((GAME/'new sinario').glob('*.dat'))
    for file in files:
        data=file.read_bytes()
        assert len(data)==88832,file
        result,changes=localize_scenario(data,names,cities,coords)
        relative=file.relative_to(GAME)
        target=package/relative;target.parent.mkdir(exist_ok=True,parents=True);target.write_bytes(result)
        report[str(relative)]=dict(before=sha(data),after=sha(result),fields=changes)
    for name in ['KI.EXE','KI_light.EXE','KI_medium.EXE','KI_hard.EXE']:
        data=(GAME/name).read_bytes();result,spans=localize_exe(data)
        (package/name).write_bytes(result)
        report[name]=dict(before=sha(data),after=sha(result),fields=spans)
    # Chinese visual resources and presentation programs, never maps or portraits.
    visuals=['D7OPEN.EXE','D7END.EXE','D7OVER.EXE','GAMEOVER.DAT','ICONGRF.DAT','TALK.DAT']
    visuals += [f'OPEN_S{i}.DAT' for i in range(1,7)] + [f'END_S{i}.DAT' for i in range(1,13)]
    for name in visuals:
        before=(GAME/name).read_bytes();after=(CLEAN/name).read_bytes()
        (package/name).write_bytes(after)
        report[name]=dict(before=sha(before),after=sha(after),source=str(CLEAN/name))
    report['_notes']=dict(unverified_names={k:v for k,v in EXTRA_NAMES.items() if '？' in v},
                         unverified_cities={'영주관':'靈州關（中文譯名待考，非已確認原始中文設定）'},
                         exclusions='Third-party editors, Korean manuals, and captured web pages are not game runtime resources.',
                         historical_sources=[
                             'https://db.history.go.kr/common/compareViewer.do?levelId=sg_045r_0050_0020&type=ancient',
                             'https://db.history.go.kr/item/compareViewer.do?levelId=sg_016_0040_0070',
                             'https://db.history.go.kr/common/compareViewer.do?levelId=sg_017r_0020_0150&type=ancient'])
    (OUT/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Prepared',len(report)-1,'files in',package)


def apply():
    check_tree(GAME);check_tree(OUT)
    report=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    for relative,row in report.items():
        if relative.startswith('_'):continue
        require_hash(child(GAME,relative),row['before'])
        require_hash(child(OUT/'package',relative),row['after'])
    backup=backup_dir(OUT,'backup-')
    for relative,row in report.items():
        if relative.startswith('_'):continue
        target=child(backup,relative);target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(child(GAME,relative),target)
    shutil.copyfile(OUT/'manifest.json',backup/'manifest.json')
    for relative,row in report.items():
        if not relative.startswith('_'):shutil.copyfile(child(OUT/'package',relative),child(GAME,relative))
    print('Applied Chinese game resources. Backup:',backup)


def restore(backup):
    check_tree(GAME);check_tree(OUT)
    backup=check_tree(backup)
    if backup.parent!=OUT.resolve() or not backup.name.startswith('backup-'):
        raise ValueError('Backup must belong to this package output directory')
    report=json.loads((backup/'manifest.json').read_text(encoding='utf-8'))
    for relative,row in report.items():
        if relative.startswith('_'):continue
        require_hash(child(GAME,relative),row['after'])
        require_hash(child(backup,relative),row['before'])
    for relative,row in report.items():
        if not relative.startswith('_'):shutil.copyfile(child(backup,relative),child(GAME,relative))
    print('Restored files from',backup)


def verify():
    check_tree(GAME);check_tree(OUT)
    report=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    backup=sorted(OUT.glob('backup-*'))[-1]
    chars=set()
    fields=0
    for relative,row in report.items():
        if relative.startswith('_'):continue
        current=(GAME/relative).read_bytes()
        previous=(backup/relative).read_bytes()
        assert sha(current)==row['after'],relative
        assert sha(previous)==row['before'],relative
        if 'fields' in row:
            allowed=set(i for field in row['fields'] for i in range(field['offset'],field['offset']+field['length']))
            assert len(current)==len(previous)
            assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(previous,current))),relative
            for field in row['fields']:
                chars.update(field['chinese']);fields+=1
                start,length=field['offset'],field['length']
                decoded=current[start:start+length].split(b'\0')[0].decode('big5')
                assert not any('\uac00'<=c<='\ud7a3' for c in decoded)
    def talks(folder):
        data=(folder/'TALK.DAT').read_bytes();index=struct.unpack_from('<1024H',data)
        return [data[p:min([v for v in index if v>p]+[len(data)])] if p else b'' for p in index]
    def controls(data):
        result=[];pos=0
        while pos<len(data):
            if data[pos]>=128:pos+=2
            else:
                if 0<data[pos]<32:result.append(data[pos])
                pos+=1
        return result
    original_talk=talks(ORIGINAL);chinese_talk=talks(GAME)
    assert len(original_talk)==len(chinese_talk)==1024
    assert all(controls(a)==controls(b) for a,b in zip(original_talk,chinese_talk))
    # The original Traditional Chinese dialogue uses CP950 F9D8 (裏).
    for line in chinese_talk:chars.update(line.decode('cp950'))
    font=(GAME/'END_S13.DAT').read_bytes()
    missing=[]
    for char in chars:
        if ord(char)<128 or char=='　':continue
        high,low=char.encode('cp950')
        index=(high-0xa1)*157 if high<0xa4 else (high-0xa4)*157+408 if high<0xc9 else (high-0xc9)*157+5809
        index+=low-0x40-(0x22 if low>0x7e else 0)
        glyph=font[index*30:index*30+30]
        if len(glyph)!=30 or not any(glyph):missing.append(char)
    assert not missing,missing
    preserved=['BATTLE.MAP','MMAP.MAP','MMAP.MCH','MMAP.MDL','KAOGRF.DAT','BATTLE.DAT','BATTLE.MDL','BATTLE.SCH']
    assert all((GAME/name).read_bytes()==(ORIGINAL/name).read_bytes() for name in preserved)
    result=dict(installed_files=len(report)-1,translated_fields=fields,characters_with_glyphs=len(chars),
                talk_indices=1024,non_null_talk_controls_preserved=True,
                gameplay_and_scenario_bytes_outside_text_unchanged=True,
                unchanged_maps_portraits_and_battle_resources=preserved,
                original_renderer_ui_verified=False,full_playthrough_verified=False,
                backup=str(backup),unverified_cities=report['_notes']['unverified_cities'])
    (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument('--apply',action='store_true')
    actions.add_argument('--restore',type=Path)
    actions.add_argument('--verify',action='store_true')
    parser.add_argument('--game',type=Path,default=GAME,help='Working copy inside local/extracted/')
    parser.add_argument('--output',type=Path,default=OUT,help='Package and backups inside local/extracted/')
    parser.add_argument('--original',type=Path,default=ORIGINAL,help='Read-only unlocalized Korean baseline')
    args=parser.parse_args()
    GAME=check_tree(args.game);OUT=check_tree(args.output);ORIGINAL=args.original.resolve()
    if args.restore:restore(args.restore)
    elif args.verify:verify()
    elif args.apply:apply()
    else:build()
