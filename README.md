# Kermanji Auto Care — Persian Instagram Content Engine

برند: **Kermanji Auto Care**
شناسه: **@AutoService_Kermanji**

موتور محتوای فارسی یک فروشگاه و تعمیرگاه تعویض روغن: بانک **دو ساله و بی‌پایان**،
یک ریلز روزانه در بهترین زمان ایران، استوری‌های همان محتوا، و ابزارهای کیفیت.

## چه چیزی در این مخزن هست

- **بانک بی‌پایان محتوا** در `content/`: ۷۲ موضوع تخصصی خودرو (`automotive_topics_*.json`)،
  ۱۲ قالب ریلز، ۳۶ هوک و ۱۲ CTA (`automotive_formats_fa.json`)، ۱۲ فرمت استوری
  (`automotive_story_formats_fa.json`) و چارچوب برند و سیاست قبف (`automotive_library_fa.json`).
- **هیچ‌وقت تمام نمی‌شود:** ۷۲ موضوع × ۱۲ قالب = ۸۶۴ جفت یکتا؛ طول چرخه **۸۶۴ روز**
  (بیش از دو سال) و برای هر تاریخ آینده — حتی سال ۲۰۳۵ — بسته معتبر ساخته می‌شود،
  چون موقعیت هر روز از تاریخ مطلق حساب می‌شود و در دورهای بعد هوک/CTA/استوری عوض می‌شود.
- **زمان‌بندی ایران:** ریلز روزانه **۲۰:۳۰** به وقت تهران (پیک مصرف اینستاگرام در ایران،
  بازه ۲۰:۰۰–۲۲:۳۰) و استوری‌های همان محتوا در **۱۲:۴۵، ۲۱:۰۰ و ۲۱:۴۵**.
- **بسته روزانه** با `src/automotive_daily_pack.py`: یک ریلز + یک ریلز ذخیره + چهار فریم
  استوری مرتبط + کپشن + هشتگ + کامنت اول + راهنمای تدوین + چک‌لیست تولید + KPI.
- **پلی‌بوک اجرایی** در `docs/CONTENT_PLAYBOOK_FA.md`: مخاطب، قبف ۴۰/۴۰/۲۰، استاندارد
  ریلز، کتابخانه هوک، پنج سناریو فیلم‌برداری، استاندارد استوری، تقویم، SOP، ایمنی و KPI.
- **رندر ریلز** (`src/automotive_reel.py` + `src/mystery_short.py`) فقط برای بازبینی محلی؛
  هیچ بخشی از این مخزن خودکار در اینستاگرام منتشر نمی‌کند.

## اجرا

```bash
python -m pip install -r requirements.txt

# اعتبارسنجی بانک ۷۳۰ روزه (دو سال)
python -m src.automotive_content_bank --check

# بسته محتوای امروز (تاریخ تهران) + نوشتن در output/
python -m src.automotive_daily_pack --write

# بسته یک تاریخ مشخص
python -m src.automotive_daily_pack --date 2026-12-06

# صادر کردن تقویم و فایل‌های ماهانه دو سال
python -m src.automotive_content_bank --export

# اسکریپت سازگار با رندرکننده ریلز
python -m src.automotive_content_engine --dry-run --count 1

# رندر یک ریلز برای بازبینی (نیازمند کلید Gemini)
python -m src.automotive_reel --render

# تست‌ها
python -m unittest discover -s tests -v
```

خروجی روزانه:

```
output/automotive-content/2026-12-06/pack.json   # داده کامل روز
output/automotive-content/2026-12-06/pack.md     # نسخه خوانا برای تولید
output/automotive-bank/CONTENT_CALENDAR_730.md   # تقویم دو سال
```

## ورک‌فلوها

- `daily-content-pack.yml` — هر روز ۰۹:۰۰ تهران بسته روز (ریلز ۲۰:۳۰ + استوری‌ها) را
  می‌سازد، اعتبارسنجی می‌کند، در `output/automotive-content/` کامیت می‌کند و به‌عنوان
  artifact آپلود می‌کند.
- `automotive-content.yml` — تولید آیتم روزانه با موتور و آرشیو در
  `content/automotive_content_archive.json`.
- `offline-tests.yml` — کامپایل، اعتبارسنجی بانک موضوعی و بانک دو ساله، ساخت بسته،
  dry-run موتور و اجرای همه تست‌ها.
- `manual-reel-render.yml` — رندر دستی ریلز برای بازبینی، بدون انتشار.

## متغیرها و رمزها

رمزها را در GitHub → Settings → Secrets and variables → Actions ثبت کنید. مقادیر هرگز در
مخزن نوشته نمی‌شوند.

- `GEMINI_API_KEY` (و در صورت نیاز `GEMINI_API_KEY_2`، `GEMINI_API_KEY_3`) — تولید موضوع تازه
  و صدای فارسی ریلز. بدون کلید، بانک دو ساله کامل کار می‌کند.
- `CF_ACCOUNT_ID` و `CF_API_TOKEN` — تولید تصویر (اختیاری).
- `POLLINATIONS_TOKEN` و `HF_TOKEN` — تولید تصویر (اختیاری).

برای کامل شدن CTAها، فیلدهای `address` و `phone` را در بخش `offer` فایل
`content/automotive_library_fa.json` پر کنید.

## نکات فنی و ایمنی

- تاریخ و ساعت انتشار بر پایه منطقه زمانی تهران است (UTC+3:30)؛ اجرای گیت‌هاب روی UTC است.
- تفکیک‌پذیری فقط ۴۵ روز اخیر را می‌سنجد تا چرخه ۸۶۴ روزه بدون تداخل جلو برود.
- اعتبارسنجی، یکتایی جفت موضوع/قالب در کل افق ۷۳۰ روز و شباهت متنی ۲۰ روز اخیر را می‌گیرد.
- هر ادعای فنی باید به دفترچه یا بولتن سازنده ارجاع دهد؛ یادداشت فنی در همه آیتم‌ها اجباری است.
- آموزش عمومی جای عیب‌یابی حضوری را نمی‌گیرد و هشدارهای ایمنی همیشه با «توقف در محل امن» می‌آیند.

## ساختار

```
content/
  automotive_library_fa.json       # برند، سیاست، هشتگ، زاویه ماهانه، زمان‌بندی انتشار
  automotive_topics_oil.json       # ۱۸ موضوع روغن و سرویس روغن
  automotive_topics_care.json      # ۳۰ موضوع سوخت، سیالات و نگهداری
  automotive_topics_repair.json    # ۲۴ موضوع تعمیر، برق، جلوبندی و تشخیص
  automotive_formats_fa.json       # ۱۲ قالب ریلز، ۳۶ هوک، ۱۲ CTA
  automotive_story_formats_fa.json # ۱۲ فرمت استوری
  automotive_topics_fa.json        # بذرهای قدیمی برای مسیر جایگزین موتور
  automotive_content_archive.json  # آرشیو مصرف‌شده برای تفکیک‌پذیری
docs/
  CONTENT_PLAYBOOK_FA.md           # پلی‌بوک کامل محتوا و اینستاگرام
src/
  automotive_content_bank.py       # ترکیب قطعی ۸۶۴ روزه + اعتبارسنجی + تقویم
  automotive_daily_pack.py         # بسته روز: ریلز ۲۰:۳۰ + استوری‌ها
  automotive_content_engine.py     # موتور تولید با تاریخ تهران
  automotive_reel.py               # آداپتر اسکریپت به رندرکننده
  mystery_short.py                 # رندرکننده عمودی
tests/
  test_content_bank.py             # بانک، افق دو ساله، زمان‌بندی و بسته روز
```

## هیچ‌وقت تمام نمی‌شود

موضوع تازه به فایل‌های `automotive_topics_*.json` اضافه کنید (فایل جدید هم خودکار
شناخته می‌شود). هر ۱۲ موضوع، چرخه را ۱۴۴ روز بلندتر می‌کند: ۸۴ موضوع = ۱۰۰۸ روز.
حتی بدون افزودن موضوع، سال سوم و دهم هم محتوا دارند؛ فقط هوک و CTA و استوری عوض می‌شود
به‌طوری‌که متن تکراری تولید نشود.
