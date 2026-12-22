"""MP3Quran v4 integration for isolated, word-synchronized previews."""
from __future__ import annotations

import random
from pathlib import Path
from urllib.parse import quote

import requests

API = "https://api.mp3quran.net/v4"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Nasamat-Quran-Preview/1.0"})


def _get(path: str, params: dict | None = None) -> dict:
    response = SESSION.get(f"{API}{path}", params=params, timeout=(15, 45))
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        error = payload["error"]
        raise RuntimeError(
            f"MP3Quran API: {error.get('code', 'error')} — "
            f"{error.get('message', 'Unknown API error')}"
        )
    return payload.get("data", {})


def _ayah_rows(data: dict) -> list:
    rows = data.get("ayahs", [])
    return rows if isinstance(rows, list) else []


def _word_text_map(data: dict, ayah: int) -> dict[int, str]:
    """Read word-position text returned by word-timings?include=text."""
    text_block = data.get("text") or {}
    rows = text_block.get("ayahs", []) if isinstance(text_block, dict) else []
    for row in rows:
        if isinstance(row, dict):
            row_ayah = row.get("ayah", row.get("number"))
            entries = row.get("words", [])
        elif isinstance(row, (list, tuple)) and len(row) >= 2:
            row_ayah, entries = row[0], row[1]
        else:
            continue
        if int(row_ayah) != ayah:
            continue
        result = {}
        for item in entries:
            if isinstance(item, dict):
                position = item.get("position", item.get("word_position"))
                value = item.get("text", item.get("rasm", item.get("uthmani")))
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                position, value = item[0], item[1]
            else:
                continue
            if position is not None and value:
                result[int(position)] = str(value)
        if result:
            return result
    return {}


def _select_recitations(surah: int) -> list[dict]:
    # Prefer Hafs recitations with ayah timing, then allow other riwayat as fallback.
    try:
        data = _get("/recitations", {
            "surah": surah, "has": "ayah_timings",
            "riwayah": "hafs_an_asim", "all": "true",
        })
        items = data.get("data", []) if isinstance(data, dict) else data
    except requests.HTTPError:
        items = []
    if not items:
        data = _get("/recitations", {
            "surah": surah, "has": "ayah_timings", "all": "true",
        })
        items = data.get("data", []) if isinstance(data, dict) else data
    if not items:
        raise RuntimeError(f"لا توجد تلاوات بتوقيت الآيات للسورة {surah} في MP3Quran.")
    random.shuffle(items)
    return items


def prepare_ayah_preview(
    surah: int,
    ayah: int,
    fallback_text: str,
    cache_dir: Path,
    output_audio: Path,
) -> dict:
    """Download a surah recording, clip one ayah, and return word timings."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    failures = []

    for recitation in _select_recitations(surah):
        code = recitation.get("code")
        if not code:
            continue
        encoded_code = quote(code, safe="/")
        try:
            surah_data = _get(f"/recitations/{encoded_code}/surahs/{surah}")
            files = surah_data.get("files", {})
            audio_url = (files.get("original") or files.get("mp3_128") or {}).get("url")
            if not audio_url:
                raise RuntimeError("لم يُرجع المصدر رابط الملف الصوتي.")

            ayah_data = _get(
                f"/recitations/{encoded_code}/surahs/{surah}/ayah-timings",
                {"ayah": ayah},
            )
            ayah_rows = _ayah_rows(ayah_data)
            ayah_row = next((row for row in ayah_rows
                             if isinstance(row, (list, tuple)) and len(row) >= 3
                             and int(row[0]) == ayah), None)
            if not ayah_row:
                raise RuntimeError("توقيت الآية غير متوفر لهذه التلاوة.")
            ayah_start, ayah_end = int(ayah_row[1]), int(ayah_row[2])
            if ayah_end <= ayah_start:
                raise RuntimeError("توقيت الآية غير صالح.")

            words_data = _get(
                f"/recitations/{encoded_code}/surahs/{surah}/word-timings",
                {"ayah": ayah, "include": "text"},
            )
            timing_rows = words_data.get("words", [])
            timings = [
                {
                    "position": int(row[1]),
                    "start_ms": int(row[2]),
                    "end_ms": int(row[3]),
                    "occurrence": int(row[4]) if len(row) > 4 else 1,
                }
                for row in timing_rows
                if isinstance(row, (list, tuple)) and len(row) >= 4
                and int(row[0]) == ayah
            ]
            if not timings:
                raise RuntimeError("توقيت الكلمات غير متوفر لهذه التلاوة.")

            # The API may return only a partial word-text map. Always build a
            # complete 1-based map from the local Quran text, then prefer API
            # spellings only for positions it actually supplied.
            fallback_words = " ".join(fallback_text.split()).split()
            word_map = {i + 1: value for i, value in enumerate(fallback_words)}
            word_map.update(_word_text_map(words_data, ayah))
            if not word_map:
                raise RuntimeError("تعذر استخراج كلمات الآية.")

            # Some recitations expose timings for only a subset of positions.
            # Keep every real timestamp unchanged and estimate only missing
            # positions across the known ayah interval, so no word disappears.
            timed_positions = {entry["position"] for entry in timings}
            total_words = len(fallback_words)
            if total_words:
                ayah_duration = ayah_end - ayah_start
                for position in range(1, total_words + 1):
                    if position in timed_positions:
                        continue
                    estimated_start = ayah_start + round(
                        (position - 1) / total_words * ayah_duration
                    )
                    estimated_end = min(
                        ayah_end,
                        estimated_start + max(80, round(ayah_duration / total_words * 0.72)),
                    )
                    timings.append({
                        "position": position,
                        "start_ms": estimated_start,
                        "end_ms": max(estimated_start + 40, estimated_end),
                        "occurrence": 1,
                        "estimated": True,
                    })

            positions = sorted({entry["position"] for entry in timings})
            words = [{"position": pos, "text": word_map[pos]}
                     for pos in range(1, total_words + 1) if pos in word_map]
            if not words:
                raise RuntimeError("تعذر مطابقة نص الآية مع الكلمات.")

            source_audio = cache_dir / f"{code.replace('/', '_')}_{surah:03d}.mp3"
            if not source_audio.exists() or source_audio.stat().st_size < 1024:
                response = SESSION.get(audio_url, timeout=(20, 180), stream=True)
                response.raise_for_status()
                temporary = source_audio.with_suffix(".mp3.part")
                with temporary.open("wb") as stream:
                    for chunk in response.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            stream.write(chunk)
                temporary.replace(source_audio)

            # A small lead-in and tail keep the first/last sounds natural.
            clip_start = max(0, ayah_start - 250)
            clip_end = ayah_end + 450
            output_audio.parent.mkdir(parents=True, exist_ok=True)
            import subprocess
            subprocess.run(
                [
                    "ffmpeg", "-y", "-ss", f"{clip_start / 1000:.3f}",
                    "-i", str(source_audio), "-t", f"{(clip_end - clip_start) / 1000:.3f}",
                    "-vn", "-c:a", "libmp3lame", "-q:a", "2", str(output_audio),
                ],
                check=True, capture_output=True, text=True,
            )

            # Keep repeated occurrences: they are meaningful timing events.
            adjusted_timings = [
                {
                    **entry,
                    "start_ms": max(0, entry["start_ms"] - clip_start),
                    "end_ms": max(0, entry["end_ms"] - clip_start),
                }
                for entry in timings
            ]
            reciter = recitation.get("reciter") or {}
            reciter_name = (
                reciter.get("name") if isinstance(reciter, dict)
                else str(reciter) if reciter else None
            ) or recitation.get("reciter_name") or code
            return {
                "recitation_code": code,
                "reciter": reciter_name,
                "audio_path": str(output_audio),
                "audio_duration_ms": clip_end - clip_start,
                "words": words,
                "timings": adjusted_timings,
                "timing_notice": "توقيت الكلمات آلي وقد يحتمل هامش خطأ بسيط.",
            }
        except Exception as exc:
            failures.append(f"{code}: {exc}")

    raise RuntimeError(
        "تعذر تجهيز آية بتوقيت الكلمات من MP3Quran.\n" + "\n".join(failures[:5])
    )
