"""Publish a rendered Quran Short as a scheduled Facebook Page Reel."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{API_VERSION}"


def request_json(url: str, *, data: bytes | None = None, headers: dict[str, str] | None = None) -> dict:
    request = Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=180) as response:
            payload = response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Meta API HTTP {exc.code}: {detail}") from None
    except URLError as exc:
        raise RuntimeError(f"Network error contacting Meta: {exc.reason}") from None
    try:
        result = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Meta API returned a non-JSON response") from None
    if isinstance(result, dict) and result.get("error"):
        error = result["error"]
        raise RuntimeError(
            f"Meta API error {error.get('code', '?')}: "
            f"{error.get('message', 'Unknown error')}"
        )
    return result


def publish_reel(video_path: Path, title: str, publish_at: str, page_id: str, token: str) -> None:
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    file_size = video_path.stat().st_size
    if file_size <= 0:
        raise ValueError(f"Video file is empty: {video_path}")

    publish_dt = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
    if publish_dt.tzinfo is None:
        raise ValueError("PUBLISH_AT must include a timezone")
    publish_dt = publish_dt.astimezone(timezone.utc)
    publish_timestamp = int(publish_dt.timestamp())
    now = int(time.time())
    if publish_timestamp < now + 600:
        raise ValueError("Facebook scheduled_publish_time must be at least 10 minutes in the future")
    if publish_timestamp > now + 29 * 24 * 60 * 60:
        raise ValueError("Facebook scheduled_publish_time is too far in the future")

    # Phase 1: create an upload session.
    start = request_json(
        f"{GRAPH}/{page_id}/video_reels",
        data=urlencode({"upload_phase": "start", "access_token": token}).encode("utf-8"),
    )
    video_id = start.get("video_id")
    upload_url = start.get("upload_url")
    if not video_id or not upload_url:
        raise RuntimeError(f"Meta did not return an upload session: {start}")

    # Phase 2: transfer the local MP4 to Meta's upload endpoint.
    upload_request = Request(
        upload_url,
        data=video_path.read_bytes(),
        headers={
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
        method="POST",
    )
    try:
        with urlopen(upload_request, timeout=600) as response:
            upload_result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Meta upload HTTP {exc.code}: {detail}") from None
    if upload_result.get("success") is not True:
        raise RuntimeError(f"Meta did not confirm video upload: {upload_result}")

    # Phase 3: schedule the Reel.
    description = (
        "🌿 نسمات القرآن | ذكرٌ وطمأنينة\n\n"
        f"📖 {title.strip()}\n\n"
        "اترك للحظةٍ من يومك نصيبًا من القرآن؛ استمع بتدبّر، وشارك الخير لعلّ هذه التلاوة تكون سببًا في طمأنينة قلبٍ آخر.\n\n"
        "🤍 ما الآية التي لامست قلبك؟ اكتبها في تعليق، وشارك المقطع مع من تحب.\n\n"
        "🤲 ولا تنسوا أهلنا في غزة من الدعاء، نسأل الله لهم الفرج والأمن والسلام.\n\n"
        "#نسمات_القرآن #القرآن_الكريم #تلاوة_خاشعة #قرآن #Quran #Islam #Shorts #غزة #فلسطين #ادخلوا_الكرافانات_إلى_غزة_فوراً"
    )
    finish_data = {
        "upload_phase": "finish",
        "video_id": str(video_id),
        "video_state": "SCHEDULED",
        "scheduled_publish_time": str(publish_timestamp),
        "title": title,
        "description": description,
        "access_token": token,
    }
    finish = request_json(
        f"{GRAPH}/{page_id}/video_reels",
        data=urlencode(finish_data).encode("utf-8"),
    )
    if finish.get("success") is not True:
        raise RuntimeError(f"Meta did not confirm Reel scheduling: {finish}")

    print(f"Facebook Reel scheduled successfully. Video ID: {video_id}")
    print(f"Scheduled time (UTC): {publish_dt.isoformat()}")


if __name__ == "__main__":
    required = ("FB_PAGE_ID", "FB_PAGE_ACCESS_TOKEN", "VIDEO_FILE", "TITLE_FILE", "PUBLISH_AT")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise SystemExit("Missing required environment variables: " + ", ".join(missing))
    title_path = Path(os.environ["TITLE_FILE"])
    if not title_path.is_file():
        raise SystemExit(f"Title file not found: {title_path}")
    title = title_path.read_text(encoding="utf-8").strip()
    if not title:
        raise SystemExit(f"Title file is empty: {title_path}")
    publish_reel(
        Path(os.environ["VIDEO_FILE"]),
        title,
        os.environ["PUBLISH_AT"],
        os.environ["FB_PAGE_ID"],
        os.environ["FB_PAGE_ACCESS_TOKEN"],
    )
