"""ارسال بسته محتوای روزانه به بافر (Buffer API) — یک ریلز ۲۰:۳۰ و استوری‌های همان روز.

بافر آپلود گروهی CSV را فقط برای «متن و یک عکس» پشتیبانی می‌کند و ویدیو/ریلز را
نمی‌پذیرد؛ بنابراین ریلز و استوری از راه Buffer API زمان‌بندی می‌شوند:

- Endpoint: `https://api.buffer.com` (GraphQL، هدر `Authorization: Bearer <API key>`)
- کلید API شخصی از `publish.buffer.com/settings/api` گرفته می‌شود و فقط در
  متغیر محیطی `BUFFER_API_KEY` نگه‌داری می‌شود؛ هرگز در فایل یا لاگ نوشته نمی‌شود.
- شناسه کانال اینستاگرام در `BUFFER_CHANNEL_ID` یا با `--channel-id`.
- زمان انتشار با `dueAt` (UTC) و `mode: customScheduled` تعیین می‌شود؛ ۲۰:۳۰ تهران
  می‌شود ۱۷:۰۰Z.
- ریلز: `metadata.instagram.type = reel` و `shouldShareToFeed = true`.
  استوری: `metadata.instagram.type = story` و `shouldShareToFeed = false`.
- «کامنت اول» فقط با `--first-comment` فرستاده می‌شود؛ بافر در پلن رایگان آن را
  رد می‌کند (`First comment requires a paid plan`).
- فایل‌ها باید روی یک آدرس عمومی و پایدار باشند (بافر هنگام انتشار دانلود می‌کند).

اجرا:
    python -m src.buffer_schedule --days 7                  # فقط ساخت payload (dry-run)
    python -m src.buffer_schedule --days 1 --media-base https://cdn.example.com/kermanji
    BUFFER_API_KEY=... BUFFER_CHANNEL_ID=... python -m src.buffer_schedule --push
    BUFFER_API_KEY=... python -m src.buffer_schedule --list-channels
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.automotive_content_engine import today_tehran
from src.automotive_daily_pack import TEHRAN_OFFSET, build_pack, schedule_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "automotive-content" / "buffer_posts.json"
ENDPOINT = "https://api.buffer.com"
PLACEHOLDER_BASE = "https://media.example.com/kermanji"
THUMBNAIL_OFFSET_MS = 1500
# حداقل فاصلهٔ امن بین «الان» و زمان انتشار. اگر اجرا دیر شروع شود (گیت‌هاب
# زمان‌بندی‌شده را تا یک ساعت دیر اجرا می‌کند) و زمان یک پست گذشته باشد، بافر
# آن را رد می‌کند یا به ته صف می‌برد؛ نتیجه‌اش استوریِ بیرون از ترتیب است.
GUARD_MINUTES = 15
# فاصلهٔ زمانی حداقلی بین دو پستِ پشت‌سرهم پس از جابه‌جایی.
SEQUENCE_GAP_MINUTES = 1
# دفتر ثبت پست‌های ساخته‌شده در بافر؛ هر پست بلافاصله بعد از موفقیت اینجا نوشته
# می‌شود تا اجرای دوبارهٔ همان روز پست تکراری نسازد (باگ ۲۰۲۶-۱۲-۰۶).
LEDGER_DIR = ROOT / "media" / "scheduled"

MUTATION = """
mutation CreatePost($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess {
      post { id dueAt status }
    }
    ... on MutationError {
      message
    }
  }
}
"""


def due_at(day: date, clock: str) -> str:
    """ساعت تهران به ISO 8601 در UTC (همان شکلی که بافر می‌خواهد)."""
    local = datetime.combine(day, datetime.strptime(clock, "%H:%M").time())
    return (local - TEHRAN_OFFSET).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _parse_due(stamp: str) -> datetime:
    """ISO 8601 بافر را به datetime ساده (UTC) تبدیل می‌کند."""
    return datetime.strptime(stamp.split(".")[0].rstrip("Z"), "%Y-%m-%dT%H:%M:%S")


def order_posts(
    posts: list[dict], now: datetime | None = None, guard_minutes: int = GUARD_MINUTES
) -> tuple[list[dict], list[dict]]:
    """پست‌ها را به ترتیب زمانی برمی‌گرداند و زمان‌های گذشته را جلو می‌برد.

    دو مشکل باگ ۲۰۲۶-۱۲-۰۸ را رفع می‌کند:
    ۱) پست‌ها به ترتیب `schedule_rows` فرستاده می‌شدند (اول ریلز، بعد استوری ۱
       و …) نه به ترتیب زمان؛ بافر پستی که دیر رسیده را ته صف می‌برد.
    ۲) اگر اجرا دیر شروع می‌شد، استوری ۱۲:۴۵ گذشته بود و رد یا جابه‌جا می‌شد.

    هر پستی که کمتر از `guard_minutes` با «الان» فاصله دارد به پایین‌ترین زمان
    امن جابه‌جا می‌شود، ولی ترتیب استوری‌ها و فاصلهٔ بین آن‌ها حفظ می‌شود.
    """
    moment = (now or datetime.now(timezone.utc)).replace(tzinfo=None)
    floor = moment + timedelta(minutes=guard_minutes)
    ordered: list[dict] = []
    shifted: list[dict] = []
    for post in sorted(posts, key=lambda item: item["input"]["dueAt"]):
        due = _parse_due(post["input"]["dueAt"])
        if due < floor:
            original = post["input"]["dueAt"]
            due = floor
            post["input"]["dueAt"] = due.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            post["shifted_from"] = original
            shifted.append(post)
        ordered.append(post)
        floor = max(floor, due + timedelta(minutes=SEQUENCE_GAP_MINUTES))
    return ordered, shifted


def _asset_url(base: str, pattern: str, **tokens) -> str:
    return f"{base.rstrip('/')}/{pattern.format(**tokens).lstrip('/')}"


def build_posts(
    packs: list[dict],
    media_base: str | None = None,
    reel_pattern: str = "reels/{date}.mp4",
    story_pattern: str = "stories/{date}-{frame}.jpg",
    channel_id: str = "CHANNEL_ID",
    share_to_feed: bool = True,
    include_stories: bool = True,
    first_comment: bool = False,
) -> list[dict]:
    """payload آمادهٔ createPost برای هر ریلز و هر فریم استوری."""
    base = media_base or PLACEHOLDER_BASE
    placeholder = media_base is None
    posts: list[dict] = []
    for pack in packs:
        day = date.fromisoformat(pack["date"])
        frame_number = 0
        for row in schedule_rows(pack):
            if row["kind"] != "reel" and not include_stories:
                continue
            if row["kind"] == "reel":
                url = _asset_url(base, reel_pattern, date=pack["date"])
                assets = [
                    {
                        "video": {
                            "url": url,
                            "metadata": {"thumbnailOffset": THUMBNAIL_OFFSET_MS},
                        }
                    }
                ]
                text = pack["reel"]["caption"]
                meta = {
                    "type": "reel",
                    "shouldShareToFeed": bool(share_to_feed),
                }
                if first_comment and pack.get("first_comment"):
                    meta["firstComment"] = pack["first_comment"]
            else:
                frame_number += 1
                url = _asset_url(base, story_pattern, date=pack["date"], frame=frame_number)
                assets = [{"image": {"url": url}}]
                text = row["text"]
                meta = {"type": "story", "shouldShareToFeed": False}

            posts.append(
                {
                    "kind": row["kind"],
                    "slot": "reel" if row["kind"] == "reel" else f"story-{frame_number}",
                    "date": pack["date"],
                    "time_tehran": row["time"],
                    "title": pack["title"],
                    "placeholder_media": placeholder,
                    "input": {
                        "text": text,
                        "channelId": channel_id,
                        "schedulingType": "automatic",
                        "mode": "customScheduled",
                        "dueAt": due_at(day, row["time"]),
                        "assets": assets,
                        "metadata": {"instagram": meta},
                    },
                }
            )
    return posts


def write_plan(posts: list[dict], path: Path | None = None) -> Path:
    target = path or OUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps({"mutation": MUTATION.strip(), "posts": posts}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    return target


def _graphql(api_key: str, query: str, variables: dict | None = None, timeout: int = 30) -> dict:
    """یک درخواست GraphQL به بافر؛ داده‌های `data` را برمی‌گرداند."""
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        payload = json.loads(response.read().decode("utf-8"))
    if payload.get("errors"):
        message = (payload["errors"][0] or {}).get("message") or "خطای نامشخص"
        raise RuntimeError(message)
    return payload.get("data") or {}


ORGS_QUERY = "query { account { organizations { id name } } }"
CHANNELS_QUERY = 'query {{ channels(input: {{organizationId: "{org_id}"}}) {{ id name service }} }}'


def discover(api_key: str, request=None) -> dict:
    """سازمان‌ها و کانال‌های حساب بافر را می‌خواند تا شناسه کانال اینستاگرام پیدا شود."""
    call = request or (lambda query: _graphql(api_key, query))
    organizations = ((call(ORGS_QUERY).get("account") or {}).get("organizations")) or []
    channels: list[dict] = []
    for organization in organizations:
        org_id = str(organization.get("id") or "").replace('"', "")
        if not org_id:
            continue
        found = call(CHANNELS_QUERY.format(org_id=org_id))
        for channel in found.get("channels") or []:
            entry = dict(channel)
            entry["organization"] = organization.get("name") or org_id
            channels.append(entry)
    instagram = [c for c in channels if str(c.get("service", "")).lower() == "instagram"]
    return {"organizations": organizations, "channels": channels, "instagram": instagram}


def render_channels(info: dict) -> str:
    """خروجی خوانا برای پیدا کردن شناسه کانال."""
    organizations = info.get("organizations") or []
    lines = [
        "سازمان‌ها: "
        + (", ".join(f"{o.get('name')} ({o.get('id')})" for o in organizations) or "پیدا نشد")
    ]
    if not info.get("channels"):
        lines.append("کانالی پیدا نشد؛ مطمئن شو پیج اینستاگرام در بافر وصل شده است.")
        return "\n".join(lines)
    lines.append("کانال‌ها:")
    for channel in info["channels"]:
        lines.append(f"  {channel.get('service')} | {channel.get('id')} | {channel.get('name')}")
    if info.get("instagram"):
        lines.append("")
        lines.append("این مقدار را در متغیر BUFFER_CHANNEL_ID بگذار:")
        for channel in info["instagram"]:
            lines.append(f"  BUFFER_CHANNEL_ID = {channel.get('id')}")
    else:
        lines.append("هیچ کانال اینستاگرامی وصل نیست.")
    return "\n".join(lines)


def _post_graphql(api_key: str, post: dict, timeout: int = 30) -> dict:
    data = _graphql(api_key, MUTATION, {"input": post["input"]}, timeout=timeout)
    result = data.get("createPost") or {}
    if result.get("message"):
        return {"ok": False, "message": result["message"]}
    post_data = result.get("post") or {}
    return {"ok": bool(post_data.get("id")), "id": post_data.get("id"), "dueAt": post_data.get("dueAt")}


def ledger_path(day: str, state_dir: Path | None = None) -> Path:
    return (state_dir or LEDGER_DIR) / f"{day}-buffer.json"


def load_ledger(day: str, state_dir: Path | None = None) -> dict:
    path = ledger_path(day, state_dir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_ledger(day: str, ledger: dict, state_dir: Path | None = None) -> Path:
    path = ledger_path(day, state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def ledger_key(post: dict) -> str:
    return f"{post['date']}:{post.get('slot') or post['kind']}"


def day_is_scheduled(day: str, state_dir: Path | None = None) -> bool:
    """آیا ریلز این تاریخ قبلاً در بافر ثبت شده است؟"""
    return f"{day}:reel" in load_ledger(day, state_dir)


def expected_slots(day: str, stories_dir: Path | None = None) -> list[str]:
    """کلیدهایی که باید در دفتر بافر باشند: ریلز و هر کارت استوری موجود."""
    folder = stories_dir or LEDGER_DIR.parent / "stories"
    try:
        count = len(list(folder.glob(f"{day}-*.jpg")))
    except OSError:
        count = 0
    return ["reel"] + [f"story-{index}" for index in range(1, count + 1)]


def missing_slots(
    day: str, state_dir: Path | None = None, stories_dir: Path | None = None
) -> list[str]:
    """پست‌هایی که هنوز در بافر ساخته نشده‌اند؛ خالی یعنی روز کامل است."""
    ledger = load_ledger(day, state_dir)
    return [
        slot for slot in expected_slots(day, stories_dir) if f"{day}:{slot}" not in ledger
    ]


def push(
    api_key: str,
    posts: list[dict],
    timeout: int = 30,
    state_dir: Path | None = None,
) -> list[dict]:
    """ارسال پست‌ها به بافر؛ هر پست فقط یک‌بار فرستاده می‌شود.

    پیش از هر ارسال دفتر ثبت خوانده می‌شود: پستی که قبلاً ساخته شده دوباره
    فرستاده نمی‌شود و بعد از هر موفقیت دفتر بلافاصله روی دیسک نوشته می‌شود،
    بنابراین اگر وسط کار خطایی رخ دهد اجرای بعدی فقط پست‌های جامانده را
    می‌فرستد (نه ریلز تکراری).
    """
    results = []
    ledgers: dict[str, dict] = {}
    posts, _shifted = order_posts(posts)
    for post in posts:
        day = post["date"]
        ledger = ledgers.setdefault(day, load_ledger(day, state_dir))
        key = ledger_key(post)
        label = f"{day} {post['time_tehran']} {post['kind']}"
        if key in ledger:
            results.append({"ok": True, "skipped": True, "id": ledger[key], "post": label})
            continue
        try:
            outcome = _post_graphql(api_key, post, timeout=timeout)
        except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as error:
            outcome = {"ok": False, "message": str(error)}
        if outcome.get("ok") and outcome.get("id"):
            ledger[key] = outcome["id"]
            save_ledger(day, ledger, state_dir)
        outcome["post"] = label
        if post.get("shifted_from"):
            outcome["shifted_from"] = post["shifted_from"]
            outcome["dueAt"] = post["input"]["dueAt"]
        results.append(outcome)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="زمان‌بندی ریلز و استوری در بافر")
    parser.add_argument("--start", default=None, help="تاریخ میلادی شروع YYYY-MM-DD")
    parser.add_argument("--days", type=int, default=1, help="چند روز (پیش‌فرض ۱)")
    parser.add_argument(
        "--media-base",
        default=None,
        help="آدرس عمومی پوشه رسانه؛ ریلز در reels/<date>.mp4 و استوری‌ها در stories/<date>-<frame>.jpg",
    )
    parser.add_argument("--reel-pattern", default="reels/{date}.mp4")
    parser.add_argument("--story-pattern", default="stories/{date}-{frame}.jpg")
    parser.add_argument("--channel-id", default=os.environ.get("BUFFER_CHANNEL_ID", "CHANNEL_ID"))
    parser.add_argument("--no-share-to-feed", action="store_true", help="ریلز در گرید پروفایل نباشد")
    parser.add_argument("--no-stories", action="store_true", help="فقط ریلز را زمان‌بندی کن (وقتی عکس استوری آماده نیست)")
    parser.add_argument("--first-comment", action="store_true", help="کامنت اول را بفرست (فقط پلن پرداختی بافر)")
    parser.add_argument("--push", action="store_true", help="ارسال واقعی به بافر (نیازمند BUFFER_API_KEY)")
    parser.add_argument(
        "--state-dir",
        default=None,
        help="پوشهٔ دفتر ثبت پست‌های ساخته‌شده (پیش‌فرض media/scheduled)",
    )
    parser.add_argument(
        "--reset-ledger",
        action="store_true",
        help="دفتر ثبت این تاریخ را پاک کن تا همهٔ پست‌ها از نو فرستاده شوند",
    )
    parser.add_argument(
        "--check-day",
        action="store_true",
        help="فقط بگو آیا همهٔ پست‌های این تاریخ (ریلز و استوری‌ها) ثبت شده‌اند (کد خروج ۰ = کامل)",
    )
    parser.add_argument("--allow-placeholder", action="store_true", help="اجازه ارسال با آدرس رسانه ساختگی")
    parser.add_argument(
        "--list-channels",
        action="store_true",
        help="نمایش شناسه سازمان‌ها و کانال‌ها برای پر کردن BUFFER_CHANNEL_ID",
    )
    args = parser.parse_args(argv)

    api_key = os.environ.get("BUFFER_API_KEY", "").strip()
    if args.list_channels:
        if not api_key:
            print("BUFFER_API_KEY تنظیم نشده است؛ از publish.buffer.com/settings/api بگیرید.", file=sys.stderr)
            return 2
        try:
            info = discover(api_key)
        except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as error:
            print(f"دریافت کانال‌ها ناموفق بود: {error}", file=sys.stderr)
            return 2
        print(render_channels(info))
        return 0 if info.get("instagram") else 1

    # Normalize harmless wrapping quotes sometimes introduced by shell/workflow inputs.
    raw_start = (args.start or "").strip()
    if len(raw_start) >= 2 and raw_start[0] == raw_start[-1] and raw_start[0] in {'"', "'"}:
        raw_start = raw_start[1:-1].strip()
    try:
        start = date.fromisoformat(raw_start) if raw_start else today_tehran()
    except ValueError:
        parser.error(f"--start باید به شکل YYYY-MM-DD باشد؛ مقدار دریافت‌شده: {args.start!r}")
    state_dir = Path(args.state_dir) if args.state_dir else None
    if args.reset_ledger:
        for offset in range(max(args.days, 1)):
            path = ledger_path((start + timedelta(days=offset)).isoformat(), state_dir)
            path.unlink(missing_ok=True)
        print(f"LEDGER RESET: {args.days} روز از {start}")

    if args.check_day:
        day = (start + timedelta(days=max(args.days, 1) - 1)).isoformat()
        missing = missing_slots(day, state_dir)
        if missing:
            # خروجی ۱ یعنی روز کامل نیست و اجرای بعدی باید پست‌های جامانده را بفرستد.
            print(f"{day}: MISSING {' '.join(missing)}")
            return 1
        print(f"{day}: complete")
        return 0

    packs = [build_pack(start + timedelta(days=offset)) for offset in range(max(args.days, 1))]
    posts = build_posts(
        packs,
        media_base=args.media_base,
        reel_pattern=args.reel_pattern,
        story_pattern=args.story_pattern,
        channel_id=args.channel_id,
        share_to_feed=not args.no_share_to_feed,
        include_stories=not args.no_stories,
        first_comment=args.first_comment,
    )
    plan_path = write_plan(posts)
    reels = [post for post in posts if post["kind"] == "reel"]
    stories = [post for post in posts if post["kind"] == "story"]
    print(f"PLAN: {plan_path}")
    print(f"{len(packs)} روز | {len(reels)} ریلز | {len(stories)} استوری")
    for post in posts[:3]:
        print(f"  {post['date']} {post['time_tehran']} {post['kind']} -> {post['input']['dueAt']}")

    if not args.push:
        print("حالت خشک: چیزی به بافر ارسال نشد. برای ارسال --push و BUFFER_API_KEY را بدهید.")
        return 0

    if args.channel_id == "CHANNEL_ID" and not os.environ.get("BUFFER_CHANNEL_ID"):
        print("شناسه کانال اینستاگرام مشخص نیست: --channel-id یا BUFFER_CHANNEL_ID.", file=sys.stderr)
        return 2
    if any(post["placeholder_media"] for post in posts) and not args.allow_placeholder:
        print("آدرس رسانه ساختگی است؛ --media-base بدهید یا --allow-placeholder.", file=sys.stderr)
        return 2

    results = push(api_key, posts, state_dir=state_dir)
    failed = [result for result in results if not result.get("ok")]
    for result in results:
        if result.get("skipped"):
            mark = "SKIP"
        else:
            mark = "OK" if result.get("ok") else "FAIL"
        print(f"{mark} {result['post']} {result.get('id') or result.get('message') or ''}".strip())
        if result.get("shifted_from"):
            print(f"  زمان {result['shifted_from']} گذشته بود → {result['dueAt']} (ترتیب حفظ شد)")
    print(f"{len(results) - len(failed)} موفق، {len(failed)} ناموفق.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
