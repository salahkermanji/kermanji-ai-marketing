"""بسته محتوای روزانه اینستاگرام: دو ریلز + استوری + کپشن + تقویم.

این ماژول خروجی انسانی و ماشین‌خوان روز را می‌سازد و هیچ‌جا منتشر نمی‌کند.
انتشار همچنان دستی و با تأیید صاحب برند است.

اجرا:
    python -m src.automotive_daily_pack --date 2026-12-06
    python -m src.automotive_daily_pack --write
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from src.automotive_content_bank import day_entry
from src.automotive_content_engine import today_tehran

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "automotive-content"

WEEKDAYS = ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه")
JALALI_MONTHS = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)


def gregorian_to_jalali(day: date) -> tuple[int, int, int]:
    g_d_m = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    gy, gm, gd = day.year, day.month, day.day
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + (365 * gy)
        + ((gy2 + 3) // 4)
        - ((gy2 + 99) // 100)
        + ((gy2 + 399) // 400)
        + gd
        + g_d_m[gm - 1]
    )
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def jalali_label(day: date) -> str:
    jy, jm, jd = gregorian_to_jalali(day)
    return f"{WEEKDAYS[day.weekday()]} {jd} {JALALI_MONTHS[jm - 1]} {jy}"


def kpi_targets() -> dict:
    return {
        "نرخ سیو": "حداقل ۳٪ بازدید",
        "نرخ اشتراک‌گذاری": "حداقل ۱٪ بازدید",
        "تماشای کامل": "حداقل ۳۵٪",
        "دایرکت و نوبت": "حداقل ۲ پیام در روز",
        "نرخ پاسخ استوری": "حداقل ۸۰٪ استیکرها",
    }


def build_pack(day: date | None = None) -> dict:
    day = day or today_tehran()
    entry = day_entry(day)
    return {
        "brand": "Kermanji Auto Care",
        "handle": "@AutoService_Kermanji",
        "date": day.isoformat(),
        "jalali": jalali_label(day),
        "weekday": WEEKDAYS[day.weekday()],
        "season": entry["season"],
        "seasonal_angle": entry["seasonal_angle"],
        "title": entry["title"],
        "category": entry["category"],
        "format": entry["format_name"],
        "funnel_goal": entry["funnel"],
        "reels": [
            {
                "kind": "reel_1",
                "publish_at": entry["reel_1"]["slot"],
                "hook": entry["reel_1"]["hook"],
                "beats": entry["reel_1"]["beats"],
                "on_screen": entry["reel_1"]["on_screen"],
                "caption": entry["reel_1"]["caption"],
                "hashtags": entry["reel_1"]["hashtags"],
                "cta": entry["reel_1"]["cta"],
                "edit_note": entry["reel_1"]["edit_note"],
            },
            {
                "kind": "reel_2",
                "publish_at": entry["reel_2"]["slot"],
                "hook": entry["reel_2"]["hook"],
                "beats": entry["reel_2"]["beats"],
                "on_screen": entry["reel_2"]["on_screen"],
                "caption": entry["reel_2"]["caption"],
                "hashtags": entry["reel_2"]["hashtags"],
                "cta": entry["reel_2"]["cta"],
                "edit_note": entry["reel_2"]["edit_note"],
            },
        ],
        "stories": entry["stories"],
        "story_format": entry["story_format"],
        "story_times": entry["story_times"],
        "first_comment": entry["first_comment"],
        "technical_review": entry["technical_review"],
        "kpi_targets": kpi_targets(),
        "production_checklist": [
            "هوک در دو ثانیه اول، بدون مقدمه",
            "هر بیت یک تصویر و یک زیرنویس کوتاه",
            "صدا واضح، موسیقی زیر ۲۰٪ حجم صدا",
            "پلاک و چهره مشتری محو شده",
            "زیرنویس کامل فارسی روی ریلز",
            "کپشن بدون غلط املایی و با CTA روشن",
            "هشتگ‌ها در انتهای کپشن و در کامنت اول تکرار نشود",
            "استوری‌ها با استیکر و در چهار بازه زمانی",
        ],
    }


def render_markdown(pack: dict) -> str:
    lines = [
        f"# بسته محتوای {pack['jalali']} ({pack['date']})",
        "",
        f"**برند:** {pack['brand']} — {pack['handle']}",
        f"**موضوع:** {pack['title']}",
        f"**دسته:** {pack['category']} | **قالب:** {pack['format']} | **هدف:** {pack['funnel_goal']}",
        f"**فصل:** {pack['season']} — {pack['seasonal_angle']}",
        "",
    ]
    for reel in pack["reels"]:
        lines += [
            f"## {'ریلز اول' if reel['kind'] == 'reel_1' else 'ریلز دوم'} — انتشار {reel['publish_at']}",
            "",
            f"**هوک:** {reel['hook']}",
            "",
            "**بیت‌ها:**",
        ]
        lines += [f"{index}. {beat}" for index, beat in enumerate(reel["beats"], start=1)]
        lines += ["", "**زیرنویس روی تصویر:**"]
        lines += [f"- {line}" for line in reel["on_screen"]]
        lines += [
            "",
            "**کپشن:**",
            "",
            "```",
            reel["caption"],
            "```",
            "",
            f"**راهنمای تدوین:** {reel['edit_note']}",
            "",
        ]
    lines += ["## استوری‌ها", "", "| فریم | زمان | متن | استیکر | تصویر |", "| --- | --- | --- | --- | --- |"]
    times = pack["story_times"]
    for frame in pack["stories"]:
        slot = times[min(frame["frame"] - 1, len(times) - 1)]
        sticker = frame["sticker"]
        sticker_text = sticker.get("label") or "، ".join(sticker.get("options", [])) or sticker["type"]
        lines.append(
            f"| {frame['frame']} | {slot} | {frame['text']} | {sticker_text} | {frame['visual']} |"
        )
    lines += [
        "",
        f"**کامنت اول:** {pack['first_comment']}",
        "",
        f"**یادآوری فنی:** {pack['technical_review']}",
        "",
        "## هدف‌های سنجش",
        "",
    ]
    lines += [f"- {name}: {value}" for name, value in pack["kpi_targets"].items()]
    lines += ["", "## چک‌لیست تولید", ""]
    lines += [f"- [ ] {item}" for item in pack["production_checklist"]]
    lines.append("")
    return "\n".join(lines)


def write_pack(pack: dict, out_dir: Path | None = None) -> Path:
    target = (out_dir or OUT) / pack["date"]
    target.mkdir(parents=True, exist_ok=True)
    (target / "pack.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (target / "pack.md").write_text(render_markdown(pack), encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="بسته محتوای روزانه")
    parser.add_argument("--date", default=None, help="تاریخ میلادی YYYY-MM-DD")
    parser.add_argument("--write", action="store_true", help="نوشتن فایل‌های بسته در output/")
    args = parser.parse_args(argv)

    day = date.fromisoformat(args.date) if args.date else today_tehran()
    pack = build_pack(day)
    if args.write:
        target = write_pack(pack)
        print(f"PACK: {target}")
    print(render_markdown(pack))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
