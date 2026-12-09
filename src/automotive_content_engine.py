"""Persian automotive content generator for Kermanji Auto Care.

منبع اول محتوا بانک یک‌ساله (`automotive_content_bank`) است: برای هر تاریخ،
یک بسته آماده با دو ریلز و استوری وجود دارد. اگر بانک در دسترس نباشد،
از بذرهای موضوعی و سپس Gemini استفاده می‌شود؛ تفکیک‌پذیری (dedup) هرگز
دور زده نمی‌شود.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "content" / "automotive_topics_fa.json"
ARCHIVE = ROOT / "content" / "automotive_content_archive.json"
OUT = ROOT / "output" / "automotive-content"
CATEGORIES = ("روغن موتور", "سوخت و فیلترها", "سیالات خودرو", "نگهداری عمومی")
WEIGHTS = {"روغن موتور": 50, "سوخت و فیلترها": 20, "سیالات خودرو": 15, "نگهداری عمومی": 15}

# تهران UTC+3:30 است؛ اجرای گیت‌هاب روی UTC است و تاریخ باید تاریخ ایران باشد.
TEHRAN = timezone(timedelta(hours=3, minutes=30))
DUPLICATE_WINDOW_DAYS = 45
MAX_ARCHIVE_ROWS = 800


def today_tehran() -> date:
    return datetime.now(TEHRAN).date()


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).replace("\u200c", " ")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)).strip().lower()


def fp(s):
    return hashlib.sha256(norm(s).encode()).hexdigest()


def read(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def archive_load():
    a = read(ARCHIVE, {"schema_version": 1, "used": []})
    if not isinstance(a, dict) or not isinstance(a.get("used"), list):
        raise RuntimeError("Archive malformed; refusing to overwrite.")
    return a


def candidate_text(x):
    return " ".join(str(x.get(k, "")) for k in ("title", "hook", "explain", "symptom", "action", "caution", "question", "caption"))


def duplicate(s, used):
    n = norm(s)
    h = fp(s)
    for row in used:
        if row.get("fingerprint") == h:
            return True
        old = norm(row.get("source_text") or row.get("text", ""))
        if old and SequenceMatcher(None, n, old).ratio() >= 0.84:
            return True
    return False


def recent(used, days=DUPLICATE_WINDOW_DAYS, ref=None):
    """فقط ردیف‌های اخیر برای تفکیک‌پذیری؛ بانک سال بعد دوباره قابل استفاده است."""
    cutoff = (ref or today_tehran()) - timedelta(days=days)
    rows = []
    for row in used:
        try:
            if date.fromisoformat(str(row.get("date", ""))[:10]) >= cutoff:
                rows.append(row)
        except ValueError:
            continue
    return rows


def choose_category(used):
    counts = {c: sum(1 for x in used if x.get("category") == c) for c in CATEGORIES}
    total = sum(counts.values())
    # بزرگ‌ترین کمبود نسبت به سهم هدف؛ ترتیب ثابت برای نتیجه قطعی.
    return max(CATEGORIES, key=lambda c: (WEIGHTS[c] * (total + 1) / 100 - counts[c], -CATEGORIES.index(c)))


def gemini_topic(category, seed):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    prompt = (
        "به فارسی یک سناریوی آموزشی خودرو بساز. فقط JSON با کلیدهای "
        "title,hook,explain,symptom,action,caution,question برگردان. "
        "از توصیه مدل‌محور بدون منبع خودداری کن؛ درباره علایم عمومی و اقدام ایمن بنویس. "
        f"دسته: {category}. موضوع الهام: {seed.get('title', 'آموزش نگهداری خودرو')}. "
        "متن تازه و غیرتکراری، کوتاه و کاربردی."
    )
    body = json.dumps(
        {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.85, "responseMimeType": "application/json"}}
    ).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=" + key,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    required = ("title", "hook", "explain", "symptom", "action", "caution", "question")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
            raw = data["candidates"][0]["content"]["parts"][0]["text"]
            x = json.loads(raw)
            if any(not str(x.get(k, "")).strip() for k in required):
                raise ValueError("incomplete generated JSON")
            return {"id": "ai" + fp(json.dumps(x, ensure_ascii=False))[:16], "category": category, **x, "generated_by": "gemini-2.5-flash"}
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def make_item(topic, day, seq):
    hook = topic.get("hook") or f"یک نکته مهم درباره {topic['title']} وجود دارد که نباید از دست بدهید."
    explain = topic.get("explain") or "مشخصات قطعه و سیال به شرایط خودرو و آب‌وهوا بستگی دارد."
    symptom = topic.get("symptom") or "انتخاب نامناسب معمولاً بعد از چند هزار کیلومتر خود را نشان می‌دهد."
    action = topic.get("action") or "کد قطعه یا سیال را از دفترچه خودرو بردارید و در سرویس دوره‌ای انجام دهید."
    caution = topic.get("caution") or "برای تعمیر سخت، مدل و سال خودرو را با دستور سازنده تطبیق دهید."
    question = topic.get("question") or "شما چه تجربه‌ای داشتید؟"
    beats = [
        hook,
        explain,
        symptom,
        action,
        caution,
        "جمع‌بندی: مشخصات را دقیق کنید و سرویس را به‌موقع انجام دهید.",
    ]
    tags = ["#KermanjiAutoCare", "#AutoService_Kermanji", "#تعویض_روغن"]
    if topic["category"] == "روغن موتور":
        tags += ["#روغن_موتور", "#سرویس_خودرو"]
    elif topic["category"] == "سوخت و فیلترها":
        tags += ["#فیلتر_هوا", "#فیلتر_کابین"]
    elif topic["category"] == "سیالات خودرو":
        tags += ["#سیالات_خودرو", "#ضدیخ"]
    else:
        tags += ["#آموزش_خودرو", "#نگهداری_خودرو"]
    caption = (
        topic["title"]
        + "\n\n"
        + explain
        + " "
        + action
        + "\n\n"
        + "برای تعویض روغن و سرویس دوره‌ای، نوبت را از دایرکت رزرو کنید.\n\n"
        + " ".join(tags)
    )
    story = {
        "title": topic["title"],
        "frame_1": "سؤال امروز: " + question,
        "frame_2": "نکته: " + action,
        "frame_3": "برای توضیح کامل‌تر، دایرکت را چک کنید.",
        "handle": "@AutoService_Kermanji",
    }
    return {
        "id": f"auto-{day.isoformat()}-{topic['id']}-{seq}",
        "date": day.isoformat(),
        "brand": "Kermanji Auto Care",
        "handle": "@AutoService_Kermanji",
        "category": topic["category"],
        "topic_id": topic["id"],
        "title": topic["title"],
        "beats": beats,
        "caption": caption,
        "hashtags": tags,
        "story": story,
        "watermark": "@AutoService_Kermanji",
        "logo_text": "Kermanji Auto Care",
        "technical_review": "Model/year/engine-specific claims require OEM manual or official bulletin and a review date.",
    }


def item_from_bank(entry, day, seq=1):
    """تبدیل بسته بانک به آیتم سازگار با رندرکننده ریلز.

    seq=1 ریلز اول، seq=2 تیپ سریع روز و seq=3 نسخه بازچینی‌شده برای
    روزهایی است که سه ریلز لازم می‌شود؛ متن هر سه با هم یکتا است.
    """
    reel = dict(entry["reel_1"] if seq == 1 else entry["reel_2"])
    if seq >= 3:
        reel["beats"] = ["نسخه سوم: " + entry["reel_2"]["beats"][1]] + list(entry["reel_1"]["beats"])[::-1]
    story_frames = entry["stories"]
    return {
        "id": f"bank-{day.isoformat()}-{seq}",
        "date": day.isoformat(),
        "brand": "Kermanji Auto Care",
        "handle": "@AutoService_Kermanji",
        "category": entry["category"],
        "topic_id": entry["topic_id"],
        "title": entry["title"],
        "beats": reel["beats"],
        "caption": reel["caption"],
        "hashtags": reel["hashtags"],
        "story": {
            "title": entry["title"],
            "frame_1": story_frames[0]["text"],
            "frame_2": story_frames[1]["text"],
            "frame_3": story_frames[2]["text"],
            "handle": "@AutoService_Kermanji",
        },
        "watermark": "@AutoService_Kermanji",
        "logo_text": "Kermanji Auto Care",
        "technical_review": entry["technical_review"],
        "on_screen": reel["on_screen"],
        "cta": reel["cta"],
        "slot": reel["slot"],
        "format_name": entry["format_name"],
        "funnel": entry["funnel"],
        "seasonal_angle": entry["seasonal_angle"],
        "story_kit": story_frames,
    }


def _bank_entry(day):
    try:
        from src.automotive_content_bank import day_entry
    except Exception:
        return None
    try:
        return day_entry(day)
    except Exception as exc:  # بانک خراب نباید تولید روز را متوقف کند
        print(f"bank unavailable ({exc}); falling back to seeds")
        return None


def generate(day=None, count=1, commit=True):
    day = day or today_tehran()
    if not 1 <= count <= 3:
        raise ValueError("count must be 1..3")
    a = archive_load()
    used = a["used"]
    # ردیف‌های همین روز (از اجرای قبلی امروز) نباید مانع تولید امروز شوند.
    used = [row for row in used if str(row.get("date")) != day.isoformat()]
    results = []
    entry = _bank_entry(day)
    seeds = [] if entry else (read(BANK, {}).get("seeds") or [])
    if not entry and not seeds:
        raise RuntimeError("Topic seeds missing.")

    for seq in range(1, count + 1):
        recent_rows = recent(used, ref=day)
        if entry:
            item = item_from_bank(entry, day, seq)
            if duplicate(" ".join(item["beats"]) + item["caption"], recent_rows):
                raise RuntimeError("بانک روز با محتوای ۴۵ روز گذشته تکراری است؛ کتابخانه را ویرایش کنید.")
            selected = {"id": entry["topic_id"], "category": entry["category"]}
        else:
            cat = choose_category(used)
            options = [s for s in seeds if s["category"] == cat]
            selected = None
            for seed in options:
                x = dict(seed)
                if any(row.get("topic_id") == seed["id"] for row in recent_rows):
                    continue
                if not duplicate(candidate_text(x), recent_rows):
                    selected = x
                    break
            if selected is None:
                selected = gemini_topic(cat, options[0] if options else {"title": "نگهداری خودرو"})
            if selected is None:
                raise RuntimeError(f"Seeds exhausted for {cat}; configure GEMINI_API_KEY to continue generation.")
            if duplicate(candidate_text(selected), recent_rows):
                raise RuntimeError("Generated topic failed semantic duplicate check; retry on next run.")
            item = make_item(selected, day, seq)

        results.append(item)
        combined = "\n".join(item["beats"]) + "\n" + item["caption"]
        used.append(
            {
                "id": item["id"],
                "topic_id": selected["id"],
                "category": selected["category"],
                "date": day.isoformat(),
                "fingerprint": fp(combined),
                "text": combined,
                "source_text": " ".join(item["beats"]),
            }
        )

    if commit:
        if len(used) > MAX_ARCHIVE_ROWS:
            used = used[-MAX_ARCHIVE_ROWS:]
        a.update(schema_version=1, used=used, updated_at=datetime.now(timezone.utc).isoformat())
        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVE.write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"daily_{day.isoformat()}.json").write_text(
            json.dumps({"brand": "Kermanji Auto Care", "items": results}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return results


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=today_tehran().isoformat())
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    for x in generate(date.fromisoformat(a.date), a.count, not a.dry_run):
        print(x["id"], "|", x["category"], "|", x["title"])


if __name__ == "__main__":
    main()
