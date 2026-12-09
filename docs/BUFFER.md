# زمان‌بندی در بافر (Buffer) — Kermanji Auto Care

ریلز روزانه **۲۰:۳۰ تهران** و استوری‌های همان محتوا در **۱۲:۴۵، ۲۱:۰۰، ۲۱:۴۵ و ۲۲:۱۵**.

## چه راهی برای چه چیزی کار می‌کند

| روش | متن | عکس | ویدیو/ریلز | استوری | زمان دقیق |
| --- | --- | --- | --- | --- | --- |
| آپلود گروهی CSV | ✓ | ✓ (یک عکس) | ✗ | ✗ (پست فید می‌شود) | ✓ (`Posting Time`) |
| Buffer API | ✓ | ✓ | ✓ | ✓ (`type: story`) | ✓ (`dueAt` به UTC) |
| کامپوزر بافر | ✓ | ✓ | ✓ | ✓ | ✓ |

بافر آپلود گروهی را فقط برای «متن و یک عکس» پشتیبانی می‌کند؛ برای ریلز و استوری باید
از API یا کامپوزر استفاده کرد.

## تنظیمات گیت‌هاب (نام‌های دقیق)

مسیر: **Settings → Secrets and variables → Actions**

### Secrets (رمز)

| نام | وضعیت | کاربرد |
| --- | --- | --- |
| `BUFFER_API_KEY` | لازم | کلید API بافر از `publish.buffer.com/settings/api` |
| `GEMINI_API_KEY` | لازم برای تولید و صدا | موتور محتوا و رندر ریلز |
| `CF_ACCOUNT_ID` / `CF_API_TOKEN` | اختیاری | تولید تصویر |
| `HF_TOKEN` / `POLLINATIONS_TOKEN` | اختیاری | تولید تصویر |

### Variables (متغیر، نه رمز)

| نام | مقدار | چطور به دست می‌آید |
| --- | --- | --- |
| `BUFFER_CHANNEL_ID` | شناسه کانال اینستاگرام در بافر | کوئری پایین |
| `BUFFER_MEDIA_BASE` | آدرس عمومی پوشه رسانه | مثل `https://cdn.example.com/kermanji` |

`GITHUB_TOKEN` خودکار است و نیازی به افزودن ندارد.

### گرفتن `BUFFER_CHANNEL_ID`

روی سیستم خودت (کلید در ترمینال خودت می‌ماند، نه در چت):

```bash
curl -s https://api.buffer.com \
  -H "Authorization: Bearer $BUFFER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"query":"query { account { organizations { id name } } }"}'
```

شناسه سازمان را بردار و بعد:

```bash
curl -s https://api.buffer.com \
  -H "Authorization: Bearer $BUFFER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"query":"query { channels(input: {organizationId: \"ORG_ID\"}) { id name service } }"}'
```

ردیفی که `service` آن `instagram` است، همان `id` را در `BUFFER_CHANNEL_ID` بگذار.

### پوشه رسانه

```
BUFFER_MEDIA_BASE = https://cdn.example.com/kermanji
ریلز:   reels/2026-12-06.mp4
استوری: stories/2026-12-06-1.jpg تا -4.jpg
```

آدرس باید عمومی و پایدار باشد (بدون ورود، بدون امضا و بدون انقضا)؛ بافر هنگام انتشار
فایل را دانلود می‌کند. اشتراک گوگل‌درایو و لینک S3 یا Cloudinary امضاشده کار نمی‌کند.

## اجرا از گیت‌هاب (بدون ترمینال)

**Actions → Kermanji Auto Care — Buffer Push (manual) → Run workflow**

| ورودی | معنی |
| --- | --- |
| `days` | چند روز (۱ تا ۳۰) |
| `start` | تاریخ شروع؛ خالی یعنی امروز تهران |
| `media_base` | آدرس رسانه؛ خالی یعنی متغیر `BUFFER_MEDIA_BASE` |
| `push` | `false` = فقط طرح، `true` = ارسال واقعی |

خروجی هر اجرا در artifact `buffer-plan-<شماره>` و در `output/automotive-content/buffer_posts.json`
است. اجرای روزانه بسته محتوا (۰۹:۰۰ تهران) هم یک طرح ۱۴ روزه می‌سازد ولی **هرگز ارسال
نمی‌کند**.

## اجرا از ترمینال

```bash
python -m src.buffer_schedule --days 7 --media-base https://cdn.example.com/kermanji   # طرح
export BUFFER_API_KEY=...
export BUFFER_CHANNEL_ID=...
python -m src.buffer_schedule --days 1 --media-base https://cdn.example.com/kermanji --push
```

## مشخصات ریلز و استوری در بافر

- ریلز: یک ویدیو، نسبت ۴:۵ تا ۹:۱۶، حداکثر ۱۹۲۰ پیکسل عرض، ۳ ثانیه تا ۱۵ دقیقه،
  حداکثر ۳۰۰ مگابایت، بیت‌ریت تا ۲۵Mbps.
- استوری: تا ۱۰ آیتم، ۹:۱۶ توصیه‌شده، ویدیو ۳ تا ۶۰ ثانیه.
- «Share to Feed» فقط هنگام ساخت پست تعیین می‌شود؛ در طرح ما برای ریلز `true` و برای
  استوری `false` است (`--no-share-to-feed` غیرفعالش می‌کند).
- کامنت اول از بسته روز پر می‌شود (در پلن رایگان بافر موجود نیست).
- استوری با استیکر یا لینک باید با «notification publishing» منتشر شود.
- پست‌ها به ترتیب زمان به بافر فرستاده می‌شوند و هر پستی که زمانش گذشته یا کمتر از
  ۱۵ دقیقه دیگر است، خودکار به اولین زمان امن جلو می‌رود؛ ترتیب استوری‌ها حفظ
  می‌شود. این کار جلوی باگ ۲۰۲۶-۱۲-۰۸ را می‌گیرد: اجرای دیرشروع، استوری ۱۲:۴۵ را
  به ته صف می‌برد و پارت اول آخر منتشر می‌شد.

## چک‌لیست اولین اجرا

1. `BUFFER_CHANNEL_ID` و `BUFFER_MEDIA_BASE` را به‌عنوان Variable اضافه کن.
2. یک ویدیو و چهار تصویر استوری همان روز را در پوشه رسانه بگذار.
3. Action را با `days=1` و `push=false` اجرا کن و `buffer_posts.json` را ببین.
4. همان را با `push=true` اجرا کن و صف کانال اینستاگرام در بافر را چک کن.
5. اگر درست بود، `days=7` بزن تا یک هفته جلو بیفتی.

## نکته مهم

این پروژه خودکار در اینستاگرام منتشر نمی‌کند. حتی با `push=true`، پست‌ها فقط **زمان‌بندی**
می‌شوند و انتشار در زمان مقرر توسط بافر انجام می‌شود؛ پیش از اولین ارسال انبوه، یک روز را
تست کن.
