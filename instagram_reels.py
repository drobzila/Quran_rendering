"""Publish one local MP4 as an Instagram Reel using Meta's resumable upload API.

Required environment:
  IG_USER_ID, FB_PAGE_ACCESS_TOKEN, VIDEO_FILE, TITLE_FILE

This script publishes immediately when invoked. Scheduling is handled separately
by the GitHub Actions workflow; do not invoke it before the intended publish time.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{API_VERSION}"


def api_request(url: str, *, data: bytes | None = None,
                headers: dict[str, str] | None = None) -> dict:
    request = Request(
        url, data=data, headers=headers or {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urlopen(request, timeout=180) as response:
            raw = response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Meta API HTTP {exc.code}: {detail}") from None
    except URLError as exc:
        raise RuntimeError(f"Network error contacting Meta: {exc.reason}") from None

    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Meta API returned a non-JSON response") from None

    if isinstance(result, dict) and result.get("error"):
        error = result["error"]
        raise RuntimeError(
            f"Meta API error {error.get('code', '?')}: "
            f"{error.get('message', 'Unknown error')}"
        )
    return result


def publish_reel(video_path: Path, caption: str, ig_user_id: str, token: str) -> str:
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    file_size = video_path.stat().st_size
    if file_size <= 0:
        raise ValueError("Video file is empty")
    if file_size > 1_000_000_000:
        raise ValueError("Instagram Reels video exceeds the 1 GB limit")

    # 1) Create a resumable Instagram media container.
    create_data = urlencode({
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token,
    }).encode("utf-8")
    container = api_request(f"{GRAPH}/{ig_user_id}/media", data=create_data)
    container_id = container.get("id")
    upload_uri = container.get("uri")
    if not container_id or not upload_uri:
        raise RuntimeError(f"Meta did not return a container ID and upload URI: {container}")

    # 2) Upload the local MP4 bytes to the exact URI returned by Meta.
    upload_request = Request(
        upload_uri,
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
        with urlopen(upload_request, timeout=900) as response:
            upload_result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Instagram upload HTTP {exc.code}: {detail}") from None
    except URLError as exc:
        raise RuntimeError(f"Network error uploading Reel: {exc.reason}") from None

    if upload_result.get("success") is not True:
        raise RuntimeError(f"Meta did not confirm the video upload: {upload_result}")

    # 3) Poll until Meta has finished processing the uploaded video.
    status_url = (
        f"{GRAPH}/{container_id}?"
        + urlencode({"fields": "status_code,status", "access_token": token})
    )
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        status = api_request(status_url)
        code = status.get("status_code")
        print(f"Instagram container status: {code} - {status.get('status', '')}")
        if code == "FINISHED":
            break
        if code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram container processing failed: {status}")
        time.sleep(5)
    else:
        raise TimeoutError("Instagram video processing did not finish within 3 minutes")

    # 4) Publish only after processing has completed.
    publish_data = urlencode({
        "creation_id": str(container_id),
        "access_token": token,
    }).encode("utf-8")
    published = api_request(f"{GRAPH}/{ig_user_id}/media_publish", data=publish_data)
    media_id = published.get("id")
    if not media_id:
        raise RuntimeError(f"Meta did not return a published media ID: {published}")
    return str(media_id)


if __name__ == "__main__":
    required = ("IG_USER_ID", "FB_PAGE_ACCESS_TOKEN", "VIDEO_FILE", "TITLE_FILE")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise SystemExit("Missing required environment variables: " + ", ".join(missing))

    video = Path(os.environ["VIDEO_FILE"])
    title_file = Path(os.environ["TITLE_FILE"])
    if not title_file.is_file():
        raise SystemExit(f"Title file not found: {title_file}")
    caption = title_file.read_text(encoding="utf-8").strip()
    if not caption:
        raise SystemExit(f"Caption file is empty: {title_file}")

    try:
        media_id = publish_reel(
            video, caption, os.environ["IG_USER_ID"],
            os.environ["FB_PAGE_ACCESS_TOKEN"],
        )
    except Exception as exc:
        print(f"Instagram Reel publishing failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
    print(f"Instagram Reel published successfully. Media ID: {media_id}")
