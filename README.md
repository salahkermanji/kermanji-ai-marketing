# Kermanji AI Marketing — Auto Care Video Engine

نسخهٔ مستقل و سازگارشده از موتور تولید ویدئوی پروژهٔ NabzAI؛ با حفظ موتور رندر، تولید تصویر، صداگذاری، تدوین، زیرنویس، کنترل کیفیت و آپلود.

## موضوع محتوا
تمام سناریوهای ثابت داخل `content/mysteries.json` به زبان فارسی و دربارهٔ تعویض روغن، انتخاب گرانروی، فیلتر روغن، بررسی سطح روغن، هشدار فشار روغن، نشتی، روغن موتور توربو و نگهداری دوره‌ای خودرو هستند. این بانک محتوا داخل Git نسخه‌بندی می‌شود و در اجرای روزانه از ابتدا ساخته نمی‌شود.

## انتخاب و ماندگاری محتوا
- هر سناریو شناسهٔ ثابت دارد.
- پس از آپلود موفق، شناسه در `content/published.json` ثبت می‌شود.
- تا وقتی سناریوهای استفاده‌نشده وجود دارند، مورد تکراری انتخاب نمی‌شود.
- پس از تمام شدن بانک، چرخه از قدیمی‌ترین محتوا دوباره آغاز می‌شود.
- وضعیت انتشار فقط پس از آپلود تأییدشده ثبت می‌شود؛ ادعای انتشار نامشخص دوباره آپلود نمی‌شود.

## اجرای محلی
```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-cinematic.txt
python -m unittest discover -s tests -v
NABZ_VOICE_CHECK=0 NABZ_EN_TTS=edge NABZ_KOKORO=0 NABZ_MYSTERY_VOICE=fa-IR-FaridNeural python -m src.mystery_short
```

## GitHub Actions
Workflow روزانه و اجرای دستی در `.github/workflows/youtube.yml` قرار دارد. اجرای زمان‌بندی‌شده و پیش‌فرض انتشار روی YouTube خصوصی است.

Secrets لازم برای آپلود:
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN` یا `YOUTUBE_TOKEN`

Secrets اختیاری برای تولید تصویر:
- `HF_TOKEN`
- `POLLINATIONS_TOKEN`
- `CF_ACCOUNT_ID`
- `CF_API_TOKEN`

## نکتهٔ محتوایی
مقادیر گرانروی، استاندارد روغن و فاصلهٔ سرویس بین خودروها متفاوت است. سناریوها مخاطب را به دفترچهٔ سازنده ارجاع می‌دهند و جایگزین توصیهٔ فنی مختص مدل خودرو نیستند.

مخزن اصلی منبع تغییر نکرده است؛ این مخزن نسخهٔ مستقل Auto Care است.
