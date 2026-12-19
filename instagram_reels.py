"""Upload and immediately publish one Instagram Reel through Meta's resumable API."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{API_VERSION}"
QUEUE_FILE = Path("instagram_queue.json")
HASHTAGS = "#نسمات_القرآن #القرآن_الكريم #قرآن #تلاوة_خاشعة #آيات_قرآنية #islam #Quran #Reels"


def build_instagram_caption(title: str) -> str:
    """Create an Arabic-first, engaging Instagram caption for a Quran Reel."""
    clean_title = " ".join(title.split())
    return (
        "🌿 نسمات القرآن | ذكرٌ وطمأنينة\n\n"
        f"📖 {clean_title}\n\n"
        "خذ لحظة هدوء، واستمع بقلب حاضر، وتدبّر كلام الله.\n"
        "لعلّ هذه الآيات تكون لك نورًا وسكينة في يومك.\n\n"
        "🤍 إذا لامستك التلاوة، شاركها مع من تحب، واكتب لنا الآية التي أثّرت فيك.\n\n"
        + HASHTAGS
    )


def api_request(url: str, *, data: bytes | None = None,
                headers: dict[str, str] | None = None, timeout: int = 180) -> dict:
    request = Request(
        url, data=data, headers=headers or {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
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


def container_status(container_id: str, token: str) -> dict:
    url = (
        f"{GRAPH}/{container_id}?"
        + urlencode({"fields": "status_code,status", "access_token": token})
    )
    return api_request(url)



def ensure_aac_audio(video_path: Path) -> Path:
    """Return an Instagram-ready MP4, transcoding only the audio when needed."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "stream=codec_type,codec_name", "-of", "json", str(video_path),
            ],
            check=True, capture_output=True, text=True, timeout=30,
        )
        streams = json.loads(result.stdout).get("streams", [])
    except FileNotFoundError:
        raise RuntimeError("ffprobe is missing; install ffmpeg before Instagram upload.") from None
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "unknown ffprobe error").strip()[-1500:]
        raise RuntimeError(f"ffprobe could not inspect audio streams: {detail}") from None
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not inspect audio streams ({type(exc).__name__}).") from None

    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not audio:
        raise ValueError("Rendered Reel has no audio stream.")
    if audio.get("codec_name") == "aac":
        return video_path

    converted_path = video_path.with_name(f"{video_path.stem}_instagram_aac{video_path.suffix}")
    print(
        f"Converting Instagram audio from {audio.get('codec_name')} to AAC "
        "while copying the H.264 video stream."
    )
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(video_path),
                "-map", "0:v:0", "-map", "0:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-ar", "44100", "-ac", "2", "-movflags", "+faststart",
                str(converted_path),
            ],
            check=True, capture_output=True, text=True, timeout=600,
        )
    except FileNotFoundError:
        raise RuntimeError("ffmpeg is missing; install ffmpeg to convert Instagram audio to AAC.") from None
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "unknown ffmpeg error").strip()[-2000:]
        raise RuntimeError(f"Could not convert Instagram audio to AAC: {detail}") from None
    except subprocess.TimeoutExpired:
        raise RuntimeError("Timed out while converting Instagram audio to AAC.") from None

    if not converted_path.is_file() or converted_path.stat().st_size <= 0:
        raise RuntimeError("FFmpeg did not produce a valid AAC-converted Instagram video.")
    return converted_path


def inspect_video(video_path: Path) -> dict:
    """Validate the rendered MP4 before sending it to Meta and log useful diagnostics."""
    file_size = video_path.stat().st_size
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "format=format_name,duration,size:stream=index,codec_type,codec_name,width,height,pix_fmt,r_frame_rate,sample_rate,channels",
                "-of", "json", str(video_path),
            ],
            check=True, capture_output=True, text=True, timeout=30,
        )
        probe = json.loads(result.stdout)
    except FileNotFoundError:
        raise RuntimeError("ffprobe is missing; install ffmpeg before Instagram upload.") from None
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "unknown ffprobe error").strip()[-1500:]
        raise RuntimeError(f"ffprobe could not read the rendered MP4: {detail}") from None
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not inspect rendered MP4 ({type(exc).__name__}).") from None

    streams = probe.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video_stream:
        raise ValueError("Rendered MP4 has no video stream.")
    if video_stream.get("codec_name") != "h264":
        raise ValueError(f"Instagram requires H.264 video; found {video_stream.get('codec_name')}.")
    if not audio_stream:
        raise ValueError("Rendered Reel has no audio stream.")
    if audio_stream.get("codec_name") != "aac":
        raise ValueError(f"Instagram expects AAC audio; found {audio_stream.get('codec_name')}.")
    width, height = video_stream.get("width", 0), video_stream.get("height", 0)
    if not width or not height or height <= width:
        raise ValueError(f"Reel must be portrait; detected dimensions {width}x{height}.")
    duration = float(probe.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise ValueError("Rendered MP4 has an invalid or missing duration.")

    summary = {
        "file": video_path.name,
        "size_mb": round(file_size / 1_000_000, 2),
        "duration_seconds": round(duration, 2),
        "width": width,
        "height": height,
        "video_codec": video_stream.get("codec_name"),
        "pixel_format": video_stream.get("pix_fmt"),
        "frame_rate": video_stream.get("r_frame_rate"),
        "audio_codec": audio_stream.get("codec_name"),
        "sample_rate": audio_stream.get("sample_rate"),
        "channels": audio_stream.get("channels"),
        "container": probe.get("format", {}).get("format_name"),
    }
    print("Instagram video preflight:", json.dumps(summary, ensure_ascii=False))
    return summary


def prepare_container(video_path: Path, caption: str, ig_user_id: str, token: str) -> str:
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    video_path = ensure_aac_audio(video_path)
    video_info = inspect_video(video_path)
    file_size = video_path.stat().st_size
    if file_size <= 0:
        raise ValueError(f"Video file is empty: {video_path}")
    if file_size > 1_000_000_000:
        raise ValueError(f"Instagram Reel exceeds 1 GB: {video_path}")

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
        raise RuntimeError(f"Instagram upload HTTP {exc.code} for container {container_id}; video preflight={json.dumps(video_info, ensure_ascii=False)}; Meta response={detail}") from None
    except URLError as exc:
        raise RuntimeError(f"Network error uploading Reel: {exc.reason}") from None

    if upload_result.get("success") is not True:
        raise RuntimeError(f"Meta did not confirm upload for container {container_id}; video preflight={json.dumps(video_info, ensure_ascii=False)}; response={upload_result}")

    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        status = container_status(str(container_id), token)
        code = status.get("status_code")
        print(f"Container {container_id}: {code} - {status.get('status', '')}")
        if code == "FINISHED":
            return str(container_id)
        if code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram container processing failed: {status}")
        time.sleep(5)
    raise TimeoutError(f"Instagram container {container_id} did not finish within 5 minutes")


def write_queue(queue: list[dict]) -> None:
    temp = QUEUE_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(QUEUE_FILE)


def prepare_six() -> int:
    ig_user_id = os.environ.get("IG_USER_ID", "")
    token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
    if not ig_user_id or not token:
        raise RuntimeError("IG_USER_ID and FB_PAGE_ACCESS_TOKEN are required")

    queue: list[dict] = []
    failures = 0
    for i in range(1, 7):
        video = Path(os.environ.get(f"VIDEO_FILE_{i}", f"Quran_Shorts_{i}.mp4"))
        title_file = Path(os.environ.get(f"TITLE_FILE_{i}", f"title_{i}.txt"))
        publish_at = os.environ.get(f"PUBLISH_AT_{i}", "")
        if not publish_at:
            raise RuntimeError(f"PUBLISH_AT_{i} is missing")
        due = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
        if due.tzinfo is None:
            raise RuntimeError(f"PUBLISH_AT_{i} must include a timezone")
        if not title_file.is_file():
            print(f"ERROR Reel {i}: title file missing: {title_file}", file=sys.stderr)
            failures += 1
            continue
        title = title_file.read_text(encoding="utf-8").strip()
        if not title:
            print(f"ERROR Reel {i}: title file is empty", file=sys.stderr)
            failures += 1
            continue
        caption = build_instagram_caption(title)
        try:
            container_id = prepare_container(video, caption, ig_user_id, token)
            queue.append({
                "slot": i,
                "publish_at": due.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "container_id": container_id,
                "caption": title,
                "status": "pending",
            })
            write_queue(queue)
            print(f"Prepared Instagram Reel {i}; container {container_id}; due {queue[-1]['publish_at']}")
        except Exception as exc:
            failures += 1
            print(f"ERROR preparing Instagram Reel {i}: {exc}", file=sys.stderr)

    write_queue(queue)
    print(f"Prepared {len(queue)} Instagram container(s); {failures} failure(s).")
    return 1 if failures else 0


def publish_due() -> int:
    ig_user_id = os.environ.get("IG_USER_ID", "")
    token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
    if not ig_user_id or not token:
        raise RuntimeError("IG_USER_ID and FB_PAGE_ACCESS_TOKEN are required")
    if not QUEUE_FILE.is_file():
        print("No Instagram queue found; nothing to publish.")
        return 0

    queue = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    changed = False
    failures = 0

    for item in queue:
        if item.get("status") != "pending":
            continue
        due = datetime.fromisoformat(item["publish_at"].replace("Z", "+00:00"))
        if due > now:
            continue

        container_id = str(item["container_id"])
        try:
            status = container_status(container_id, token)
            code = status.get("status_code")
            print(f"Due Reel {item.get('slot')} container {container_id}: {code}")
            if code == "PUBLISHED":
                item["status"] = "published"
                item["published_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                changed = True
                continue
            if code in {"ERROR", "EXPIRED"}:
                item["status"] = "failed"
                item["error"] = f"Container status: {code}"
                changed = True
                failures += 1
                continue
            if code != "FINISHED":
                print(f"Container {container_id} is not ready; will retry on next run.")
                continue

            publish_data = urlencode({
                "creation_id": container_id,
                "access_token": token,
            }).encode("utf-8")
            result = api_request(f"{GRAPH}/{ig_user_id}/media_publish", data=publish_data)
            media_id = result.get("id")
            if not media_id:
                # Reconcile a possibly successful publish before retrying.
                after = container_status(container_id, token)
                if after.get("status_code") == "PUBLISHED":
                    item["status"] = "published"
                    item["published_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                    changed = True
                    continue
                raise RuntimeError(f"Meta did not return a media ID: {result}")
            item["status"] = "published"
            item["media_id"] = str(media_id)
            item["published_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
            changed = True
            print(f"Published Instagram Reel {item.get('slot')}: media {media_id}")
        except Exception as exc:
            failures += 1
            print(f"ERROR publishing container {container_id}: {exc}", file=sys.stderr)

    if changed:
        write_queue(queue)
    print("Instagram queue checked.")
    return 0 if failures == 0 else 1



def publish_one() -> int:
    """Render one Reel in the workflow, upload it, and publish it immediately."""
    ig_user_id = os.environ.get("IG_USER_ID", "")
    token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
    video = Path(os.environ.get("VIDEO_FILE", "Quran_Instagram.mp4"))
    title_file = Path(os.environ.get("TITLE_FILE", "title.txt"))
    if not ig_user_id or not token:
        raise RuntimeError("IG_USER_ID and FB_PAGE_ACCESS_TOKEN are required")
    if not title_file.is_file():
        raise FileNotFoundError(f"Title file not found: {title_file}")
    title = title_file.read_text(encoding="utf-8").strip()
    if not title:
        raise ValueError("Instagram Reel title is empty")
    caption = build_instagram_caption(title)
    container_id = prepare_container(video, caption, ig_user_id, token)
    publish_data = urlencode({
        "creation_id": container_id,
        "access_token": token,
    }).encode("utf-8")
    result = api_request(f"{GRAPH}/{ig_user_id}/media_publish", data=publish_data)
    media_id = result.get("id")
    if not media_id:
        raise RuntimeError(f"Meta did not return a published media ID: {result}")
    print(f"Published one Instagram Reel; container {container_id}; media {media_id}")
    return 0


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if command == "publish-one":
            raise SystemExit(publish_one())
        if command == "prepare":
            raise SystemExit(prepare_six())
        if command == "publish-due":
            raise SystemExit(publish_due())
        raise SystemExit("Usage: python instagram_reels.py {publish-one|prepare|publish-due}")
    except Exception as exc:
        print(f"Instagram automation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
