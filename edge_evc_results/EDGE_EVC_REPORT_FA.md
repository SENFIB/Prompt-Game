# صداهای Edge تأییدشده → Vevo-Style (افزودن حس)

منبع: همان خطوط خنثی تأییدشدهٔ Edge — MAIN=Farid، FEM=Dilara (از edge_results).
تبدیل: Vevo-Style با رفرنس سبک احساسی فارسی ShEMO؛ تیمبر رفرنس = خودِ فایل Edge (هویت گوینده از معماری حفظ می‌شود).

## نتیجهٔ اندازه‌گیری‌شده (صادقانه)

- **حفظ هویت: موفق** — شباهت گوینده با منبع Edge: 0.67 تا 0.81؛ باند F0 حفظ شد (MAIN حدود 84–101Hz، FEM حدود 177–184Hz).
- **وضوح فارسی: هنوز ضعیف** — F1 تشخیص ماشینی فارسی فقط 0.0 تا 0.30 است (کمی بهتر از اجرای قبلی روی Chatterbox که سقفش 0.21 بود، ولی باز کلمات در خیلی خطوط به‌هم‌ریخته‌اند). علت ریشه‌ای همان است: Vevo روی Emilia آموزش دیده (en/zh/de/fr/ja/ko) و فارسی در آموزشش نبوده؛ خروجی آواهایش فارسی‌وار است ولی واژه‌ها اغلب خراب‌اند.
- اثر احساسی روی پروسودی modest است؛ حس نهایی را گوش تعیین می‌کند.

## توصیهٔ شفاف

اگر کلمات باید تمیز بمانند، نسخه‌های Edge با پروسودی rate/pitch/volume (تحویل قبلی، پوشهٔ edge_dub) امن‌ترند. این نسخه‌های Vevo فقط وقتی به‌درد می‌خورند که شنونده خرابی واژه‌ها را در برابر بازی احساسی قوی‌تر بپذیرد — حکم با گوش شماست.

| فایل | احساس | مدت | F0 | ASR F1 | SECS |
|---|---|---|---|---|---|
| MAIN_anger.wav | anger | 3.44 | 96.2 | 0.0 | 0.7779 |
| MAIN_extreme_anger.wav | extreme_anger | 3.76 | 92.5 | 0.276 | 0.8135 |
| MAIN_urgent_aggressive.wav | urgent_aggressive | 3.84 | 88.6 | 0.148 | 0.7581 |
| MAIN_happiness.wav | happiness | 3.76 | 83.6 | 0.0 | 0.6695 |
| MAIN_excitement.wav | excitement | 3.98 | 95.6 | 0.083 | 0.7568 |
| MAIN_fear.wav | fear | 3.68 | 101.1 | 0.08 | 0.7463 |
| MAIN_anxiety_panic.wav | anxiety_panic | 4.1 | 94.9 | 0.138 | 0.7567 |
| MAIN_sadness.wav | sadness | 4.82 | 90.0 | 0.154 | 0.6915 |
| MAIN_surprise.wav | surprise | 4.14 | 87.5 | 0.138 | 0.7602 |
| MAIN_confidence.wav | confidence | 3.74 | 90.6 | 0.143 | 0.7948 |
| FEM_anger.wav | anger | 3.38 | 184.2 | 0.3 | 0.8056 |
| FEM_happiness.wav | happiness | 3.46 | 177.4 | 0.25 | 0.7835 |

comparison_all_emotions.wav = خنثی اصلی Edge ← بعد همهٔ احساس‌های Vevo از همان منبع واحد.
جزئیات کامل در manifest.json.
