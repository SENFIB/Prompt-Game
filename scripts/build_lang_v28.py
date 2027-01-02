import sys, os, json, re, unicodedata, zipfile
sys.path.insert(0,'scripts'); sys.path.insert(0,'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from arabic_reshaper import ArabicReshaper
from bidi.algorithm import get_display

HARAKAT = re.compile(r'[\u064b-\u0652\u0670]')
EMP_PATTERNS = ['ای‌ام‌پی','ای ام پی','ایم‌پی','ایام‌پی']
def strip_h(s): return HARAKAT.sub('', s)
def fix_emp(s):
    for p in EMP_PATTERNS: s = s.replace(p, 'پالس الکترومغناطیسی')
    return re.sub(r'\bEMP\b', 'پالس الکترومغناطیسی', s)
r = ArabicReshaper(configuration={'delete_harakat': False})
def shape_line(seg):
    return get_display(r.reshape(fix_emp(strip_h(seg)))) if seg.strip() else seg
def recover_seg(seg):
    return unicodedata.normalize('NFKC', seg[::-1])

z = zipfile.ZipFile('Persian_Dubbed_Game_v23.zip')
open('/tmp/lang_v23.bndl','wb').write(z.read('UI/LANGUAGE/0001.BNDL'))
lb = read_bundle('/tmp/lang_v23.bndl')
lang, ents = parse_language(lb['entries'][0].chunks[0])
tmap = {e[0]: e for e in ents}

shaped = {int(k): v for k, v in json.load(open('work/output/shaped_v19.json', encoding='utf-8')).items()}
display = {}
if os.path.exists('work/output/translations_v5_display.json'):
    display = {int(k): v for k, v in json.load(open('work/output/translations_v5_display.json', encoding='utf-8')).items()}
def logical(sid):
    if sid in shaped: return unicodedata.normalize('NFKC', shaped[sid][::-1])
    return display.get(sid, '')

def fix_interceptor(txt):
    txt = txt.replace('اینترسپتورها','ویژه‌ها').replace('اینترسپتور','ویژه')
    txt = txt.replace('اینترسپترها','ویژه‌ها').replace('اینترسپتر','ویژه')
    txt = re.sub(r'(?i)interceptors?', 'ویژه', txt)
    txt = re.sub(r'(?i)rotpecretni', 'ویژه', txt)
    txt = re.sub(r'اینترسپت\w*', 'ویژه', txt)
    return txt

def wrap_reversed(txt, cap):
    """Pre-wrap at natural width, then store lines REVERSED (game stacks \n lines bottom-up)."""
    lines = []
    for p in txt.split('\n'):
        if not p.strip():
            lines.append(''); continue
        cur = ''
        for w in p.split():
            cand = w if not cur else cur + ' ' + w
            if cur and len(cand) > cap:
                lines.append(shape_line(cur)); cur = w
            else:
                cur = cand
        if cur: lines.append(shape_line(cur))
    lines.reverse()
    return '\n'.join(lines)

info = json.load(open('work/output/wave_info_ext.json', encoding='utf-8'))
speech_ids = {v['text_id'] for v in info.values()}
PUA = re.compile(r'[\uf000-\uf8ff]')
n_speech = n_long = n_rev = n_inter = 0
for sid in list(tmap):
    if sid not in shaped: continue
    lg = logical(sid)
    txt = fix_interceptor(lg)
    if sid in speech_ids:
        new = wrap_reversed(txt, 40)
        if new != tmap[sid][1]:
            tmap[sid][1] = new; n_speech += 1
        continue
    flowing = (len(txt) > 55 and '{' not in txt and not PUA.search(txt)
               and sid < 1000000 and not (743000 <= sid <= 744500))
    if flowing:
        new = wrap_reversed(txt, 60 if sid < 600000 else 45)
        if new != tmap[sid][1]:
            tmap[sid][1] = new; n_long += 1
        continue
    segs = tmap[sid][1].split('\n')
    if txt != lg:
        segs = [shape_line(fix_interceptor(recover_seg(s))) if s.strip() else s for s in segs]
        n_inter += 1
    if 1 < len(segs) <= 20:
        segs.reverse()
        n_rev += 1
    tmap[sid][1] = '\n'.join(segs)

for sid in (121013, 743034):
    tmap[sid][1] = shape_line(logical(sid) + ' — کاری از تیم اسمایرو (ESMAIRO)')

os.makedirs('work/output_pkg_v28/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v28/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})
print('speech:', n_speech, '| long-flowing:', n_long, '| para-reversed:', n_rev, '| interceptor-only:', n_inter)
_, ents2 = parse_language(read_bundle('work/output_pkg_v28/LANGUAGE/0001.BNDL')['entries'][0].chunks[0])
rem = [e[0] for e in ents2 if 'اینترسپت' in unicodedata.normalize('NFKC', e[1][::-1])]
print('remaining interceptor ids:', len(rem))
