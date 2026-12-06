"""بانک محتوای یک‌ساله اینستاگرام برای Kermanji Auto Care (فارسی).

منبع حقیقت، کتابخانه دست‌نویس `content/automotive_library_fa.json` است همراه با
فایل‌های موضوع (`topics_files`)، قالب‌ها (`automotive_formats_fa.json`) و فرمت‌های
استوری (`automotive_story_formats_fa.json`). از ترکیب قطعی (deterministic) این‌ها،
برای هر ۳۶۶ روز سال یک بسته کامل ساخته می‌شود: دو ریلز + استوری + کپشن + هشتگ.

چون ساخت قطعی است، بانک نیازی به فایل JSON چند‌مگابایتی در مخزن ندارد و هر بار
دقیقاً همان خروجی بازتولید می‌شود.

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
EXPORT_DIR = ROOT / "output" / "automotive-bank"
CALENDAR = EXPORT_DIR / "CONTENT_CALENDAR_365.md"
CATEGORIES = ("روغن موتور", "سوخت و فیلترها", "سیالات خودرو", "نگهداری عمومی")
MAX_TITLE = 60
ASSET_KEYS = ("formats", "hooks", "ctas", "story_formats", "photo_story")
LIBRARY_CACHE: dict | None = None


def norm(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).replace("\u200c", " ")
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip().lower()


def fingerprint(value: str) -> str:
    return hashlib.sha256(norm(value).encode("utf-8")).hexdigest()


def _merge_parts(data: dict, key: str) -> list:
    """خواندن فایل‌های جزء (موضوع، قالب، استوری) و ادغام آن‌ها."""
    rows = list(data.get(key) or [])
    for rel in data.get(f"{key}_files", []):
        part = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        rows.extend(part.get(key) or [])
    return rows


def load_library(path: Path | None = None) -> dict:
    global LIBRARY_CACHE
    target = path or LIBRARY
    if path is None and LIBRARY_CACHE is not None:
        return LIBRARY_CACHE
    data = json.loads(target.read_text(encoding="utf-8"))
    data["topics"] = _merge_parts(data, "topics")

    # قالب‌ها و فرمت‌های استوری در فایل‌های جداگانه نگهداری می‌شوند.
    for rel in data.get("assets_files", []):
        part = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        for key in ASSET_KEYS:
            if part.get(key):
                data.setdefault(key, part[key])

    if not isinstance(data.get("topics"), list) or len(data["topics"]) < 24:
        raise RuntimeError("کتابخانه محتوا باید حداقل ۲۴ موضوع داشته باشد.")
    for key in ("formats", "hooks", "ctas", "story_formats", "monthly_angles", "hashtag_sets"):
        if not data.get(key):
            raise RuntimeError(f"بخش «{key}» در کتابخانه محتوا خالی است.")
    if path is None:
        LIBRARY_CACHE = data
    return data


def year_days(year: int = 2024) -> list[date]:
    """۳۶۶ روز یک سال کبیسه؛ کلید هر روز MM-DD است و هر سال تکرار می‌شود."""
    start = date(year, 1, 1)
    return [start + timedelta(days=offset) for offset in range(366)]


def day_for_mmdd(mmdd: str, year: int = 2024) -> date:
    month, day = (int(part) for part in mmdd.split("-"))
    return date(year, month, day)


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
    topics = library["topics"]
    formats = library["formats"]
    hooks = library["hooks"]
    ctas = library["ctas"]
    story_formats = library["story_formats"]
    month_angle = library["monthly_angles"][str(day.month)]

    doy = day.timetuple().tm_yday
    topic = topics[(doy - 1) % len(topics)]
    cycle = (doy - 1) // len(topics)
    # قالب هر روز چرخش دارد تا هیچ جفت (موضوع، قالب) در سال تکرار نشود.
    fmt = formats[(cycle * 5 + (doy - 1)) % len(formats)]
    hook = hooks[(cycle * 7 + doy) % len(hooks)].replace("{s}", topic["subject"])
    hook_2 = hooks[(cycle * 7 + doy + 11) % len(hooks)].replace("{s}", topic["subject"])
    cta = ctas[(doy * 3 + cycle) % len(ctas)]
    story_format = story_formats[(doy * 3 + cycle) % len(story_formats)]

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
        "date_mmdd": day.strftime("%m-%d"),
        "day_of_year": doy,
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
            "edit_note": "نسخه سریع روز: بیت کوتاه‌تر، متن درشت‌تر، موسیقی کم‌حجم.",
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


def build(year: int = 2024) -> dict[int, list[dict]]:
    library = load_library()
    bank: dict[int, list[dict]] = {month: [] for month in range(1, 13)}
    for day in year_days(year):
        bank[day.month].append(compose(library, day))
    return bank


def _near_duplicate(rows: list[dict], window: int = 20, threshold: float = 0.9) -> list[str]:
    problems = []
    for index, row in enumerate(rows):
        for previous in rows[max(0, index - window): index]:
            ratio = SequenceMatcher(
                None, norm(row["source_text"]), norm(previous["source_text"])
            ).ratio()
            if ratio >= threshold:
                problems.append(
                    f"{previous['date_mmdd']} ~ {row['date_mmdd']} (شباهت {ratio:.2f})"
                )
    return problems


def validate(bank: dict[int, list[dict]] | None = None) -> list[str]:
    bank = bank or build()
    library = load_library()
    problems: list[str] = []
    rows = [row for month in sorted(bank) for row in bank[month]]

    if len(rows) != 366:
        problems.append(f"تعداد روزها باید ۳۶۶ باشد، الان {len(rows)} است.")
    dates = [row["date_mmdd"] for row in rows]
    if len(set(dates)) != len(dates):
        problems.append("تاریخ تکراری در بانک وجود دارد.")
    for month in range(1, 13):
        expected = len([day for day in year_days() if day.month == month])
        if len(bank.get(month, [])) != expected:
            problems.append(f"ماه {month}: {len(bank.get(month, []))} روز به‌جای {expected}.")

    seen_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    counts = {category: 0 for category in CATEGORIES}
    for row in rows:
        if row["category"] not in CATEGORIES:
            problems.append(f"{row['date_mmdd']}: دسته نامعتبر {row['category']}")
        else:
            counts[row["category"]] += 1
        for key in ("reel_1", "reel_2"):
            beats = row[key]["beats"]
            if len(beats) != 6 or any(not str(beat).strip() for beat in beats):
                problems.append(f"{row['date_mmdd']}/{key}: باید ۶ بیت غیرخالی داشته باشد.")
            if len(set(beats)) != len(beats):
                problems.append(f"{row['date_mmdd']}/{key}: بیت تکراری دارد.")
            if not row[key]["caption"].strip():
                problems.append(f"{row['date_mmdd']}/{key}: کپشن خالی است.")
            if len(row[key]["hashtags"]) < 3:
                problems.append(f"{row['date_mmdd']}/{key}: هشتگ کافی ندارد.")
        if len(row["stories"]) < 3:
            problems.append(f"{row['date_mmdd']}: استوری کمتر از ۳ فریم دارد.")
        if any(not frame["text"].strip() for frame in row["stories"]):
            problems.append(f"{row['date_mmdd']}: فریم استوری خالی دارد.")
        if not row["title"].strip():
            problems.append(f"{row['date_mmdd']}: عنوان خالی است.")
        if row["fingerprint"] in seen_ids:
            problems.append(f"{row['date_mmdd']}: اثر انگشت تکراری.")
        seen_ids.add(row["fingerprint"])
        pair = (row["topic_id"], row["format_id"])
        if pair in seen_pairs:
            problems.append(
                f"{row['date_mmdd']}: جفت موضوع/قالب «{pair[0]}+{pair[1]}» تکرار شده است."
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


def export_bank(bank: dict[int, list[dict]]) -> None:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    library = load_library()
    for month, rows in bank.items():
        payload = {
            "schema_version": 1,
            "month": month,
            "brand": library["brand"],
            "handle": library["handle"],
            "language": library["language"],
            "days": rows,
        }
        (EXPORT_DIR / f"{month:02d}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    lines = [
        "# تقویم محتوای یک‌ساله — Kermanji Auto Care",
        "",
        "این فایل خروجی خودکار `src/automotive_content_bank.py` است؛ دستی ویرایش نکنید.",
        f"برند: **{library['brand']}** — {library['handle']}",
        "هر روز: دو ریلز (۰۸:۳۰ و ۱۹:۳۰) + چهار فریم استوری.",
        "",
    ]
    for month, rows in bank.items():
        angle = library["monthly_angles"][str(month)]
        lines += [
            f"## ماه {month} — {angle['name']} ({angle['season']})",
            "",
            f"زاویه ماه: {angle['angle']}",
            "",
            "| روز | عنوان | دسته | قالب | هدف قیف |",
            "| --- | --- | --- | --- | --- |",
        ]
        lines += [
            f"| {row['date_mmdd']} | {row['title']} | {row['category']} | "
            f"{row['format_name']} | {row['funnel']} |"
            for row in rows
        ]
        lines.append("")
    CALENDAR.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="بانک محتوای یک‌ساله")
    parser.add_argument("--check", action="store_true", help="اعتبارسنجی بانک")
    parser.add_argument("--export", action="store_true", help="نوشتن JSON و تقویم در output/")
    parser.add_argument("--date", help="نمایش بسته یک روز (YYYY-MM-DD)")
    args = parser.parse_args(argv)

    if args.date:
        print(json.dumps(day_entry(date.fromisoformat(args.date)), ensure_ascii=False, indent=2))
        return 0

    bank = build()
    problems = validate(bank)
    if args.export and not problems:
        export_bank(bank)
        print(f"بانک صادر شد: {sum(len(rows) for rows in bank.values())} روز در ۱۲ فایل.")
    for problem in problems:
        print(f"::error title=content-bank::{problem}")
    if problems:
        print(f"{len(problems)} ایراد در بانک محتوا پیدا شد.", file=sys.stderr)
        return 1
    print("بانک محتوا سالم است: ۳۶۶ روز، بدون تکرار موضوع/قالب.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
