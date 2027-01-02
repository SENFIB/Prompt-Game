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

def wrap_logical(txt, cap):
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
    return '\n'.join(lines)

info = json.load(open('work/output/wave_info.json', encoding='utf-8'))
speech_ids = {v['text_id'] for v in info.values()}
PUA = re.compile(r'[\uf000-\uf8ff]')
n_speech = n_ext = n_inter = 0
for sid in list(tmap):
    if sid not in shaped: continue
    lg = logical(sid)
    if sid in speech_ids:
        new = wrap_logical(fix_interceptor(lg), 40)
        if new != tmap[sid][1]:
            tmap[sid][1] = new; n_speech += 1
        continue
    # extended wrap for long flowing texts (not labels/credits/placeholders/icons)
    txt = fix_interceptor(lg)
    if (len(txt) > 55 and '{' not in txt and not PUA.search(txt)
            and not (743000 <= sid <= 744500) and sid < 1000000
            and (100000 <= sid < 600000 or 600000 <= sid < 1000000)):
        cap = 60 if sid < 600000 else 45
        new = wrap_logical(txt, cap)
        if new != tmap[sid][1]:
            tmap[sid][1] = new; n_ext += 1
        continue
    if txt != lg:  # interceptor fix only, preserve v23 segments/order
        segs = tmap[sid][1].split('\n')
        tmap[sid][1] = '\n'.join(shape_line(fix_interceptor(recover_seg(s))) if s.strip() else s for s in segs)
        n_inter += 1

for sid in (121013, 743034):
    tmap[sid][1] = shape_line(logical(sid) + ' — کاری از تیم اسمایرو (ESMAIRO)')

os.makedirs('work/output_pkg_v27/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v27/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})
print('speech wrapped:', n_speech, '| extended wrapped:', n_ext, '| interceptor-only:', n_inter)
_, ents2 = parse_language(read_bundle('work/output_pkg_v27/LANGUAGE/0001.BNDL')['entries'][0].chunks[0])
rem = [e[0] for e in ents2 if 'اینترسپت' in unicodedata.normalize('NFKC', e[1][::-1])]
print('remaining interceptor ids:', len(rem))
