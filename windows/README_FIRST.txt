DAYS GONE - PERSIAN LOCALIZATION - نسخه 2
=========================================

مشکل نسخه قبلی: اسکریپت PowerShell روی ویندوز درست خوانده نمی‌شد و پنجره سریع بسته می‌شد.
این نسخه با فایل BAT ساده ساخته شده و نیازی به PowerShell ندارد.

روش نصب (ساده‌ترین):
1) این دو فایل باید کنار هم باشند:
      INSTALL_PERSIAN.bat
      zz_Persian_P.pak
2) روی INSTALL_PERSIAN.bat دابل‌کلیک کنید.
3) پنجره باز می‌ماند و نتیجه را نشان می‌دهد (موفق یا خطا).
4) داخل بازی: Options > Language > Text  یکی از این‌ها را انتخاب کنید:
      English (Middle East)   یا   Arabic   یا   Croatian
   و زیرنویس را روشن کنید.
5) بگویید کدام‌یک فارسی را درست نشان داد.

حذف: روی UNINSTALL_PERSIAN.bat دابل‌کلیک کنید.

استخراج دیالوگ‌های انگلیسی (برای مرحله بعد):
   اسکریپت DGR_Extract_Text.ps1 را با این دستور اجرا کنید (این یکی با BOM ذخیره شده و درست کار می‌کند):
   powershell -NoProfile -ExecutionPolicy Bypass -File .\DGR_Extract_Text.ps1

هیچ فایل اصلی بازی تغییر نمی‌کند. فقط یک فایل pak اضافه/حذف می‌شود.
