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

# base = v23 LANGUAGE untouched (normal storage, known-good glyphs)
z = zipfile.ZipFile('Persian_Dubbed_Game_v23.zip')
open('/tmp/lang_v23.bndl','wb').write(z.read('UI/LANGUAGE/0001.BNDL'))
lb = read_bundle('/tmp/lang_v23.bndl')
lang, ents = parse_language(lb['entries'][0].chunks[0])
tmap = {e[0]: e for e in ents}
v23chars = set(''.join(e[1] for e in ents))

shaped = {int(k): v for k, v in json.load(open('work/output/shaped_v19.json', encoding='utf-8')).items()}
def logical(sid):
    return unicodedata.normalize('NFKC', shaped[sid][::-1]) if sid in shaped else ''
def fix_interceptor(txt):
    txt = txt.replace('اینترسپتورها','ویژه‌ها').replace('اینترسپتور','ویژه')
    txt = txt.replace('اینترسپترها','ویژه‌ها').replace('اینترسپتر','ویژه')
    txt = re.sub(r'(?i)interceptors?', 'ویژه', txt)
    txt = re.sub(r'(?i)rotpecretni', 'ویژه', txt)
    txt = re.sub(r'اینترسپت\w*', 'ویژه', txt)
    return txt

# 1) interceptor -> ویژه (only affected ids, segment-preserving)
n1 = 0
for sid in list(tmap):
    if sid not in shaped: continue
    lg = logical(sid)
    if fix_interceptor(lg) == lg: continue
    segs = tmap[sid][1].split('\n')
    tmap[sid][1] = '\n'.join(shape_line(fix_interceptor(recover_seg(s))) if s.strip() else s for s in segs)
    n1 += 1
print('interceptor ids:', n1)

# 2) splash: ADD Esmairo on same line (nothing removed)
for sid in (121013, 743034):
    tmap[sid][1] = shape_line(logical(sid) + ' — کاری از تیم اسمایرو (ESMAIRO)')

# 3) visible English prompts -> Persian (icon-safe substring surgery on stored text)
def sub_persian(sid, en_sub, fa_text):
    cur = tmap[sid][1]
    if en_sub in cur:
        tmap[sid][1] = cur.replace(en_sub, shape_line(fa_text))
        return True
    return False
print('508988:', sub_persian(508988, 'LAUNCH\xa0MEDIA\xa0SELECT', 'انتخاب رسانه'))
print('508884:', sub_persian(508884, 'HELP', 'راهنما'))
print('349395:', sub_persian(349395, 'FRIENDS ONLINE', 'دوستان آنلاین'))

# 4) credits headers -> Persian (names stay)
HEADERS = {
 'FOR CRITERION':'برای کرایتریون','FOR CRITERION GAMES':'برای کرایتریون گیمز','FOR DICE':'برای دایس',
 'SEACREST COUNTY BUILT BY':'ساخته‌شده در شهرستان سیکرست',
 'CRITERION GAMES OPERATIONS AND LOCALIZATION BY':'عملیات و بومی‌سازی کرایتریون گیمز',
 'CRITERION GAMES SUPPORT':'پشتیبانی کرایتریون گیمز',
 'THANK YOU TO THE GOS GROUP':'با تشکر از گروه گاس',
 'THANK YOU TO THE REST OF THE EA IT ONLINE TEAM':'با تشکر از بقیه تیم آی‌تی آنلاین ای‌ای',
 'EA WEB PUBLISHING':'انتشار وب ای‌ای','EA IT ONLINE':'آی‌تی آنلاین ای‌ای','EA UK IT':'آی‌تی بریتانیا',
 'EA MUSIC LICENSING':'مجوز موسیقی ای‌ای','LICENSED MUSIC':'موسیقی دارای مجوز',
 'ORIGINAL MUSIC COMPOSERS':'آهنگسازان اصلی موسیقی',
 'VOICE OVER RECORDING STUDIO AND SOUND DESIGN':'استودیو ضبط صدا و طراحی صدا',
 'EXTERNAL GROUPS':'گروه‌های خارجی','REFERENCE RESEARCH':'تحقیقات مرجع','REFERENCE PHOTOGRAPHY':'عکاسی مرجع',
 'DIRECTED BY':'کارگردان','PRODUCED BY':'تهیه‌کننده','FRAMESTORE NY':'فریم‌استور نیویورک',
 'PRODUCTION AND VFX':'تولید و جلوه‌های ویژه',
}
n4 = 0
for sid in list(tmap):
    cur = tmap[sid][1]
    if not any(h in cur for h in HEADERS): continue
    new = cur
    for en_h, fa_h in sorted(HEADERS.items(), key=lambda kv: -len(kv[0])):
        if en_h in new: new = new.replace(en_h, shape_line(fa_h))
    if new != cur:
        tmap[sid][1] = new; n4 += 1
print('credits header ids:', n4)

os.makedirs('work/output_pkg_v29/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v29/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})
_, ents2 = parse_language(read_bundle('work/output_pkg_v29/LANGUAGE/0001.BNDL')['entries'][0].chunks[0])
newchars = set(''.join(e[1] for e in ents2)) - v23chars
print('new chars vs v23 (tofu risk):', sorted(hex(ord(c)) for c in newchars))
rem = [e[0] for e in ents2 if 'اینترسپت' in unicodedata.normalize('NFKC', e[1][::-1])]
print('remaining interceptor ids:', len(rem))
