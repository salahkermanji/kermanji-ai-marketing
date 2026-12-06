#!/usr/bin/env python3
"""بانک محتوای دو ساله و بی‌پایان اینستاگرام برای Kermanji Auto Care (فارسی).

منبع حقیقت، کتابخانه دست‌نویس content/automotive_library_fa.json است همراه با
فایل‌های موضوع (automotive_topics_*.json)، قالب‌ها (automotive_formats_fa.json)
و فرمت‌های استوری (automotive_story_formats_fa.json).

ساخت کاملاً قطعی و بی‌پایان است و هرگز تمام نمی‌شود:
468 روز آزاد دست‌کم دو سال را پوشش می‌دهد.

اجرا:
    python -m src.automotive_content_bank --check
    python -m src.automotive_content_bank --export
    python -m src.automotive_content_bank --date 2026-12-06
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "content" / "automotive_library_fa.json"
TOPICS_GLOB = "automotive_topics_*.json"
EXPORT_DIR = ROOT / "output" / "automotive-bank"
CALENDAR = EXPORT_DIR / "CONTENT_CALENDAR_730.md"
CATEGORIES = ("روغن موتور", "سوخت و فیلترها", "سیالات خودرو", "نگهداری عمومی")
MAX_TITLE = 60
ASSET_KEYS = ("formats", "hooks", "ctas", "story_formats", "photo_story")
HORIZON_DAYS = 730  # دو سال کامل
EPOCH = date(2026, 1, 1)
LIBRARY_CACHE: dict | None = None


def norm(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).replace("\u200c", " ")
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip().lower()


def fingerprint(value: str) -> str:
    return hashlib.sha256(norm(value).encode("utf-8")).hexdigest()


def index_of(day: date) -> int:
    """شماره روز مطلق؛ پایه قطعی‌بودن و بی‌پایان بودن محتوا."""
    return (day - EPOCH).days


def _merge_topics(data: dict) -> list[dict]:
    rows: list[dict] = []
    paths = list(data.get("topics_files") or [])
    for path in sorted((ROOT / "content").glob(TOPICS_GLOB)):
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        if rel not in paths:
            paths.append(rel)
    for rel in paths:
        part = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        rows.extend(part.get("topics") or [])
    seen: set[str] = set()
    topics: list[dict] = []
    for row in rows:
        if row["id"] in seen:
            raise RuntimeError(f"موضوع تکراری در کتابخانه: {row['id']}")
        seen.add(row["id"])
        topics.append(row)
    return topics


def rotation_order(topics: list[dict]) -> list[dict]:
    """چیدمان روزانه طوری که دسته‌ها در طول سال یکنواخت پخش شوند، نه بلوکی."""
    buckets: dict[str, list[dict]] = {}
    for topic in topics:
        buckets.setdefault(topic["category"], []).append(topic)
    ranked = []
    for rank, category in enumerate(CATEGORIES):
        items = buckets.get(category, [])
        for position, topic in enumerate(items):
            ranked.append((round(position / max(len(items), 1), 6), rank, topic))
    ranked.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in ranked]


def load_library(path: Path | None = None) -> dict:
    global LIBRARY_CACHE
    target = path or LIBRARY
    if path is None and LIBRARY_CACHE is not None:
        return LIBRARY_CACHE
    data = json.loads(target.read_text(encoding="utf-8"))
    data["topics"] = _merge_topics(data)
    data["rotation"] = rotation_order(data["topics"])

    for rel in data.get("assets_files", []):
        part = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        for key in ASSET_KEYS:
            if part.get(key):
                data.setdefault(key, part[key])

    if len(data["topics"]) < 24:
        raise RuntimeError("کتابخانه محتوا باید حداقل ۲۴ موضوع داشته باشد.")
    for key in ("formats", "hooks", "ctas", "story_formats", "monthly_angles", "hashtag_sets"):
        if not data.get(key):
            raise RuntimeError(f"بخش «{key}» در کتابخانه محتوا خالی است.")
    if path is None:
        LIBRARY_CACHE = data
    return data


def cycle_days(library: dict) -> int:
    """طول چرخه کامل: هیچ جفت موضوع/قالب پیش از این تکرار نمی‌شود."""
    return len(library["rotation"]) * len(library["formats"])


def _beats(plan: list, atoms: dict, hook: str) -> list[str]:
    beats = []
    for role, prefix in plan:
        text = hook if role == "hook" else atoms[role]
        beats.append(f"{prefix}{text}".strip())
    return beats


def _on_screen(beats: list[str]) -> list[str]:
    """زیرنویس روی تصویر: هر بیت حداکثر یک خط خوانا."""
    lines = []
    for beat in beats:
        clean = beat.split(":")[-1].strip() if ":" in beat else beat
        lines.append(clean.split("،")[0].strip()[:46])
    return lines


def _hashtags(library: dict, category: str) -> list[str]:
    sets = library["hashtag_sets"]
    core = list(sets["core"])
    return (core + [tag for tag in sets.get(category, []) if tag not in core])[:9]


def _stories(library: dict, topic: dict, story_format: dict, cta: str) -> list[dict]:
    tokens = {
        "{s}": topic["subject"],
        "{a}": topic["action"],
        "{c}": topic["caution"],
        "{w}": topic["why"],
        "{q}": topic["question"],
    }

    def fill(text: str) -> str:
        for key, value in tokens.items():
            text = text.replace(key, value)
        return text

    frames = [
        {
            "frame": index,
            "text": fill(frame["text"]),
            "visual": frame["visual"],
            "sticker": frame["sticker"],
            "badge": library["handle"],
        }
        for index, frame in enumerate(story_format["frames"], start=1)
    ]
    frames.append(
        {
            "frame": len(frames) + 1,
            "text": cta,
            "visual": "قاب پایانی با لوگو، دکمه رزرو و نشان برند",
            "sticker": {"type": "link", "label": "رزرو نوبت"},
            "badge": library["handle"],
        }
    )
    return frames


def compose(library: dict, day: date) -> dict:
    topics = library["rotation"]
    formats = library["formats"]
    hooks = library["hooks"]
    ctas = library["ctas"]
    story_formats = library["story_formats"]
    month_angle = library["monthly_angles"][str(day.month)]

    i = index_of(day)
    total = len(topics)
    cycle = i // total  # شماره دور کامل؛ در دورهای بعد هوک/CTA عوض می‌شود
    topic = topics[i % total]
    fmt = formats[(cycle * 5 + i) % len(formats)]
    hook = hooks[(cycle * 7 + i * 3) % len(hooks)].replace("{s}", topic["subject"])
    hook_2 = hooks[(cycle * 7 + i * 3 + 13) % len(hooks)].replace("{s}", topic["subject"])
    cta = ctas[(cycle + i * 3) % len(ctas)]
    story_format = story_formats[(cycle + i * 3) % len(story_formats)]

    atoms = {
        "explain": topic["why"],
        "symptom": topic["symptom"],
        "action": topic["action"],
        "caution": topic["caution"],
        "question": topic["question"],
    }

    beats_1 = _beats(fmt["plan"], atoms, hook)
    plan_2 = [
        ["hook", ""],
        ["symptom", "علامتش اینه: "],
        ["action", "قدم اول: "],
        ["explain", "چرا؟ "],
        ["caution", "ولی "],
        ["question", ""],
    ]
    beats_2 = _beats(plan_2, atoms, hook_2)
    tags = _hashtags(library, topic["category"])

    caption_1 = "\n\n".join(
        [
            hook,
            f"{topic['why']}\n{topic['action']}",
            topic["question"],
            cta,
            " ".join(tags),
        ]
    )
    caption_2 = "\n\n".join(
        [
            f"تیپ سریع {month_angle['name']}: {topic['subject']}",
            f"{topic['symptom']} {topic['caution']}",
            cta,
            " ".join(tags[:7]),
        ]
    )

    return {
        "date": day.isoformat(),
        "date_mmdd": day.strftime("%m-%d"),
        "day_index": i,
        "cycle": cycle,
        "month": day.month,
        "month_name": month_angle["name"],
        "season": month_angle["season"],
        "seasonal_angle": month_angle["angle"],
        "category": topic["category"],
        "topic_id": topic["id"],
        "format_id": fmt["id"],
        "format_name": fmt["name"],
        "format_goal": fmt["goal"],
        "title": topic["subject"][:MAX_TITLE],
        "funnel": fmt["goal"],
        "reel_1": {
            "slot": library["publish_slots"]["reel_1"],
            "hook": hook,
            "beats": beats_1,
            "on_screen": _on_screen(beats_1),
            "caption": caption_1,
            "hashtags": tags,
            "cta": cta,
            "edit_note": fmt["note"],
        },
        "reel_2": {
            "slot": library["publish_slots"]["reel_2"],
            "hook": hook_2,
            "beats": beats_2,
            "on_screen": _on_screen(beats_2),
            "caption": caption_2,
            "hashtags": tags[:7],
            "cta": cta,
            "edit_note": "ذخیره روز: نسخه کوتاه برای روزهای پرکار؛ بیت کوتاه‌تر و متن درشت‌تر.",
        },
        "stories": _stories(library, topic, story_format, cta),
        "story_format": story_format["name"],
        "story_times": library["publish_slots"]["stories"],
        "first_comment": f"{topic['question']} 👇 {cta}",
        "fingerprint": fingerprint(" ".join(beats_1) + caption_1),
        "source_text": " ".join(beats_1),
        "technical_review": library["policy"]["technical"],
    }


def day_entry(day: date | None = None) -> dict:
    """بسته محتوای یک روز مشخص (پیش‌فرض: امروز به وقت تهران)."""
    from src.automotive_content_engine import today_tehran

    return compose(load_library(), day or today_tehran())


def horizon(start: date | None = None, days: int = HORIZON_DAYS) -> list[dict]:
    """بسته‌های یک بازه (پیش‌فرض: دو سال از EPOCH). هیچ محدودیت پایانی وجود ندارد."""
    library = load_library()
    first = start or EPOCH
    return [compose(library, first + timedelta(days=offset)) for offset in range(days)]


def build(days: int = HORIZON_DAYS, start: date | None = None) -> list[dict]:
    """سازگاری با نسخه قبلی: فهرست بسته‌های افق."""
    return horizon(start=start, days=days)


def _near_duplicate(rows: list[dict], window: int = 20, threshold: float = 0.9) -> list[str]:
    problems = []
    for index, row in enumerate(rows):
        for previous in rows[max(0, index - window): index]:
            ratio = SequenceMatcher(
                None, norm(row["source_text"]), norm(previous["source_text"])
            ).ratio()
            if ratio >= threshold:
                problems.append(f"{previous['date']} ~ {row['date']} (شباهت {ratio:.2f})")
    return problems


def validate(rows: list[dict] | None = None, days: int = HORIZON_DAYS) -> list[str]:
    rows = rows or horizon(days=days)
    library = load_library()
    problems: list[str] = []

    if len(rows) != days:
        problems.append(f"تعداد روزها باید {days} باشد، الان {len(rows)} است.")
    if len({row["date"] for row in rows}) != len(rows):
        problems.append("تاریخ تکراری در بانک وجود دارد.")
    if cycle_days(library) < days:
        problems.append(
            f"چرخه محتوا ({cycle_days(library)} روز) از افق {days} روز کوچک‌تر است."
        )

    seen_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    counts = {category: 0 for category in CATEGORIES}
    for row in rows:
        if row["category"] not in CATEGORIES:
            problems.append(f"{row['date']}: دسته نامعتبر {row['category']}")
        else:
            counts[row["category"]] += 1
        for key in ("reel_1", "reel_2"):
            beats = row[key]["beats"]
            if len(beats) != 6 or any(not str(beat).strip() for beat in beats):
                problems.append(f"{row['date']}/{key}: باید ۶ بیت غیرخالی داشته باشد.")
            if len(set(beats)) != len(beats):
                problems.append(f"{row['date']}/{key}: بیت تکراری دارد.")
            if not row[key]["caption"].strip():
                problems.append(f"{row['date']}/{key}: کپشن خالی است.")
            if len(row[key]["hashtags"]) < 3:
                problems.append(f"{row['date']}/{key}: هشتگ کافی ندارد.")
        if len(row["stories"]) < 3:
            problems.append(f"{row['date']}: استوری کمتر از ۳ فریم دارد.")
        if any(not frame["text"].strip() for frame in row["stories"]):
            problems.append(f"{row['date']}: فریم استوری خالی دارد.")
        if not row["title"].strip():
            problems.append(f"{row['date']}: عنوان خالی است.")
        if row["fingerprint"] in seen_ids:
            problems.append(f"{row['date']}: اثر انگشت تکراری.")
        seen_ids.add(row["fingerprint"])
        pair = (row["topic_id"], row["format_id"])
        if pair in seen_pairs:
            problems.append(
                f"{row['date']}: جفت موضوع/قالب «{pair[0]}+{pair[1]}» در افق تکرار شده است."
            )
        seen_pairs.add(pair)

    total = len(rows) or 1
    for category, weight in library["policy"]["distribution"].items():
        share = counts[category] * 100 / total
        if abs(share - weight) > 4:
            problems.append(
                f"سهم دسته «{category}» {share:.1f}% است و باید نزدیک {weight}% باشد."
            )

    problems.extend(_near_duplicate(rows))

    topic_ids = {topic["id"] for topic in library["topics"]}
    if not topic_ids.issuperset({row["topic_id"] for row in rows}):
        problems.append("موضوعی در بانک هست که در کتابخانه نیست.")
    return problems


def export_bank(rows: list[dict]) -> None:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    library = load_library()
    by_month: dict[str, list[dict]] = {}
    for row in rows:
        by_month.setdefault(str(row["date"])[:7], []).append(row)
    for month_key, month_rows in by_month.items():
        payload = {
            "schema_version": 1,
            "month": month_key,
            "brand": library["brand"],
            "handle": library["handle"],
            "language": library["language"],
            "days": month_rows,
        }
        (EXPORT_DIR / f"{month_key}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )

    lines = [
        "# تقویم محتوای دو ساله — Kermanji Auto Care",
        "",
        "این فایل خروجی خودکار src/automotive_content_bank.py است؛ دستی ویرایش نکنید.",
        f"برند: **{library['brand']}** — {library['handle']}",
        f"افق: {len(rows)} روز | طول چرخه بدون تکرار: {cycle_days(library)} روز",
        f"ریلز روزانه ساعت **{library['publish_slots']['reel_1']}** به وقت تهران، "
        f"استوری‌ها ساعت {'، '.join(library['publish_slots']['stories'])}.",
        "",
        "| تاریخ | عنوان | دسته | قالب | هدف قیف |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {row['date']} | {row['title']} | {row['category']} | {row['format_name']} | {row['funnel']} |"
        for row in rows
    ]
    CALENDAR.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="بانک محتوای دو ساله و بی‌پایان")
    parser.add_argument("--check", action="store_true", help="اعتبارسنجی بانک")
    parser.add_argument("--export", action="store_true", help="نوشتن JSON و تقویم در output/")
    parser.add_argument("--date", help="نمایش بسته یک روز (YYYY-MM-DD)")
    parser.add_argument("--days", type=int, default=HORIZON_DAYS, help="طول افق اعتبارسنجی")
    args = parser.parse_args(argv)

    if args.date:
        print(json.dumps(day_entry(date.fromisoformat(args.date)), ensure_ascii=False, indent=2))
        return 0

    rows = horizon(days=args.days)
    problems = validate(rows, days=args.days)
    if args.export and not problems:
        export_bank(rows)
        print(f"بانک صادر شد: {len(rows)} روز در {len({str(r['date'])[:7] for r in rows})} فایل ماهانه.")
    for problem in problems:
        print(f"::error title=content-bank::{problem}")
    if problems:
        print(f"{len(problems)} ایراد در بانک محتوا پیدا شد.", file=sys.stderr)
        return 1
    library = load_library()
    print(
        f"بانک محتوا سالم است: {args.days} روز، "
        f"{len(library['rotation'])} موضوع، چرخه بدون تکرار {cycle_days(library)} روز."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
