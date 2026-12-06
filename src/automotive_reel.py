"""Render a generated Persian automotive item as a review-only Instagram Reel.

This module never publishes or contacts Buffer. Rendering is opt-in via --render.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import date
from pathlib import Path

from src import automotive_content_engine as engine
from src import mystery_short as renderer

ROOT = Path(__file__).resolve().parents[1]

STORY_DIR = ROOT / "output" / "automotive-short" / "stories"
STORY_SIZE = (1080, 1920)
STORY_FONT_ENV = "NABZ_CAPTION_FONT"
ACCENT = (232, 205, 157)
BRAND = "Kermanji Auto Care"
HANDLE = "@AutoService_Kermanji"
ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")

FALLBACK_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]


def _unavailable_azure_fa(*_args, **_kwargs):
    raise RuntimeError("engine azure-fa در این نسخه فعال نیست")


# نسخهٔ فعلی رندرر نام موتور azure-fa را در نگاشت صداهایش دارد ولی تابع آن را
# تعریف نکرده است؛ بدون این مقدار، ساختن نگاشت پیش از هر رندری NameError می‌دهد.
if not hasattr(renderer, "_azure_fa_synth"):
    renderer._azure_fa_synth = _unavailable_azure_fa


# صدای ریلزها فقط Gemini فارسی است.
#
# قبلاً اگر سهمیهٔ Gemini تمام می‌شد، رندر به‌طور خودکار روی موتور edge
# (fa-IR-FaridNeural) می‌افتاد؛ آن صدا تلفظ و لحن نامناسبی داشت و ویدیوهای
# ۲۰۲۶-۱۲-۰۶ و ۲۰۲۶-۱۲-۰۷ با آن ساخته شدند. از این پس هیچ موتور دیگری
# مجاز نیست: اگر Gemini در دسترس نباشد رندر با خطا متوقف می‌شود تا هیچ
# ویدیوی بدصدایی ساخته یا منتشر نشود.
ALLOWED_TTS_ENGINES = {"gemini-fa"}
_ORIGINAL_NARRATE = renderer.narrate


def _narrate_gemini_only(story, engine: str = "gemini-fa"):
    if engine not in ALLOWED_TTS_ENGINES:
        raise RuntimeError(
            f"موتور صدا «{engine}» برای ریلز مجاز نیست؛ تنها gemini-fa استفاده می‌شود."
        )
    try:
        return _ORIGINAL_NARRATE(story, engine)
    except RuntimeError as exc:
        raise RuntimeError(
            f"ساخت صدای فارسی با Gemini ناموفق بود ({exc}). "
            "برای اینکه ویدیوی بدصدا منتشر نشود رندر متوقف شد؛ "
            "سهمیهٔ Gemini را بررسی کن یا کلید دوم را در GEMINI_API_KEY_2 بگذار."
        ) from exc


renderer.narrate = _narrate_gemini_only


def preflight_voice() -> int:
    """پیش از رندر ۲۰ دقیقه‌ای، یک جملهٔ کوتاه با Gemini می‌سازد.

    اگر سهمیه تمام شده باشد اجرا در چند ثانیه با خطا تمام می‌شود (به‌جای
    سوزاندن بیست دقیقه رندر تصویر و بعد شکست خوردن روی صدا).
    """
    gemini = renderer.gemini_tts
    if not getattr(gemini, "KEYS", None):
        print("::error::GEMINI_API_KEY تنظیم نشده است؛ صدای فارسی Gemini لازم است.")
        return 2
    try:
        gemini.request("سلام", renderer.GEMINI_FA_STYLE, renderer.GEMINI_FA_VOICE, renderer.GEMINI_FA_MODEL)
    except Exception as exc:  # noqa: BLE001 - هر خطایی یعنی صدا آماده نیست
        print(f"::error::صدای Gemini در دسترس نیست: {exc}")
        return 1
    print("VOICE: ready")
    return 0


def caption_font_path() -> str | None:
    """فونت کپشن: متغیر محیطی، بعد فونت داخل ریپو، بعد فونت‌های سیستم."""
    candidates = [
        os.getenv(STORY_FONT_ENV, "").strip(),
        str(ROOT / "assets" / "fonts" / "Vazirmatn-Bold.ttf"),
        *FALLBACK_FONTS,
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def to_renderer_story(item: dict) -> dict:
    """Adapt the content engine schema to the existing vertical-video renderer."""
    raw_beats = item.get("beats") or []
    if len(raw_beats) != 6 or any(not str(x).strip() for x in raw_beats):
        raise ValueError("generated script must contain exactly six non-empty beats")
    visuals = [
        "photorealistic close-up of a car engine oil filler cap and clean workshop",
        "automotive technician inspecting a labelled engine oil container in a workshop",
        "macro view of engine lubrication components, realistic mechanical detail",
        "technician checking the vehicle owner's manual beside a car",
        "close-up of oil specification markings on a bottle, text not legible",
        "professional automotive service bay, clean vehicle maintenance scene",
    ]
    story = {
        "id": item["id"],
        "title": item["title"][:60],
        "beats": [
            {"text": str(text).strip(), "visual": visuals[i]}
            for i, text in enumerate(raw_beats)
        ],
        "tags": item.get("hashtags") or ["#نگهداری_خودرو"],
        "challenge": item.get("story", {}).get("frame_1", ""),
        "brand": item.get("brand") or BRAND,
        "handle": item.get("handle") or HANDLE,
        "caption": item.get("caption", ""),
        "technical_review": item.get("technical_review", ""),
    }
    renderer.validate_story(story)
    return story


# ---------------------------------------------------------------- story cards
def _gradient(size: tuple[int, int]):
    from PIL import Image

    width, height = size
    top, bottom = (11, 27, 35), (4, 8, 11)
    strip = Image.new("RGB", (1, height))
    pixels = strip.load()
    for y in range(height):
        ratio = y / max(height - 1, 1)
        pixels[0, y] = tuple(
            int(top[i] + (bottom[i] - top[i]) * ratio) for i in range(3)
        )
    return strip.resize((width, height))


def _wrap(draw, text: str, font, limit: int) -> list[str]:
    words, lines, current = str(text).split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        width = draw.textlength(candidate, font=font)
        if width <= limit or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def _visual_order(text: str) -> str:
    """وقتی Pillow بدون libraqm است، متن فارسی را دستی به ترتیب نمایش می‌آوریم."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(str(text)))
    except Exception:
        return str(text)


def _draw_rtl(draw, position, text, font, fill, stroke_width=0, stroke_fill=None):
    """متن فارسی را راست‌به‌چپ می‌کشد؛ متن لاتین (مثل هندل) دست‌نخورده می‌ماند."""
    plain = dict(
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
    )
    if not ARABIC_RE.search(str(text)):
        draw.text(position, str(text), **plain)
        return
    try:
        draw.text(position, text, direction="rtl", **plain)
    except Exception:
        draw.text(position, _visual_order(text), **plain)


def _fit_font(draw, text: str, start: int, limit_width: int, limit_height: int, path):
    from PIL import ImageFont

    size = start
    while size > 34:
        font = ImageFont.truetype(path, size) if path else ImageFont.load_default()
        lines = _wrap(draw, text, font, limit_width)
        line_height = int(size * 1.45)
        if len(lines) * line_height <= limit_height:
            return font, lines, line_height
        size -= 4
    font = ImageFont.truetype(path, 34) if path else ImageFont.load_default()
    return font, _wrap(draw, text, font, limit_width), int(34 * 1.45)


def render_story_cards(item: dict, day: date | None = None) -> list[Path]:
    """چهار کارت استوری ۱۰۸۰×۱۹۲۰ از متن‌های story_kitِ همان محتوا."""
    from PIL import Image, ImageDraw, ImageFont

    frames = [f for f in (item.get("story_kit") or []) if str(f.get("text", "")).strip()][:4]
    if not frames:
        return []
    path = caption_font_path()
    out_dir = STORY_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = (day or date.fromisoformat(item["date"])).isoformat()
    saved: list[Path] = []
    background = _gradient(STORY_SIZE)
    width, height = STORY_SIZE
    for index, frame in enumerate(frames, start=1):
        card = background.copy()
        draw = ImageDraw.Draw(card, "RGBA")

        # هالهٔ نرم پایین کادر برای خوانایی متن
        glow = Image.new("RGBA", (width, 720), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow)
        for step in range(24):
            alpha = int(120 * (step / 23) ** 1.6)
            glow_draw.rectangle(
                [0, 720 - (step + 1) * 30, width, 720], fill=(4, 8, 11, alpha)
            )
        card.paste(glow, (0, height - 720), glow)

        # نوار تزئینی بالا و نام برند
        draw.rectangle([0, 0, width, 12], fill=ACCENT + (255,))
        brand_font = ImageFont.truetype(path, 40) if path else ImageFont.load_default()
        brand_width = draw.textlength(BRAND, font=brand_font)
        _draw_rtl(draw, ((width - brand_width) / 2, 120), BRAND, brand_font, ACCENT + (235,))

        text = str(frame["text"]).strip()
        start_size = 108 if index == 1 else 84
        font, lines, line_height = _fit_font(
            draw, text, start_size, width - 190, 900, path
        )
        total = len(lines) * line_height
        y = (height - total) // 2 + (40 if index == 1 else 0)
        for line in lines:
            line_width = draw.textlength(line, font=font)
            x = (width - line_width) / 2
            _draw_rtl(draw, (x + 3, y + 5), line, font, (0, 0, 0, 150))
            _draw_rtl(
                draw,
                (x, y),
                line,
                font,
                (255, 255, 255, 255),
                stroke_width=2,
                stroke_fill=(0, 0, 0, 90),
            )
            y += line_height

        handle_font = ImageFont.truetype(path, 36) if path else ImageFont.load_default()
        handle_width = draw.textlength(HANDLE, font=handle_font)
        _draw_rtl(
            draw,
            ((width - handle_width) / 2, height - 210),
            HANDLE,
            handle_font,
            (255, 255, 255, 220),
        )

        # نقطه‌های پیشرفت
        dot, gap = 14, 34
        total_width = len(frames) * gap
        start_x = (width - total_width) // 2 + gap // 2
        for dot_index in range(len(frames)):
            color = ACCENT + (255,) if dot_index == index - 1 else (255, 255, 255, 90)
            cx = start_x + dot_index * gap
            draw.ellipse(
                [cx - dot // 2, height - 130, cx + dot // 2, height - 130 + dot],
                fill=color,
            )

        target = out_dir / f"{stamp}-{index}.jpg"
        card.convert("RGB").save(target, "JPEG", quality=92, optimize=True)
        saved.append(target)
    return saved


def render_one(day: date, count: int = 1) -> list[dict]:
    if count != 1:
        raise ValueError("Reel renderer currently accepts one item per run")
    generated = engine.generate(day=day, count=1, commit=False)
    story = to_renderer_story(generated[0])
    report = renderer.build(story)
    if not report.get("passed"):
        raise RuntimeError("renderer quality gate failed; archive not advanced")
    # Persist only after a complete, quality-gated render.
    persisted = engine.generate(day=day, count=1, commit=True)
    if persisted[0]["id"] != generated[0]["id"]:
        raise RuntimeError("content selection changed before archive commit")
    out = renderer.OUT
    metadata_path = out / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata.update({
        "title": story["title"],
        "description": story["caption"],
        "tags": story["tags"],
        "brand": story["brand"],
        "handle": story["handle"],
        "platform": "instagram",
        "publish_state": "review_only",
    })
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--render", action="store_true", help="Render images/voice/video for local review only")
    parser.add_argument("--story-cards", action="store_true", help="فقط چهار کارت استوری را بساز")
    parser.add_argument(
        "--voice-check",
        action="store_true",
        help="فقط بررسی کن صدای Gemini در دسترس است (بدون رندر)",
    )
    args = parser.parse_args()
    if args.voice_check:
        return preflight_voice()
    day = date.fromisoformat(args.date)
    preview = engine.generate(day=day, count=1, commit=False)[0]
    story = to_renderer_story(preview)
    print(f"{story['id']} | {story['title']} | {len(story['beats'])} beats")
    print(f"FONT: {caption_font_path() or 'سیستمی'}")
    if args.story_cards:
        cards = render_story_cards(preview, day)
        print("STORY_CARDS:", ", ".join(str(card) for card in cards) or "خالی")
        return 0 if cards else 1
    if args.render:
        report = render_one(day)
        cards = render_story_cards(preview, day)
        print("STORY_CARDS:", ", ".join(str(card) for card in cards) or "خالی")
        print("RENDER_QUALITY:", "PASS" if report["passed"] else "FAIL")
        print("OUTPUT:", renderer.OUT / "final_short.mp4")
    elif not args.dry_run:
        raise SystemExit("Choose --dry-run or --render. No publishing command exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
