"""Render a generated Persian automotive item as a review-only Instagram Reel.

This module never publishes or contacts Buffer. Rendering is opt-in via --render.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from src import automotive_content_engine as engine
from src import mystery_short as renderer

ROOT = Path(__file__).resolve().parents[1]


def _unavailable_azure_fa(*_args, **_kwargs):
    raise RuntimeError("engine azure-fa در این نسخه فعال نیست")


# نسخهٔ فعلی رندرر نام موتور azure-fa را در نگاشت صداهایش دارد ولی تابع آن را
# تعریف نکرده است؛ بدون این مقدار، ساختن نگاشت پیش از هر رندری NameError می‌دهد.
if not hasattr(renderer, "_azure_fa_synth"):
    renderer._azure_fa_synth = _unavailable_azure_fa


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
        "brand": "Kermanji Auto Care",
        "handle": "@AutoService_Kermanji",
        "caption": item.get("caption", ""),
        "technical_review": item.get("technical_review", ""),
    }
    renderer.validate_story(story)
    return story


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
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--render", action="store_true", help="Generate images/voice/video for local review only")
    args = parser.parse_args()
    day = date.fromisoformat(args.date)
    preview = engine.generate(day=day, count=1, commit=False)[0]
    story = to_renderer_story(preview)
    print(f"{story['id']} | {story['title']} | {len(story['beats'])} beats")
    if args.render:
        report = render_one(day)
        print("RENDER_QUALITY:", "PASS" if report["passed"] else "FAIL")
        print("OUTPUT:", renderer.OUT / "final_short.mp4")
    elif not args.dry_run:
        raise SystemExit("Choose --dry-run or --render. No publishing command exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
