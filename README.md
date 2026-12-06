# Kermanji Auto Care — Persian Instagram Content Engine

برند: **Kermanji Auto Care**
شناسه: **@AutoService_Kermanji**

این مخزن موتور محتوای فارسی یک فروشگاه و تعمیرگاه تعویض روغن است: بانک یک‌ساله محتوا،
ساخت بسته روزانه (دو ریلز + استوری)، تولید اسکریپت آماده رندر و ابزارهای کیفیت.

## چه چیزی در این مخزن هست

- **بانک یک‌ساله محتوا** در `content/`: ۴۸ موضوع تخصصی خودرو (فایل‌های `automotive_topics_*.json`)،
  ۱۲ قالب ریلز و ۳۶ هوک و ۱۲ CTA (`automotive_formats_fa.json`)، ۱۲ فرمت استوری
  (`automotive_story_formats_fa.json`) و چارچوب برند و سیاست قیف (`automotive_library_fa.json`).
  ترکیب قطعی این‌ها برای هر ۳۶۶ روز سال یک بسته یکتا می‌سازد (بدون تکرار موضوع/قالب).
- **بسته روزانه** با `src/automotive_daily_pack.py`: دو ریلز (۰۸:۳۰ و ۱۹:۳۰)، چهار فریم استوری،
  کپشن، هشتگ، کامنت اول، راهنمای تدوین، هدف‌های سنجش و چک‌لیست تولید.
- **پلی‌بوک اجرایی** در `docs/CONTENT_PLAYBOOK_FA.md`: مخاطب، قیف ۴۰/۴۰/۲۰، استاندارد ریلز،
  کتابخانه هوک، پنج سناریو فیلم‌برداری، استاندارد استوری، تقویم، SOP تولید، ایمنی و KPI.
- **موتور تولید** `src/automotive_content_engine.py` با اولویت بانک، تاریخ تهران و
  تفکیک‌پذیری بر پایه ۴۵ روز گذشته.
- **رندر ریلز** (`src/automotive_reel.py` + `src/mystery_short.py`) فقط برای بازبینی محلی؛
  هیچ بخشی از این مخزن خودکار در اینستاگرام منتشر نمی‌کند.

## اجرا

```bash
python -m pip install -r requirements.txt

# اعتبارسنجی بانک ۳۶۶ روزه
python -m src.automotive_content_bank --check

# بسته محتوای امروز به وقت تهران + نوشتن در output/
python -m src.automotive_daily_pack --write

# بسته یک تاریخ مشخص
python -m src.automotive_daily_pack --date 2026-12-06

# صادر کردن کل بانک و تقویم یک‌ساله
python -m src.automotive_content_bank --export

# اسکریپت سازگار با رندرکننده ریلز
python -m src.automotive_content_engine --dry-run --count 2

# رندر یک ریلز برای بازبینی (نیازمند کلید Gemini)
python -m src.automotive_reel --render

# تست‌ها
python -m unittest discover -s tests -v
```

خروجی روزانه:

```
output/automotive-content/2026-12-06/pack.json   # داده کامل روز
output/automotive-content/2026-12-06/pack.md     # نسخه خوانا برای تولید
```

## ورک‌فلوها

- `daily-content-pack.yml` — هر روز ۰۸:۰۰ تهران بسته روز را می‌سازد، اعتبارسنجی می‌کند،
  در `output/automotive-content/` کامیت می‌کند و به‌عنوان artifact آپلود می‌کند.
- `automotive-content.yml` — تولید آیتم روزانه با موتور و آرشیو در
  `content/automotive_content_archive.json`.
- `offline-tests.yml` — تست‌های آفلاین: کامپایل، اعتبارسنجی بانک موضوعی و بانک یک‌ساله،
  ساخت بسته روز، dry-run موتور و اجرای همه تست‌ها.
- `manual-reel-render.yml` — رندر دستی ریلز برای بازبینی، بدون انتشار.

## متغیرها و رمزها

رمزها را در GitHub → Settings → Secrets and variables → Actions ثبت کنید. مقادیر هرگز در
مخزن نوشته نمی‌شوند.

- `GEMINI_API_KEY` (و در صورت نیاز `GEMINI_API_KEY_2`، `GEMINI_API_KEY_3`) — تولید موضوع تازه
  و صدای فارسی ریلز. بدون کلید، بانک یک‌ساله همچنان کار می‌کند.
- `CF_ACCOUNT_ID` و `CF_API_TOKEN` — تولید تصویر (اختیاری).
- `POLLINATIONS_TOKEN` و `HF_TOKEN` — تولید تصویر (اختیاری).

برای کامل شدن CTAها، فیلدهای `address` و `phone` را در بخش `offer` فایل
`content/automotive_library_fa.json` پر کنید.

## نکات فنی و ایمنی

- تاریخ تولید بر پایه منطقه زمانی تهران است (UTC+3:30)؛ اجرای گیت‌هاب روی UTC است.
- تفکیک‌پذیری فقط ۴۵ روز اخیر را می‌سنجد تا بانک سال بعد دوباره قابل استفاده باشد.
- آرشیو حداکثر ۸۰۰ ردیف نگه داشته می‌شود تا فایل وضعیت بی‌نهایت رشد نکند.
- هر ادعای فنی باید به دفترچه یا بولتن سازنده ارجاع دهد؛ یادداشت فنی در همه آیتم‌ها اجباری است.
- آموزش عمومی جای عیب‌یابی حضوری را نمی‌گیرد و هشدارهای ایمنی همیشه با «توقف در محل امن» می‌آیند.

## ساختار

```
content/
  automotive_library_fa.json      # چارچوب برند، سیاست، هشتگ، زاویه ماهانه
  automotive_topics_oil.json      # ۱۸ موضوع روغن و سرویس روغن
  automotive_topics_care.json     # ۳۰ موضوع سوخت، سیالات و نگهداری
  automotive_formats_fa.json      # ۱۲ قالب ریلز، ۳۶ هوک، ۱۲ CTA
  automotive_story_formats_fa.json# ۱۲ فرمت استوری چهارفریمی
  automotive_topics_fa.json       # بذرهای قدیمی برای مسیر جایگزین موتور
  automotive_content_archive.json # آرشیو مصرف‌شده برای تفکیک‌پذیری
  published.json                  # وضعیت انتشار
docs/
  CONTENT_PLAYBOOK_FA.md          # پلی‌بوک کامل محتوا و اینستاگرام
scripts/
  guard_today.py                  # نگهبان اجرای روزانه
  review_short.py                 # بازبینی کیفیت ریلز
  record_story_after_upload.py    # ثبت آمار پس از انتشار
src/
  automotive_content_bank.py      # ترکیب قطعی ۳۶۶ روز + اعتبارسنجی
  automotive_daily_pack.py        # بسته روزانه دو ریلز + استوری
  automotive_content_engine.py    # موتور تولید با تاریخ تهران
  automotive_reel.py              # آداپتر اسکریپت به رندرکننده
  mystery_short.py                # رندرکننده عمودی
tests/
  test_content_bank.py            # تست بانک، بسته روز و تبدیل تاریخ
```

## سال دوم

موضوع تازه به فایل‌های `automotive_topics_*.json` اضافه کنید؛ ترکیب‌ها خودکار جلو می‌روند
و اعتبارسنجی، تکرار موضوع/قالب را می‌گیرد. با دو برابر شدن موضوع‌ها، چرخه بدون تکرار
به دو سال می‌رسد.
