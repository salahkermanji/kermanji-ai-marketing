"""Render a generated Persian automotive item as a review-only Instagram Reel.

This module never publishes or contacts Buffer. Rendering is opt-in via --render.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path

import numpy as np

from src import automotive_content_engine as engine
from src import mystery_short as renderer

ROOT = Path(__file__).resolve().parents[1]

STORY_DIR = ROOT / "output" / "automotive-short" / "stories"
STORY_SIZE = (1080, 1920)
STORY_BG_DIR = ROOT / "output" / "automotive-short" / "story-cards-bg"
# عکس پس‌زمینهٔ کارت‌های استوری؛ با 0 کارت‌ها فقط گرادیان می‌شوند (تست سریع).
STORY_PHOTOS = os.getenv("NABZ_STORY_PHOTOS", "1") != "0"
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


# ---------------------------------------------------------------- صدا و موسیقی ریلز
# جملهٔ پایانی هر ریلز: بلافاصله بعد از بیت آخر خوانده می‌شود (کاربر، ۷ دسامبر).
OUTRO = "اگر این محتوا برات مفید بود، ذخیره کن و پیج رو فالو کن."
# سرعت گفتار: کمی آرام‌تر از سرعت پیش‌فرض Gemini تا هر کلمه جدا و خوانا شنیده شود
# (۰.۹۲ ≈ ۸٪ آرام‌تر، بدون تغییر زیر و بمی صدا).
SPEECH_TEMPO = min(1.0, max(0.82, float(os.getenv("NABZ_FA_TEMPO", "0.92"))))
# راهنمای لحن: مکث کوتاه روی ویرگول، جمله‌های شمرده و کلمه‌های کامل.
CLEAR_STYLE = (
    "Native Iranian Persian (fa-IR), unmistakable contemporary standard Iranian Persian accent, "
    "male voice, warm clear mid-range tone, smooth and naturally resonant, "
    "friendly and confident professional automotive service advisor, approachable and trustworthy, "
    "authentic Iranian Persian phonology and prosody, natural Tehran/Iranian conversational rhythm, "
    "correct Persian vowels and consonants, natural ezafe pronunciation, fluent connected speech, "
    "clear Persian articulation without Arabic, Dari, Tajik, or English accent influence, "
    "calm unhurried teaching pace, every word fully and clearly articulated, "
    "a short natural breath at each comma and a soft full stop at the end of each sentence, "
    "no rushed or clipped words, gentle emphasis on important maintenance advice, "
    "no deep bass, no gravelly texture, no movie-trailer delivery, no exaggerated drama."
)

# صدای ریلزها فقط Gemini فارسی است.
#
# قبلاً اگر سهمیهٔ Gemini تمام می‌شد، رندر به‌طور خودکار روی موتور edge
# (fa-IR-FaridNeural) می‌افتاد؛ آن صدا تلفظ و لحن نامناسبی داشت و ویدیوهای
# ۲۰۲۶-۱۲-۰۶ و ۲۰۲۶-۱۲-۰۷ با آن ساخته شدند. از این پس هیچ موتور دیگری
# مجاز نیست: اگر Gemini در دسترس نباشد رندر با خطا متوقف می‌شود تا هیچ
# ویدیوی بدصدایی ساخته یا منتشر نشود.
ALLOWED_TTS_ENGINES = {"gemini-fa"}
_ORIGINAL_NARRATE = renderer.narrate


def _with_outro(story: dict) -> dict:
    """جملهٔ پایانی (ذخیره/فالو) را به بیت آخر می‌چسباند تا در انتهای ریلز شنیده شود."""
    outro = str(story.get("outro") or "").strip()
    if not outro:
        return story
    beats = [dict(beat) for beat in story["beats"]]
    beats[-1]["text"] = f"{str(beats[-1]['text']).rstrip()} {outro}"
    return {**story, "beats": beats}


def _narrate_gemini_only(story, engine: str = "gemini-fa"):
    if engine not in ALLOWED_TTS_ENGINES:
        raise RuntimeError(
            f"موتور صدا «{engine}» برای ریلز مجاز نیست؛ تنها gemini-fa استفاده می‌شود."
        )
    try:
        return _ORIGINAL_NARRATE(_with_outro(story), engine)
    except RuntimeError as exc:
        raise RuntimeError(
            f"ساخت صدای فارسی با Gemini ناموفق بود ({exc}). "
            "برای اینکه ویدیوی بدصدا منتشر نشود رندر متوقف شد. "
            "سهمیهٔ روزانهٔ Gemini ساعت ۰۰:۰۰ وقت پاسیفیک (۰۸:۰۰ UTC، ۱۱:۳۰ تهران) "
            "از نو پر می‌شود و اجرای روزانه بعد از آن ساعت انجام می‌شود."
        ) from exc


renderer.narrate = _narrate_gemini_only


# ---------------------------------------------------------------- clarity (صدا و موسیقی)
def _stretch(wav: Path, tempo: float) -> None:
    """خواندن را آرام‌تر می‌کند (بدون تغییر زیر و بمی) تا جمله‌ها شمرده شنیده شوند."""
    if abs(tempo - 1.0) < 0.005:
        return
    slowed = wav.with_name(wav.stem + "_slow.wav")
    renderer.run_ffmpeg(
        ["-i", str(wav), "-af", f"atempo={tempo:.3f}", "-ac", "1",
         "-ar", str(renderer.SR), "-c:a", "pcm_s16le", str(slowed)]
    )
    slowed.replace(wav)


def _clearer_synth(text, wav):
    """صدای Gemini را آرام‌تر و خواناتر می‌کند؛ همان موتور و همان صدا."""
    words = _ORIGINAL_FA_SYNTH(text, wav)
    _stretch(Path(wav), SPEECH_TEMPO)
    return words


def _bandpass(x: np.ndarray, low: float = 70.0, high: float = 4200.0) -> np.ndarray:
    """بستر موسیقی را در بازهٔ صدای انسان نگه می‌دارد تا هیچ فرکانسی با کلمات نجنگد."""
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / renderer.SR)
    shape = (1 / (1 + (freqs / high) ** 4)) * (1 - 1 / (1 + (freqs / low) ** 4))
    return np.fft.irfft(spec * shape, n=len(x))


def _duck(voice: np.ndarray) -> np.ndarray:
    """ضریب موسیقی در هر لحظه: هنگام صحبت پایین، در سکوت‌ها کامل."""
    win = int(0.25 * renderer.SR)
    envelope = np.convolve(np.abs(voice), np.ones(win) / win, mode="same")
    envelope /= float(np.max(envelope)) or 1.0
    return 1.0 - 0.82 * np.clip(envelope * 3, 0, 1)  # هنگام صحبت ~۳۲ دسی‌بل پایین‌تر


def _bed_mix(voice: np.ndarray, music: np.ndarray, music_level: float = 0.16) -> np.ndarray:
    """صدای راوی دست‌نخورده می‌ماند؛ موسیقی فقط بستر است (کاربر، ۷ دسامبر)."""
    n = len(voice)
    music = music[:n] if len(music) >= n else np.pad(music, ((0, n - len(music)), (0, 0)))
    bed = music.copy()
    for channel in range(bed.shape[1]):
        bed[:, channel] = _bandpass(bed[:, channel])
    stereo = np.stack([voice, voice], axis=1) + bed * (music_level * _duck(voice))[:, None]
    peak = float(np.max(np.abs(stereo))) or 1.0
    return renderer.loudness(stereo * (0.95 / peak))


MUSIC_MOOD: dict = {"value": None}


def _topic_music(seconds: float, seed: int) -> np.ndarray:
    """موسیقی از مود هم‌موضوعِ همان ریلز ساخته می‌شود (garage / drive / alert)."""
    from src import music_mood

    mood = MUSIC_MOOD["value"]
    if mood:
        try:
            out = music_mood.score(seconds, seed, mood)
            if out is not None:
                print(f"[auto-care] music mood: {mood}", flush=True)
                return out / (float(np.max(np.abs(out))) or 1.0)
        except Exception as exc:  # noqa: BLE001 - موسیقی هرگز نباید رندر را بشکند
            print(
                f"[auto-care] music mood {mood} failed: {type(exc).__name__}: {str(exc)[:120]}",
                flush=True,
            )
    return _ORIGINAL_MUSIC(seconds, seed)


_ORIGINAL_MUSIC = renderer.make_music
_ORIGINAL_MIX = renderer.mix
_ORIGINAL_FA_SYNTH = getattr(renderer, "_gemini_fa_synth", None)
if _ORIGINAL_FA_SYNTH is not None:
    renderer.GEMINI_FA_STYLE = CLEAR_STYLE
    renderer._gemini_fa_synth = _clearer_synth
renderer.mix = _bed_mix
renderer.make_music = _topic_music


def preflight_voice() -> int:
    """پیش از رندر ۲۰ دقیقه‌ای، یک جملهٔ کوتاه با Gemini می‌سازد.

    اگر سهمیه تمام شده باشد اجرا در چند ثانیه با خطا تمام می‌شود (به‌جای
    سوزاندن بیست دقیقه رندر تصویر و بعد شکست خوردن روی صدا). جملهٔ آزمایشی
    در .tts_cache می‌ماند، پس بعد از اولین اجرا دیگر از سهمیهٔ روزانه سهمی
    برنمی‌دارد؛ با یک کلید هم یک ریلز در روز کامل از پس این سهمیه برمی‌آید.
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


# ---------------------------------------------------------------- visuals
# تصویر هر بیت باید با همان جمله‌ای که شنیده می‌شود بخواند. قبلاً هر شش بیت
# یک فهرست ثابت از تصاویر عمومی روغن‌گیری می‌گرفت و برای موضوع‌هایی مثل
# باتری، ترمز یا مکمل روغن هیچ ربطی به متن نداشت.
SCENE_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("اگزوز", "دود", "کاتالیست", "exhaust", "smoke"), "a car exhaust pipe with white and blue smoke rising, close-up, workshop background"),
    (("مکمل", "افزودنی", "additive"), "a row of engine-oil additive bottles on a workshop bench, one bottle being poured"),
    (("فیلتر روغن", "اویل فیلتر"), "a new oil filter in a mechanic's hand next to a used one, close-up"),
    (("فیلتر هوا", "هوای موتور"), "a dusty engine air filter lifted out of its housing, workshop close-up"),
    (("فیلتر کابین",), "a cabin air filter being replaced behind the glovebox, close-up"),
    (("گیربکس", "دنده", "اتوماتیک", "دیفرانسیل"), "an automatic transmission oil pan and gearbox service under a lifted car"),
    (("ضدیخ", "خنک", "رادیاتور", "جوش"), "a coolant reservoir with pink antifreeze and a radiator cap close-up"),
    (("ترمز", "لنت", "دیسک", "abs"), "worn brake pads beside a scored brake disc with the wheel removed"),
    (("باتری", "استارت", "دینام", "برق"), "corroded car battery terminals being cleaned with a wire brush"),
    (("تایر", "لاستیک", "باد", "فرمان"), "a tire tread depth check with a gauge, wheel close-up"),
    (("جلوبندی", "کمک فنر", "تعلیق", "طبق", "سیبک"), "a suspension shock absorber and steering components under a lifted car"),
    (("انژکتور", "سوخت", "پمپ", "فشار", "بنزین"), "fuel injectors and a fuel rail on a workshop bench, macro detail"),
    (("شمع", "جرقه", "کویل"), "spark plugs lined up on a clean workbench, macro close-up"),
    (("کولر", "کمپرسور", "گاز کولر", "درب"), "an air-conditioning compressor service in an engine bay"),
    (("دیاگ", "اسکنر", "چراغ هشدار", "خطا", "سنسور"), "a diagnostic scanner plugged into a car's OBD port, dashboard lights blurred"),
    (("روغن", "ویسکوزیته", "گرید", "sae", "10w", "5w"), "fresh golden engine oil being poured through a funnel into an engine"),
    (("تسمه", "زنجیر", "واشر", "نشتی"), "a worn serpentine belt and an oil seep on an engine block, close-up"),
    (("برف", "شیشه", "بخار"), "windshield washer fluid being poured while wipers rest on the glass"),
    (("سرویس", "بازرسی", "کارگاه", "تعویض"), "a clean modern oil-change service bay with a car on the lift"),
]
CAMERA_ANGLES = [
    "medium shot, natural workshop light",
    "extreme close-up detail, shallow depth of field",
    "low angle with dramatic side light",
    "over-the-shoulder view of the mechanic at work",
    "wide shot of the service bay",
    "top-down detail shot on a clean workbench",
]
DEFAULT_SCENE = "a clean modern oil-change service bay with a car on the lift"


def _scene_for(text: str, fallback: str = DEFAULT_SCENE) -> str:
    haystack = str(text).lower()
    for words, scene in SCENE_KEYWORDS:
        if any(word in haystack for word in words):
            return scene
    return fallback


def visuals_for_item(item: dict) -> list[str]:
    """برای هر بیت یک صحنهٔ هم‌خوان با همان جمله می‌سازد.

    اول از واژه‌های خود بیت، بعد از عنوان و دستهٔ روز؛ بنابراین تصاویر ویدیو
    همیشه به موضوع همان ریلز نزدیک می‌مانند.
    """
    beats = [str(beat) for beat in (item.get("beats") or [])]
    topic_text = " ".join(
        str(item.get(key, "")) for key in ("title", "category", "format_name")
    )
    fallback = _scene_for(topic_text)
    return [
        f"{_scene_for(beat, fallback)}, {CAMERA_ANGLES[index % len(CAMERA_ANGLES)]}"
        for index, beat in enumerate(beats)
    ]


def to_renderer_story(item: dict) -> dict:
    """Adapt the content engine schema to the existing vertical-video renderer."""
    raw_beats = item.get("beats") or []
    if len(raw_beats) != 6 or any(not str(x).strip() for x in raw_beats):
        raise ValueError("generated script must contain exactly six non-empty beats")
    visuals = visuals_for_item(item)
    from src import music_mood

    music_text = " ".join(
        [str(item.get("title", "")), str(item.get("category", "")), *(str(x) for x in raw_beats)]
    )
    MUSIC_MOOD["value"] = music_mood.automotive_mood(music_text)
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
        "outro": OUTRO,
        "music_mood": music_mood.automotive_mood(music_text),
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


def _scrim(size: tuple[int, int]):
    """پردهٔ تیرهٔ گرادیانی با تمرکز در میانهٔ کادر تا متن روی هر عکسی خوانا بماند."""
    from PIL import Image

    width, height = size
    strip = Image.new("L", (1, height))
    pixels = strip.load()
    for y in range(height):
        ratio = y / max(height - 1, 1)
        bell = max(0.0, 1.0 - abs(ratio - 0.46) / 0.34)
        pixels[0, y] = int(64 + 150 * (bell ** 1.15))
    return strip.resize(size)


def _rounded(draw, box, radius: int, fill=None, outline=None, width: int = 1):
    try:
        draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)
    except (AttributeError, TypeError):
        draw.rectangle(box, fill=fill, outline=outline, width=width)


def _pill(draw, center_x: int, top: int, text: str, font, filled: bool = False) -> int:
    """برچسب قرص‌شکل؛ نسخهٔ توپر برای دکمهٔ اقدام و نسخهٔ خط‌دار برای برچسب."""
    pad_x, pad_y = 44, 18
    text_width = draw.textlength(text, font=font)
    size = getattr(font, "size", 40)
    width = text_width + pad_x * 2
    height = size + pad_y * 2 + 10
    box = [center_x - width / 2, top, center_x + width / 2, top + height]
    if filled:
        _rounded(draw, box, height // 2, fill=ACCENT + (255,))
        fill = (8, 14, 18, 255)
    else:
        _rounded(draw, box, height // 2, outline=ACCENT + (215,), width=3)
        fill = ACCENT + (255,)
    _draw_rtl(draw, (center_x - text_width / 2, top + pad_y + 3), text, font, fill)
    return top + height


def _card_label(index: int, total: int, item: dict) -> str:
    if index == 1:
        return str(item.get("category") or "نگهداری خودرو")
    if index < total:
        return f"نکتهٔ {index - 1}"
    return "قدم بعدی"


def _story_photos(item: dict, frames: list[dict], stamp: str) -> list:
    """عکس پس‌زمینهٔ هر کارت از همان موضوع ریلز؛ اگر تولید تصویر نشد، گرادیان می‌ماند."""
    from PIL import Image, ImageOps

    if not STORY_PHOTOS:
        return [None] * len(frames)
    topic_text = " ".join(str(item.get(key, "")) for key in ("title", "category", "caption"))
    fallback = _scene_for(topic_text, "a clean modern oil-change service bay with a car on the lift")
    photos: list = []
    STORY_BG_DIR.mkdir(parents=True, exist_ok=True)
    for index, frame in enumerate(frames, start=1):
        scene = _scene_for(str(frame.get("text", "")), fallback)
        seed = int(hashlib.sha1(f"{stamp}-{index}".encode()).hexdigest()[:6], 16)
        target = STORY_BG_DIR / f"{stamp}-{index}.jpg"
        prompt = (
            f"{scene}, dark cinematic automotive workshop background, dramatic rim light, "
            f"empty space in the centre of the frame for a headline, {renderer.STYLE}"
        )
        try:
            source = renderer.generate_image(prompt, seed, target)
            photo = ImageOps.fit(Image.open(target).convert("RGB"), STORY_SIZE, method=Image.LANCZOS)
            photos.append(photo)
            print(f"[auto-care] story card {index} photo via {source}", flush=True)
        except Exception as exc:  # noqa: BLE001 - کارت بدون عکس هم باید ساخته شود
            print(
                f"[auto-care] story card {index} photo skipped: {type(exc).__name__}: {str(exc)[:160]}",
                flush=True,
            )
            photos.append(None)
    return photos


def render_story_cards(item: dict, day: date | None = None) -> list[Path]:
    """چهار کارت استوری ۱۰۸۰×۱۹۲۰ با عکس هم‌موضوع، تایپوگرافی درشت و نشان برند."""
    from PIL import Image, ImageDraw, ImageFont

    frames = [f for f in (item.get("story_kit") or []) if str(f.get("text", "")).strip()][:4]
    if not frames:
        return []
    path = caption_font_path()
    out_dir = STORY_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = (day or date.fromisoformat(item["date"])).isoformat()
    saved: list[Path] = []
    width, height = STORY_SIZE
    background = _gradient(STORY_SIZE)
    scrim = _scrim(STORY_SIZE)
    photos = _story_photos(item, frames, stamp)
    total = len(frames)

    for index, frame in enumerate(frames, start=1):
        photo = photos[index - 1] if index - 1 < len(photos) else None
        card = photo.copy() if photo is not None else background.copy()
        card.paste(Image.new("RGB", STORY_SIZE, (3, 7, 10)), (0, 0), scrim)
        draw = ImageDraw.Draw(card, "RGBA")

        # نوارهای پیشرفت بالای کادر، مثل استوری اینستاگرام
        margin, gap = 56, 10
        seg_width = (width - margin * 2 - gap * (total - 1)) / total
        for segment in range(total):
            x0 = margin + segment * (seg_width + gap)
            color = ACCENT + (255,) if segment < index else (255, 255, 255, 70)
            _rounded(draw, [x0, 58, x0 + seg_width, 67], 5, fill=color)

        # برند و هندل بالای کادر
        brand_font = ImageFont.truetype(path, 34) if path else ImageFont.load_default()
        handle_font = ImageFont.truetype(path, 32) if path else ImageFont.load_default()
        draw.text((margin, 112), BRAND, font=brand_font, fill=(255, 255, 255, 200))
        handle_width = draw.textlength(HANDLE, font=handle_font)
        draw.text(
            (width - margin - handle_width, 114),
            HANDLE,
            font=handle_font,
            fill=ACCENT + (235,),
        )

        # برچسب کادر (دسته یا شمارهٔ نکته)
        label_font = ImageFont.truetype(path, 40) if path else ImageFont.load_default()
        _pill(draw, width // 2, 300, _card_label(index, total, item), label_font)

        text = str(frame["text"]).strip()
        start_size = 96 if index == 1 else 76
        font, lines, line_height = _fit_font(draw, text, start_size, width - 180, 760, path)
        total_height = len(lines) * line_height
        y = (height - total_height) // 2 + (118 if index == 1 else 96)
        for line in lines:
            line_width = draw.textlength(line, font=font)
            x = (width - line_width) / 2
            _draw_rtl(draw, (x + 2, y + 6), line, font, (0, 0, 0, 165))
            _draw_rtl(
                draw,
                (x, y),
                line,
                font,
                (255, 255, 255, 255),
                stroke_width=3,
                stroke_fill=(3, 7, 10, 150),
            )
            y += line_height

        # خط تأکید زیر تیتر
        underline = 132
        _rounded(
            draw,
            [width / 2 - underline / 2, y + 26, width / 2 + underline / 2, y + 34],
            4,
            fill=ACCENT + (240,),
        )
        if index < total:
            hint_font = ImageFont.truetype(path, 34) if path else ImageFont.load_default()
            hint = "برای دیدن ادامه، ضربه بزن"
            hint_width = draw.textlength(hint, font=hint_font)
            _draw_rtl(
                draw,
                ((width - hint_width) / 2, y + 78),
                hint,
                hint_font,
                (232, 238, 244, 175),
            )

        # قاب پایانی: دکمهٔ اقدام
        if index == total:
            cta_font = ImageFont.truetype(path, 44) if path else ImageFont.load_default()
            _pill(draw, width // 2, height - 404, "رزرو نوبت در دایرکت", cta_font, filled=True)

        footer_font = ImageFont.truetype(path, 40) if path else ImageFont.load_default()
        footer = str(item.get("handle") or HANDLE)
        footer_width = draw.textlength(footer, font=footer_font)
        _draw_rtl(
            draw,
            ((width - footer_width) / 2, height - 192),
            footer,
            footer_font,
            (255, 255, 255, 230),
        )
        dot, dot_gap = 12, 32
        start_x = (width - (total * dot_gap)) // 2 + dot_gap // 2
        for dot_index in range(total):
            color = ACCENT + (255,) if dot_index == index - 1 else (255, 255, 255, 90)
            cx = start_x + dot_index * dot_gap
            draw.ellipse(
                [cx - dot // 2, height - 120, cx + dot // 2, height - 120 + dot],
                fill=color,
            )

        target = out_dir / f"{stamp}-{index}.jpg"
        card.convert("RGB").save(target, "JPEG", quality=93, optimize=True)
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
