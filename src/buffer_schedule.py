"""ارسال بسته محتوای روزانه به بافر (Buffer API) — یک ریلز ۲۰:۳۰ و استوری‌های همان روز.

بافر آپلود گروهی CSV را فقط برای «متن و یک عکس» پشتیبانی می‌کند و ویدیو/ریلز را
نمی‌پذیرد؛ بنابراین ریلز و استوری از راه Buffer API زمان‌بندی می‌شوند:

- Endpoint: https://api.buffer.com (GraphQL، هدر Authorization: Bearer <API key>)
- کلید API شخصی از publish.buffer.com/settings/api گرفته می‌شود و فقط در
  متغیر محیطی BUFFER_API_KEY نگهداری می‌شود؛ هرگز در فایل یا لاگ نوشته نمی‌شود.
- شناسه کانال اینستاگرام در BUFFER_CHANNEL_ID یا با --channel-id.
- زمان انتشار با dueAt (UTC) و mode: customScheduled تعیین می‌شود؛ ۲۰:۳۰ تهران
  می‌شود ۱۷:۰۰Z.
- ریلز: metadata.instagram.type = reel و shouldShareToFeed = true.
  استوری: metadata.instagram.type = story و shouldShareToFeed = false.
- فایل‌ها باید روی یک آدرس عمومی و پایدار باشند (بافر هنگام انتشار دانلود می‌کند).

اجرا:
    python -m src.buffer_schedule --days 7                  # فقط ساخت payload (dry-run)
    python -m src.buffer_schedule --days 1 --media-base https://cdn.example.com/kermanji
    BUFFER_API_KEY=... BUFFER_CHANNEL_ID=... python -m src.buffer_schedule --push
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from src.automotive_content_engine import today_tehran
from src.automotive_daily_pack import TEHRAN_OFFSET, build_pack, schedule_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "automotive-content" / "buffer_posts.json"
ENDPOINT = "https://api.buffer.com"
PLACEHOLDER_BASE = "https://media.example.com/kermanji"
THUMBNAIL_OFFSET_MS = 1500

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


def _asset_url(base: str, pattern: str, **tokens) -> str:
    return f"{base.rstrip('/')}/{pattern.format(**tokens).lstrip('/')}"


def build_posts(
    packs: list[dict],
    media_base: str | None = None,
    reel_pattern: str = "reels/{date}.mp4",
    story_pattern: str = "stories/{date}-{frame}.jpg",
    channel_id: str = "CHANNEL_ID",
    share_to_feed: bool = True,
) -> list[dict]:
    """payload آمادهٔ createPost برای هر ریلز و هر فریم استوری."""
    base = media_base or PLACEHOLDER_BASE
    placeholder = media_base is None
    posts: list[dict] = []
    for pack in packs:
        day = date.fromisoformat(pack["date"])
        frame_number = 0
        for row in schedule_rows(pack):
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
                    "firstComment": pack["first_comment"],
                }
            else:
                frame_number += 1
                url = _asset_url(base, story_pattern, date=pack["date"], frame=frame_number)
                assets = [{"image": {"url": url}}]
                text = row["text"]
                meta = {"type": "story", "shouldShareToFeed": False}

            posts.append(
                {
                    "kind": row["kind"],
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


def _post_graphql(api_key: str, post: dict, timeout: int = 30) -> dict:
    body = json.dumps({"query": MUTATION, "variables": {"input": post["input"]}}).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    result = (payload.get("data") or {}).get("createPost") or {}
    if result.get("message"):
        return {"ok": False, "message": result["message"]}
    post_data = result.get("post") or {}
    return {
        "ok": bool(post_data.get("id")),
        "id": post_data.get("id"),
        "dueAt": post_data.get("dueAt"),
    }


def push(api_key: str, posts: list[dict], timeout: int = 30) -> list[dict]:
    results = []
    for post in posts:
        try:
            outcome = _post_graphql(api_key, post, timeout=timeout)
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            outcome = {"ok": False, "message": str(error)}
        outcome["post"] = f"{post['date']} {post['time_tehran']} {post['kind']}"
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
    parser.add_argument("--push", action="store_true", help="ارسال واقعی به بافر (نیازمند BUFFER_API_KEY)")
    parser.add_argument(
        "--allow-placeholder", action="store_true", help="اجازه ارسال با آدرس رسانه ساختگی"
    )
    args = parser.parse_args(argv)

    start = date.fromisoformat(args.start) if args.start else today_tehran()
    packs = [build_pack(start + timedelta(days=offset)) for offset in range(max(args.days, 1))]
    posts = build_posts(
        packs,
        media_base=args.media_base,
        reel_pattern=args.reel_pattern,
        story_pattern=args.story_pattern,
        channel_id=args.channel_id,
        share_to_feed=not args.no_share_to_feed,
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

    api_key = os.environ.get("BUFFER_API_KEY", "").strip()
    if not api_key:
        print(
            "BUFFER_API_KEY تنظیم نشده است؛ از publish.buffer.com/settings/api بگیرید.",
            file=sys.stderr,
        )
        return 2
    if args.channel_id == "CHANNEL_ID" and not os.environ.get("BUFFER_CHANNEL_ID"):
        print("شناسه کانال اینستاگرام مشخص نیست: --channel-id یا BUFFER_CHANNEL_ID.", file=sys.stderr)
        return 2
    if any(post["placeholder_media"] for post in posts) and not args.allow_placeholder:
        print("آدرس رسانه ساختگی است؛ --media-base بدهید یا --allow-placeholder.", file=sys.stderr)
        return 2

    results = push(api_key, posts)
    failed = [result for result in results if not result.get("ok")]
    for result in results:
        mark = "OK" if result.get("ok") else "FAIL"
        detail = result.get("id") or result.get("message") or ""
        print(f"{mark} {result['post']} {detail}".strip())
    print(f"{len(results) - len(failed)} موفق، {len(failed)} ناموفق.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
