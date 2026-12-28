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
    tmap[sid][1] = shape_line(logical(sid) + ' - کاری از تیم اسمایرو (ESMAIRO)')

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

# 5) typo fix درخاست -> درخواست (subtitle wording)
n5 = 0
for sid in list(tmap):
    if sid not in shaped: continue
    if 'درخاست' in logical(sid):
        segs = tmap[sid][1].split('\n')
        tmap[sid][1] = '\n'.join(shape_line(fix_interceptor(recover_seg(s)).replace('درخاست','درخواست')) if s.strip() else s for s in segs)
        n5 += 1
print('typo-fixed ids:', n5)

# 6) friends-requests prompt
print('349397:', sub_persian(349397, 'FRIENDS REQUESTS', 'درخواست‌های دوستی'))

# 7) cross-play notices + accept lines + agreement heads (full translations)
def _cp(field, settings=False, voice=False, enabling=True):
    if enabling:
        s = f'فعال‌کردن بازی بین‌پلتفرمی به شما اجازه می‌دهد با دوستان و اعضای جامعه نید فور اسپید بازی کنید، فرقی نمی‌کند روی چه پلتفرمی بازی می‌کنند. وقتی بازی بین‌پلتفرمی را فعال می‌کنید و با کسی روی پلتفرم دیگری بازی می‌کنید، آن پلتفرم ممکن است {field} و اطلاعات لازم دیگر برای فعال‌شدن این قابلیت را دریافت کند.'
    else:
        s = f'بازی بین‌پلتفرمی به شما اجازه می‌دهد با دوستان و اعضای جامعه این بازی بازی کنید، فرقی نمی‌کند روی چه پلتفرمی بازی می‌کنند. وقتی بازی بین‌پلتفرمی را فعال می‌کنید و با کسی روی پلتفرم دیگری بازی می‌کنید، آن پلتفرم ممکن است {field} و اطلاعات لازم دیگر برای فعال‌شدن این قابلیت را دریافت کند. به privacy.ea.com مراجعه کنید.'
    if settings:
        s += '\n\nبازی بین‌پلتفرمی را می‌توان از منوی تنظیمات بازی در بخش تنظیمات حریم خصوصی فعال یا غیرفعال کرد.\n\nهنگام بازی نمی‌توان آن را تغییر داد.'
    if voice:
        s += ' اگر بازی بین‌پلتفرمی روشن باشد، گفت‌وگوی صوتی در بازی وجود ندارد.'
    return s
TRANS = {
 1270402: _cp('نام کاربری شما', settings=True),
 1270413: _cp('گیمرتگ شما', settings=True, voice=True),
 1270414: _cp('شناسه آنلاین شما', settings=True),
 1270415: _cp('شناسه حساب ای‌ای شما', settings=True),
 1270406: _cp('شناسه حساب ای‌ای شما', voice=True, enabling=False),
 1270489: _cp('نام کاربری شما', voice=True, enabling=False),
 1270490: _cp('نام کاربری شما', enabling=False),
 1270491: _cp('شناسه آنلاین شما', voice=True, enabling=False),
 1270386: 'من موافقت‌نامه کاربر را می‌پذیرم و تأیید می‌کنم که سیاست حریم خصوصی و کوکی ای‌ای برای استفاده من از خدمات ای‌ای اعمال می‌شود. من با انتقال هرگونه داده شخصی جمع‌آوری‌شده از طریق استفاده‌ام از خدمات ای‌ای، شامل نام کاربری، فهرست دوستان، آدرس ایمیل، کشور، زبان و تاریخ تولد من به ای‌ای در ایالات متحده، طبق توضیح بیشتر در سیاست حریم خصوصی و کوکی، موافقت می‌کنم.',
 1270387: 'من موافقت‌نامه کاربر را می‌پذیرم و تأیید می‌کنم که سیاست حریم خصوصی و کوکی ای‌ای برای استفاده من از خدمات ای‌ای اعمال می‌شود. من با انتقال هرگونه داده شخصی جمع‌آوری‌شده از طریق استفاده‌ام از خدمات ای‌ای به ایالات متحده، طبق توضیح بیشتر در سیاست حریم خصوصی و کوکی، موافقت می‌کنم.',
 1270388: 'من موافقت‌نامه کاربر را می‌پذیرم و تأیید می‌کنم که سیاست حریم خصوصی و کوکی ای‌ای برای استفاده من از خدمات ای‌ای اعمال می‌شود. من با انتقال هرگونه داده شخصی جمع‌آوری‌شده از طریق استفاده‌ام از خدمات ای‌ای به ایالات متحده، طبق توضیح بیشتر در سیاست حریم خصوصی و کوکی، موافقت می‌کنم.',
 1270389: 'من موافقت‌نامه کاربر را می‌پذیرم و تأیید می‌کنم که سیاست حریم خصوصی و کوکی ای‌ای برای استفاده من از خدمات ای‌ای اعمال می‌شود. من با انتقال هرگونه داده شخصی جمع‌آوری‌شده از طریق استفاده‌ام از خدمات ای‌ای به ایالات متحده، طبق توضیح بیشتر در سیاست حریم خصوصی و کوکی، موافقت می‌کنم.',
 1270390: 'من موافقت‌نامه کاربر را می‌پذیرم و تأیید می‌کنم که سیاست حریم خصوصی و کوکی ای‌ای برای استفاده من از خدمات ای‌ای اعمال می‌شود. من با انتقال هرگونه داده شخصی جمع‌آوری‌شده از طریق استفاده‌ام از خدمات ای‌ای به ایالات متحده، طبق توضیح بیشتر در سیاست حریم خصوصی و کوکی، موافقت می‌کنم.',
 1270391: 'من موافقت‌نامه کاربر را می‌پذیرم و تأیید می‌کنم که سیاست حریم خصوصی و کوکی ای‌ای برای استفاده من از خدمات ای‌ای اعمال می‌شود. من با انتقال هرگونه داده شخصی جمع‌آوری‌شده از طریق استفاده‌ام از خدمات ای‌ای به ایالات متحده، طبق توضیح بیشتر در سیاست حریم خصوصی و کوکی، موافقت می‌کنم.',
 1270101: 'ELECTRONIC ARTS\nموافقت‌نامه کاربر\nآخرین به‌روزرسانی: 8 سپتامبر 2020\n\n\nبه ای‌ای خوش آمدید. این موافقت‌نامه دسترسی و استفاده شما از محصولات، محتوا و خدماتی را که ای‌ای و شرکت‌های تابعه‌اش («ای‌ای») ارائه می‌دهند تنظیم می‌کند؛ مانند نرم‌افزار بازی و به‌روزرسانی‌ها، ارتقاها و قابلیت‌های مرتبط، و همه خدمات آنلاین و موبایل، پلتفرم‌ها، وب‌سایت‌ها و رویدادهای زنده میزبانی‌شده توسط ای‌ای یا مرتبط با آن (که مجموعاً «خدمات ای‌ای» نامیده می‌شوند). این موافقت‌نامه بین شما و نهاد ای‌ای مندرج در بخش 13B زیر منعقد می‌شود.\n\nبا استفاده از خدمات ای‌ای، شما با این شرایط موافقت می‌کنید. اگر موافق نیستید، خدمات ای‌ای را نصب یا استفاده نکنید. برای ساکنان کشورهای خاص، شما با موافقت‌نامه داوری و صرف‌نظر از اقدام جمعی شرح‌داده‌شده در بخش 15 برای حل هرگونه اختلاف با ای‌ای موافقت می‌کنید.\n\nفهرست مطالب\n1. حساب ای‌ای\n2. مجوز\n3. محتوا و امتیازات\n4. دسترس‌پذیری خدمات ای‌ای و به‌روزرسانی‌ها\n5. محتوای تولیدشده توسط کاربر شما\n6. قوانین رفتار\n7. بازی‌ها\n8. پایان و مجازات‌های دیگر\n9. استفاده از داده‌ها\n10. نرم‌افزارها، ابزارها و ابزارهای کمکی دیگر\n11. اشخاص ثالث\n12. ضمانت‌ها؛ محدودیت',
 1270109: 'Electronic Arts Inc.\nسیاست حریم خصوصی و کوکی\n\nآخرین به‌روزرسانی: 20 اوت 2020\n\n \n\nحریم خصوصی شما برای ای‌ای مهم است و ما مسئولیت مراقبت از آن را جدی می‌گیریم. این سیاست توضیح می‌دهد که Electronic Arts Inc. (شامل شرکت‌های تابعه و وابسته ما، که مجموعاً «ای‌ای» نامیده می‌شوند) اطلاعات شخصی جمع‌آوری‌شده درباره شما را هنگام استفاده از محصولات و خدمات موبایل، آنلاین و قابل دانلود ما، یا هنگام شرکت در رویدادهای زنده میزبانی‌شده توسط ای‌ای یا در ارتباط با آن (که مجموعاً «خدمات» نامیده می‌شوند) چگونه پردازش می‌کند.\n\nای‌ای در چارچوب‌های Privacy Shield اتحادیه اروپا-آمریکا و سوئیس-آمریکا شرکت می‌کند. برای اطلاعات بیشتر به https://tos.ea.com/legalapp/WEBPRIVACYSHIELD/US/en/PC/ مراجعه کنید.\n\nفهرست مطالب\n1. اطلاعاتی که جمع‌آوری می‌کنیم\n2. نحوه جمع‌آوری اطلاعات ما\n3. نحوه استفاده ما از اطلاعات شما\n4. اطلاعاتی که با اشخاص ثالث به اشتراک می‌گذاریم\n5. محل نگهداری اطلاعات شما\n6. نحوه محافظت ما از اطلاعات شما\n7. کودکان\n8. انتخاب‌ها و کنترل‌های شما\n9. خدمات اشخاص ثالث\n10. تغییرات در',
}
for _k in TRANS: TRANS[_k] = TRANS[_k].replace('«','"').replace('»','"')
for sid, fa in TRANS.items():
    if sid in tmap:
        tmap[sid][1] = '\n'.join(shape_line(p) if p.strip() else p for p in fa.split('\n'))
print('full translations applied:', len(TRANS))

# 8) button-prompt words surgery
for sid in (1270416, 1270492, 1270493, 1270494):
    cur = tmap[sid][1]
    for en_w, fa_w in [('DECLINE','رد'), ('CANCEL','لغو'), ('SCROLL','پیمایش'), ('PRESS','فشار دهید'), ('TO ACCEPT','برای پذیرش'), ('TO CONTINUE','برای ادامه')]:
        if en_w in cur: cur = cur.replace(en_w, shape_line(fa_w))
    tmap[sid][1] = cur
print('button prompts done')

os.makedirs('work/output_pkg_v30/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v30/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})
_, ents2 = parse_language(read_bundle('work/output_pkg_v30/LANGUAGE/0001.BNDL')['entries'][0].chunks[0])
newchars = set(''.join(e[1] for e in ents2)) - v23chars
print('new chars vs v23 (tofu risk):', sorted(hex(ord(c)) for c in newchars))
rem = [e[0] for e in ents2 if 'اینترسپت' in unicodedata.normalize('NFKC', e[1][::-1])]
print('remaining interceptor ids:', len(rem))
