import sys, os, json, re, unicodedata
sys.path.insert(0,'scripts'); sys.path.insert(0,'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from arabic_reshaper import ArabicReshaper
from bidi.algorithm import get_display

HARAKAT = re.compile('[' + chr(0x64b) + '-' + chr(0x652) + chr(0x670) + ']')
EMP_PATTERNS = ['ای‌ام‌پی','ای ام پی','ایم‌پی','ایام‌پی']
def strip_h(s): return HARAKAT.sub('', s)
def fix_emp(s):
    for p in EMP_PATTERNS: s = s.replace(p, 'پالس الکترومغناطیسی')
    return re.sub(r'\bEMP\b', 'پالس الکترومغناطیسی', s)
r = ArabicReshaper(configuration={'delete_harakat': False})
def shape_line(seg):
    return get_display(r.reshape(fix_emp(strip_h(seg)))) if seg.strip() else seg

# base = v33 LANGUAGE; ALL dub subtitle ids replaced with canonical fluent texts (dub == subtitle)
lb = read_bundle('work/output_pkg_v33/LANGUAGE/0001.BNDL')
lang, ents = parse_language(lb['entries'][0].chunks[0])
tmap = {e[0]: e for e in ents}
v33chars = set(''.join(e[1] for e in ents))

dub = json.load(open('scripts/dubbing/dub_texts.json', encoding='utf-8'))
winfo = json.load(open('work/output/wave_info_ext.json', encoding='utf-8'))
ids = list(json.load(open('scripts/dubbing/dub_texts.json', encoding='utf-8')).keys())
n = 0
for wid in ids:
    tid = winfo[wid]['text_id']
    fa = dub[wid].replace('«', '"').replace('»', '"').replace(chr(0x621), '').replace(chr(0x654), '').replace(chr(0x655), '')
    tmap[tid][1] = '\n'.join(shape_line(line).replace(chr(0x640), '') for line in fa.split('\n'))
    n += 1
print('all dub subtitle ids replaced:', n)

os.makedirs('work/output_pkg_v34/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v34/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})

lb2 = read_bundle('work/output_pkg_v34/LANGUAGE/0001.BNDL')
_, ents2 = parse_language(lb2['entries'][0].chunks[0])
newchars = set(''.join(e[1] for e in ents2)) - v33chars
print('new chars vs v33 (tofu risk):', sorted(hex(ord(c)) for c in newchars))
m2 = {e[0]: e[1] for e in ents2}
print('644543 logical:', unicodedata.normalize('NFKC', m2[644543][::-1]))
