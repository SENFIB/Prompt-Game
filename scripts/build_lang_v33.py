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
def shape_text(fa):
    fa = fa.replace('«', '"').replace('»', '"').replace(chr(0x621), '')
    return '\n'.join(shape_line(line).replace(chr(0x640), '') for line in fa.split('\n'))

# base = v32 LANGUAGE
lb = read_bundle('work/output_pkg_v32/LANGUAGE/0001.BNDL')
lang, ents = parse_language(lb['entries'][0].chunks[0])
tmap = {e[0]: e for e in ents}
v32chars = set(''.join(e[1] for e in ents))
orig = read_bundle('dropbox/0001.BNDL'); _, oe = parse_language(orig['entries'][0].chunks[0])
om = {x[0]: x[1] for x in oe}

# A) dispatch subtitles (fluent wording, identical to dub)
dub = json.load(open('scripts/dubbing/dub_texts.json', encoding='utf-8'))
winfo = json.load(open('work/output/wave_info_ext.json', encoding='utf-8'))
ids = json.load(open('scripts/dubbing/dispatch_wave_ids.json', encoding='utf-8'))
nA = 0
for wid in ids:
    tid = winfo[wid]['text_id']
    tmap[tid][1] = shape_text(dub[wid]); nA += 1
print('dispatch subtitles:', nA)

# B) full-text leftovers (trademark / copyright / UGC / accept / loading)
extra = {int(k): v for k, v in json.load(open('work/legal_extra_v33.json', encoding='utf-8')).items()}
for sid, fa in extra.items():
    tmap[sid][1] = shape_text(fa)
print('full-text replacements:', len(extra))

# C) credits headers: icon-safe substring surgery on stored text
HEADERS = {
 'ADDITIONAL CONTENT CREATED BY':'محتوای اضافی ساخته‌شده توسط',
 'ADDITIONAL SUPPORT':'پشتیبانی اضافی',
 'AUDIO CREATED BY':'صدا ساخته‌شده توسط',
 'AUTOLOG CREATED BY':'اتولوگ ساخته‌شده توسط',
 'CARS CRAFTED BY':'خودروها ساخته‌شده توسط',
 'CINEMATICS CREATED BY':'سینماتیک‌ها ساخته‌شده توسط',
 'CORE CRITERION ENGINEERING':'مهندسی اصلی کرایتریون',
 'CRITERION CATERING BY':'پذیرایی کرایتریون توسط',
 'CRITERION EMBEDDED QA':'تضمین کیفیت داخلی کرایتریون',
 'CRITERION ENGINE EVOLVED BY':'موتور کرایتریون توسعه‌یافته توسط',
 'CRITERION GAMES IT SUPPORT BY':'پشتیبانی آی‌تی کرایتریون گیمز توسط',
 'CRITERION GAMES OPERATIONS AND LOCALIZATION BY':'عملیات و بومی‌سازی کرایتریون گیمز توسط',
 'CRITERION GAMES SUPPORTED BY':'پشتیبانی‌شده توسط کرایتریون گیمز',
 'CRITERION TEAM':'تیم کرایتریون',
 'DICE STUDIOS SUPPORTED BY':'پشتیبانی‌شده توسط استودیوهای دایس',
 'DIRECTED BY':'کارگردان',
 'EA BUSINESS AFFAIRS':'امور تجاری ای‌ای',
 'EA GAMES EUROPE':'ای‌ای گیمز اروپا',
 'EA GLOBAL ONLINE STUDIO':'استودیو آنلاین جهانی ای‌ای',
 'EA IT ONLINE':'آی‌تی آنلاین ای‌ای',
 'EA LEGAL':'حقوقی ای‌ای',
 'EA LOCALIZATION':'بومی‌سازی ای‌ای',
 'EA MARKETING':'بازاریابی ای‌ای',
 'EA MASTERING':'مسترینگ ای‌ای',
 'EA MUSIC LICENSING':'مجوز موسیقی ای‌ای',
 'EA PARTNERS TEAM':'تیم شرکای ای‌ای',
 'EA QA':'تضمین کیفیت ای‌ای',
 'EA QV TEAM':'تیم کیووی ای‌ای',
 'EA TEAM':'تیم ای‌ای',
 'EA UK IT':'آی‌تی بریتانیا ای‌ای',
 'EA WEB PUBLISHING':'انتشار وب ای‌ای',
 'EACC TEAM':'تیم ای‌ای‌سی‌سی',
 'EXTERNAL GROUPS':'گروه‌های خارجی',
 'FOR CRITERION GAMES':'برای کرایتریون گیمز',
 'FOR CRITERION':'برای کرایتریون',
 'FOR DICE':'برای دایس',
 'FRAMESTORE NY':'فریم‌استور نیویورک',
 'HOT PURSUIT REMASTER TEAM':'تیم بازسازی هات پرسوت',
 'INTERNATIONAL PROJECT MANAGEMENT':'مدیریت پروژه بین‌المللی',
 'LICENSED MUSIC':'موسیقی دارای مجوز',
 'LUCID TEAM':'تیم لوسید',
 'MONOTYPE IMAGING LTD':'مونوتایپ ایمیجینگ لیمیتد',
 'MUSIC & SPEECH':'موسیقی و گفتار',
 'NEED FOR SPEED HOT PURSUIT':'نید فور اسپید هات پرسوت',
 'ORIGINAL HOT PURSUIT 2010 DEVELOPMENT TEAM':'تیم توسعه اصلی هات پرسوت 2010',
 'ORIGINAL MUSIC COMPOSERS':'آهنگسازان اصلی موسیقی',
 'OUTSOURCE':'برون‌سپاری',
 'PARACHUTE WORLD WIDE FONT':'فونت پاراشوت ورلد واید',
 'PLAYER FEEDBACK DELIVERED BY':'بازخورد بازیکنان ارائه‌شده توسط',
 'PRODUCED BY':'تهیه‌کننده',
 'PRODUCTION SUPPORTED BY':'تولید پشتیبانی‌شده توسط',
 'PROJECT MANAGEMENT':'مدیریت پروژه',
 'PURSUITS CREATED BY':'تعقیب‌ها ساخته‌شده توسط',
 'REFERENCE PHOTOGRAPHY':'عکاسی مرجع',
 'REFERENCE RESEARCH':'تحقیقات مرجع',
 'SCRIPT CONSULTANT':'مشاور فیلمنامه',
 'SEACREST COUNTY BUILT BY':'شهرستان سیکرست ساخته‌شده توسط',
 'STELLAR ENTERTAINMENT TEAM':'تیم استلار انترتینمنت',
 'SUPPORT ARTISTS:':'هنرمندان پشتیبان:',
 'TESTING':'تست',
 'TRANSLATION':'ترجمه',
 'VISUAL DIRECTION BY':'کارگردانی بصری توسط',
 'VOICE OVER RECORDING STUDIO AND SOUND DESIGN':'استودیو ضبط صداپیشگی و طراحی صدا',
 'VOICE OVER CREDITS':'تیتراژ صداپیشگان',
 'VOICE OVER':'صداپیشگی',
 'WEASELTRON ENTERTAINMENT LIMITED':'ویزلترون انترتینمنت لیمیتد',
 'USES SIMPLYGON(R), COPYRIGHT':'از SIMPLYGON(R)، حق نشر',
}
nC = 0
for en, fa in sorted(HEADERS.items(), key=lambda kv: -len(kv[0])):
    shaped = shape_line(fa)
    for sid in list(tmap):
        if en in tmap[sid][1]:
            tmap[sid][1] = tmap[sid][1].replace(en, shaped); nC += 1
print('header replacements:', nC)

# D) short UI surgeries
def sub(sid, pat, fa):
    cur = tmap[sid][1]
    new, n = re.subn(pat, shape_line(fa), cur)
    tmap[sid][1] = new
    print('sub', sid, '->', n)
sub(559117, r'CREATE ONLINE', 'ایجاد آنلاین')
sub(508921, r'LEFT[\s ]+WINDOWS[\s ]+KEY', 'کلید ویندوز چپ')
sub(508922, r'RIGHT[\s ]+WINDOWS[\s ]+KEY', 'کلید ویندوز راست')
sub(743524, r'SELECTED CARS ONLY', 'فقط خودروهای منتخب')

os.makedirs('work/output_pkg_v33/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v33/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})

lb2 = read_bundle('work/output_pkg_v33/LANGUAGE/0001.BNDL')
_, ents2 = parse_language(lb2['entries'][0].chunks[0])
newchars = set(''.join(e[1] for e in ents2)) - v32chars
print('new chars vs v32 (tofu risk):', sorted(hex(ord(c)) for c in newchars))
m2 = {e[0]: e[1] for e in ents2}
for sid in (743527, 743528, 743532, 824389, 1015116):
    o_pua = sum(1 for c in om[sid] if 0xE000 <= ord(c) <= 0xF8FF)
    n_pua = sum(1 for c in m2[sid] if 0xE000 <= ord(c) <= 0xF8FF)
    print('PUA', sid, o_pua, '->', n_pua)
print('644543 logical:', unicodedata.normalize('NFKC', m2[644543][::-1]))
