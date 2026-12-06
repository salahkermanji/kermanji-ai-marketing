"""بسته محتوای روزانه و تقویم انتشار: یک ریلز در بهترین زمان ایران + استوری‌های همان محتوا.

هر روز یک ریلز (پیش‌فرض ۲۰:۳۰ به وقت تهران، پیک مصرف اینستاگرام در ایران) و
چهار فریم استوری که از همان موضوع روز ساخته می‌شوند: تیزر پیش از ریلز و دو
فریم پس از آن. یک ریلز ذخیره هم برای روزهای پرکار کنار گذاشته می‌شود.

با --schedule N یک تقویم غلتان N روزه ساخته می‌شود: schedule.csv برای شیت و
schedule.ics برای گوگل‌کلندر (زمان‌ها به UTC تبدیل می‌شوند).

این ماژول هیچ‌جا منتشر نمی‌کند؛ انتشار دستی و با تأیید صاحب برند است.

اجرا:
    python -m src.automotive_daily_pack --date 2026-12-06
    python -m src.automotive_daily_pack --write
    python -m src.automotive_daily_pack --schedule 14
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.automotive_content_bank import day_entry
from src.automotive_content_engine import today_tehran

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "automotive-content"
TEHRAN_OFFSET = timedelta(hours=3, minutes=30)  # ایران از ۲۰۲۲ ساعت تابستانی ندارد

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


def _reel(entry: dict, key: str) -> dict:
    reel = entry[key]
    return {
        "publish_at": reel["slot"],
        "hook": reel["hook"],
        "beats": reel["beats"],
        "on_screen": reel["on_screen"],
        "caption": reel["caption"],
        "hashtags": reel["hashtags"],
        "cta": reel["cta"],
        "edit_note": reel["edit_note"],
    }


def build_pack(day: date | None = None) -> dict:
    day = day or today_tehran()
    entry = day_entry(day)
    reel = _reel(entry, "reel_1")
    return {
        "brand": "Kermanji Auto Care",
        "handle": "@AutoService_Kermanji",
        "date": day.isoformat(),
        "jalali": jalali_label(day),
        "weekday": WEEKDAYS[day.weekday()],
        "local_time": "Asia/Tehran",
        "season": entry["season"],
        "seasonal_angle": entry["seasonal_angle"],
        "title": entry["title"],
        "category": entry["category"],
        "format": entry["format_name"],
        "funnel_goal": entry["funnel"],
        "schedule": {
            "reel": reel["publish_at"],
            "stories": entry["story_times"],
            "why": "بازه ۲۰:۰۰ تا ۲۲:۳۰ پیک مصرف اینستاگرام در ایران است؛ ۲۰:۳۰ برای ریلز "
            "انتخاب شده و استوری اول پیش از ریلز، دو استوری پس از آن.",
        },
        "reel": reel,
        "spare_reel": _reel(entry, "reel_2"),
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
            "ریلز ساعت ۲۰:۳۰ و استوری‌ها در سه بازه همان روز",
            "هشتگ‌ها در انتهای کپشن و در کامنت اول تکرار نشود",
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
        f"**زمان‌بندی:** ریلز {pack['schedule']['reel']} — استوری‌ها "
        f"{'، '.join(pack['schedule']['stories'])} (به وقت تهران)",
        "",
        f"## ریلز روز — انتشار {pack['reel']['publish_at']}",
        "",
        f"**هوک:** {pack['reel']['hook']}",
        "",
        "**بیت‌ها:**",
    ]
    lines += [f"{index}. {beat}" for index, beat in enumerate(pack["reel"]["beats"], start=1)]
    lines += ["", "**زیرنویس روی تصویر:**"]
    lines += [f"- {line}" for line in pack["reel"]["on_screen"]]
    lines += [
        "",
        "**کپشن:**",
        "",
        "```",
        pack["reel"]["caption"],
        "```",
        "",
        f"**راهنمای تدوین:** {pack['reel']['edit_note']}",
        "",
        "## استوری‌های همان محتوا",
        "",
        "| فریم | زمان | متن | استیکر | تصویر |",
        "| --- | --- | --- | --- | --- |",
    ]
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
        f"**ریلز ذخیره (اختیاری):** {pack['spare_reel']['publish_at']} — هوک: {pack['spare_reel']['hook']}",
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


def schedule_rows(pack: dict) -> list[dict]:
    """ردیف‌های زمان‌بندی یک روز: یک ریلز ۲۰:۳۰ و چهار فریم استوری همان محتوا."""
    rows = [
        {
            "date": pack["date"],
            "time": pack["reel"]["publish_at"],
            "kind": "reel",
            "slot": "ریلز اصلی",
            "title": pack["title"],
            "text": pack["reel"]["hook"],
            "caption": pack["reel"]["caption"],
            "hashtags": " ".join(pack["reel"]["hashtags"]),
            "note": " | ".join(pack["reel"]["beats"]),
        }
    ]
    times = pack["story_times"]
    for frame in pack["stories"]:
        rows.append(
            {
                "date": pack["date"],
                "time": times[min(frame["frame"] - 1, len(times) - 1)],
                "kind": "story",
                "slot": f"استوری {frame['frame']}",
                "title": pack["title"],
                "text": frame["text"],
                "caption": "",
                "hashtags": "",
                "note": frame["visual"],
            }
        )
    return rows


def render_schedule_csv(packs: list[dict]) -> str:
    """CSV برای ایمپورت در شیت یا ابزار زمان‌بندی؛ با BOM تا اکسل فارسی را درست بخواند."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["date", "time_tehran", "kind", "slot", "title", "text", "caption", "hashtags", "note"]
    )
    for pack in packs:
        for row in schedule_rows(pack):
            writer.writerow(
                [
                    row["date"],
                    row["time"],
                    row["kind"],
                    row["slot"],
                    row["title"],
                    row["text"],
                    row["caption"],
                    row["hashtags"],
                    row["note"],
                ]
            )
    return "\ufeff" + buffer.getvalue()


def _utc_stamp(day: date, clock: str) -> str:
    local = datetime.combine(day, datetime.strptime(clock, "%H:%M").time())
    return (local - TEHRAN_OFFSET).strftime("%Y%m%dT%H%M%SZ")


def _ics_escape(value: str) -> str:
    text = str(value or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return text.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def render_schedule_ics(packs: list[dict]) -> str:
    """تقویم ICS با زمان تهران (تبدیل‌شده به UTC) و یادآوری ۳۰ دقیقه قبل."""
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Kermanji Auto Care//Content Schedule//FA",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Kermanji Auto Care — Content",
        "X-WR-TIMEZONE:Asia/Tehran",
    ]
    for pack in packs:
        day = date.fromisoformat(pack["date"])
        for row in schedule_rows(pack):
            minutes = timedelta(minutes=30 if row["kind"] == "reel" else 10)
            local_start = datetime.combine(day, datetime.strptime(row["time"], "%H:%M").time())
            start = (local_start - TEHRAN_OFFSET).strftime("%Y%m%dT%H%M%SZ")
            end = (local_start + minutes - TEHRAN_OFFSET).strftime("%Y%m%dT%H%M%SZ")
            description = row["caption"] or row["text"]
            lines += [
                "BEGIN:VEVENT",
                f"UID:kermanji-{row['date']}-{row['kind']}-{row['time'].replace(':', '')}@autoservice-kermanji",
                f"DTSTAMP:{now}",
                f"DTSTART:{start}",
                f"DTEND:{end}",
                f"SUMMARY:{_ics_escape(row['slot'] + ' — ' + row['title'])}",
                f"DESCRIPTION:{_ics_escape(description)[:900]}",
                "LOCATION:Instagram @AutoService_Kermanji",
                "BEGIN:VALARM",
                "TRIGGER:-PT30M",
                "ACTION:DISPLAY",
                "DESCRIPTION:یادآوری انتشار",
                "END:VALARM",
                "END:VEVENT",
            ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def write_schedule(packs: list[dict], out_dir: Path | None = None) -> tuple[Path, Path]:
    target_dir = out_dir or OUT
    target_dir.mkdir(parents=True, exist_ok=True)
    csv_path = target_dir / "schedule.csv"
    ics_path = target_dir / "schedule.ics"
    csv_path.write_text(render_schedule_csv(packs), encoding="utf-8")
    ics_path.write_text(render_schedule_ics(packs), encoding="utf-8")
    return csv_path, ics_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="بسته محتوای روزانه و تقویم انتشار")
    parser.add_argument("--date", default=None, help="تاریخ میلادی YYYY-MM-DD (خالی = امروز تهران)")
    parser.add_argument("--write", action="store_true", help="نوشتن فایل‌های بسته در output/")
    parser.add_argument(
        "--schedule",
        type=int,
        default=0,
        metavar="DAYS",
        help="ساخت فایل زمان‌بندی CSV و ICS برای DAYS روز از تاریخ شروع",
    )
    args = parser.parse_args(argv)

    day = date.fromisoformat(args.date) if args.date else today_tehran()
    if args.schedule:
        packs = [build_pack(day + timedelta(days=offset)) for offset in range(args.schedule)]
        csv_path, ics_path = write_schedule(packs)
        print(f"CSV: {csv_path}")
        print(f"ICS: {ics_path}")
        print(f"{args.schedule} روز، {sum(len(schedule_rows(p)) for p in packs)} ردیف زمان‌بندی.")
        return 0

    pack = build_pack(day)
    if args.write:
        target = write_pack(pack)
        print(f"PACK: {target}")
    print(render_markdown(pack))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
