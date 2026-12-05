# Kermanji Auto Care — Persian Instagram Content Engine

برند: **Kermanji Auto Care**  
شناسه محتوا: **@AutoService_Kermanji**

این شاخه کاری برای مهاجرت پروژه به محتوای فارسی خودرو و Instagram است. شاخه `main` در این مرحله تغییر داده نمی‌شود.

## وضعیت واقعی شاخه
- موتور اولیه تولید متن و آرشیو موضوعات خودرو در `src/automotive_content_engine.py`.
- بانک موضوعات اولیه در `content/automotive_topics_fa.json`.
- تست‌های موتور محتوا در `tests/test_automotive_content_engine.py`.
- workflow تست آفلاین؛ بدون ارسال به Buffer.
- انتشار واقعی Instagram غیرفعال است و هیچ Reel یا Story به حساب ارسال نمی‌شود.

## اجرای محلی
```bash
python -m pip install -r requirements.txt
python -m src.automotive_content_engine --dry-run --count 1
python -m unittest discover -s tests -v
```

## محدودیت‌های مهم پیش از انتشار
این شاخه هنوز نسخه نهایی تولید و انتشار نیست. مسیر رندر کامل، واترمارک نهایی روی خروجی ویدئو، میزبانی عمومی رسانه و اتصال Buffer باید جداگانه با ZIP نسخه فعال تطبیق و در حالت آزمایشی اعتبارسنجی شوند. تا آن زمان workflow انتشار نباید فعال شود.

برای توصیه فنی مدل‌محور باید مدل، سال، کد موتور و دفترچه/بولتن رسمی سازنده بررسی شود. از تعمیم یک گرانروی، استاندارد یا فاصله سرویس به همه خودروها خودداری شود.

## Secrets
مقادیر Secret را در کد، issue یا گفتگو قرار ندهید. مقدار Secret از طریق این مخزن خوانده نمی‌شود. برای تولید متن پویا ممکن است `GEMINI_API_KEY` لازم باشد؛ اتصال و فعال‌سازی آن به معنی مجوز انتشار نیست.

## YouTube
workflow اجرای YouTube از شاخه کاری حذف شده است. برخی فایل‌های قدیمی و وابستگی‌های تاریخی هنوز در مخزن باقی مانده‌اند و باید همراه با بازبینی importها و تست‌ها در مرحله پاک‌سازی بعدی حذف شوند.
