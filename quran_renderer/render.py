from __future__ import annotations
import glob
import json
import os
import random
import subprocess
import tempfile
import uuid
from pathlib import Path
from mutagen.mp3 import MP3
from .audio import download_audio, build_title
from .config import ROOT_DIR, SELECTED_AYAH_FILE, SELECTED_AUDIO_FILE, LAST_RECITER_FILE, STYLE_PRESETS, MOTIF_KEYS, SHORTS_OUTPUT, RECITERS, get_style, logger
from .audio import RECITER_NAMES
from .data import QURAN_DATA, get_surah_name, mark_ayah_used
from .scene import QuranScene
from .selection import choose_random_ayah

def _render_scene(style_key: str, motif_key: str, reciter: str, progress_callback=None) -> tuple[str, str, int, int]:
    selected = json.loads(SELECTED_AYAH_FILE.read_text(encoding="utf-8"))
    surah, ayah = int(selected["surah"]), int(selected["ayah"])
    token = uuid.uuid4().hex[:10]
    scene_name = f"QuranScene_{style_key}_{motif_key}_{token}"
    env = os.environ.copy(); env["QURAN_STYLE"] = style_key; env["QURAN_MOTIF"] = motif_key; env["QURAN_RECITER"] = reciter
    scene_file = ROOT_DIR / "Quran.py"
    # Render a sharper portrait master before the final 1080x1920 encode.
    # Keep these settings configurable for small Render instances without changing the API.
    render_width = max(540, min(1080, int(os.environ.get("QURAN_RENDER_WIDTH", "720"))))
    render_height = max(960, min(1920, int(os.environ.get("QURAN_RENDER_HEIGHT", str(round(render_width * 16 / 9))))))
    render_fps = max(15, min(30, int(os.environ.get("QURAN_RENDER_FPS", "24"))))
    if progress_callback:
        progress_callback(24, "rendering_scene", "تم تجهيز الصوت؛ يجري الآن بناء المشهد القرآني.")
    subprocess.run(
        ["manim", "-qm", "-r", f"{render_width},{render_height}", "--fps", str(render_fps),
         "--disable_caching", str(scene_file), "QuranScene", "-o", scene_name],
        check=True,
        cwd=ROOT_DIR,
        env=env,
    )
    if progress_callback:
        progress_callback(76, "encoding_video", "اكتمل بناء المشهد؛ يجري تجهيز ملف MP4 النهائي.")
    matches = glob.glob(str(ROOT_DIR / "media" / "videos" / "**" / f"*{scene_name}.mp4"),recursive=True)
    if not matches: raise FileNotFoundError(f"لم يتم العثور على فيديو Manim الناتج: {scene_name}")
    video = max(matches,key=os.path.getmtime)
    audio = SELECTED_AUDIO_FILE.read_text(encoding="utf-8").strip()
    return video,audio,surah,ayah

def _mux(video: str, audio: str, output_path: str) -> None:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Lanczos scaling preserves cleaner Arabic glyph edges; CRF controls quality
    # while AAC audio improves compatibility with Instagram and other platforms.
    source_audio = Path(audio)
    if not source_audio.is_file() or source_audio.stat().st_size < 1024:
        raise RuntimeError("ملف التلاوة غير موجود أو فارغ قبل دمجه مع الفيديو.")

    # Explicit stream mapping is important: always take the picture from
    # Manim and the recitation from the separately prepared audio file.
    subprocess.run(
        [
            "ffmpeg", "-y", "-threads", "1", "-filter_threads", "1",
            "-i", video, "-i", str(source_audio),
            "-map", "0:v:0", "-map", "1:a:0",
            "-vf", "scale=1080:1920:flags=lanczos,fps=30",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-profile:v", "high", "-level", "4.1", "-threads", "1",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-af", "aresample=async=1:first_pts=0",
            "-shortest", str(output),
        ],
        check=True,
        cwd=ROOT_DIR,
    )
    if not output.exists() or output.stat().st_size == 0:
        raise RuntimeError("لم يتم إنشاء ملف الفيديو النهائي")

    # Do not let a silent or audio-less MP4 reach the user's library.
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
         "-of", "json", str(output)],
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(probe.stdout).get("streams", [])
    audio_stream = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if not audio_stream or float(audio_stream.get("duration") or 0) <= 0:
        raise RuntimeError("فشل التحقق من دمج التلاوة الصوتية في الفيديو النهائي.")

def _last_reciter() -> str | None:
    try:
        value = LAST_RECITER_FILE.read_text(encoding="utf-8").strip()
        return value if value in RECITERS else None
    except FileNotFoundError:
        return None


def _choose_reciters(count: int) -> list[str]:
    """Pick distinct reciters and avoid repeating the previous video's reciter first."""
    if count < 1 or count > len(RECITERS):
        raise ValueError(f"count must be between 1 and {len(RECITERS)}")
    selected = random.sample(RECITERS, count)
    previous = _last_reciter()
    if count == 1 and selected[0] == previous:
        selected[0] = random.choice([item for item in RECITERS if item != previous])
    elif count > 1 and selected[0] == previous:
        selected = selected[1:] + selected[:1]
    return selected


def render_one(output_path: str = SHORTS_OUTPUT) -> str:
    """Render one fresh ayah with a random reciter, avoiding consecutive repeats."""
    reciter = _choose_reciters(1)[0]
    surah,ayah,text,duration = choose_random_ayah(reciter=reciter)
    SELECTED_AYAH_FILE.write_text(json.dumps({"surah":surah,"ayah":ayah,"text":text},ensure_ascii=False,indent=2),encoding="utf-8")
    style_key = os.environ.get("QURAN_STYLE","green")
    if style_key not in STYLE_PRESETS: style_key = "green"
    motif_key = os.environ.get("QURAN_MOTIF") or get_style(style_key)["motif"]
    video,audio,surah,ayah = _render_scene(style_key,motif_key,reciter)
    _mux(video,audio,output_path)
    (ROOT_DIR / "title.txt").write_text(
        build_title(get_surah_name(surah), ayah, reciter),
        encoding="utf-8",
    )
    mark_ayah_used(surah,ayah)
    LAST_RECITER_FILE.write_text(reciter, encoding="utf-8")
    logger.info("القارئ المختار: %s (%s)", RECITER_NAMES.get(reciter, reciter), reciter)
    logger.info("تم إنتاج الفيديو: %s",output_path)
    return output_path

def render_two_variants() -> list[str]:
    """Create two videos using different non-green palettes and different ornaments."""
    styles = random.sample([key for key in STYLE_PRESETS if key != "green"],2)
    motifs = random.sample(MOTIF_KEYS,2)
    reciters = _choose_reciters(2)
    outputs = []
    for index,(style_key,motif_key,reciter) in enumerate(zip(styles,motifs,reciters),start=1):
        surah,ayah,text,_ = choose_random_ayah(reciter=reciter)
        SELECTED_AYAH_FILE.write_text(json.dumps({"surah":surah,"ayah":ayah,"text":text},ensure_ascii=False,indent=2),encoding="utf-8")
        logger.info("الفيديو %d: الآية %s:%s، القارئ %s، النمط %s، الزخرفة %s",index,surah,ayah,RECITER_NAMES.get(reciter,reciter),STYLE_PRESETS[style_key]["name"],motif_key)
        video,audio,surah,ayah = _render_scene(style_key,motif_key,reciter)
        output = str(ROOT_DIR / f"Quran_Shorts_{index}.mp4")
        _mux(video,audio,output)
        title = build_title(get_surah_name(surah), ayah, reciter)
        (ROOT_DIR / f"title_{index}.txt").write_text(title, encoding="utf-8")
        if index == 1:
            (ROOT_DIR / "title.txt").write_text(title, encoding="utf-8")
        mark_ayah_used(surah,ayah)
        LAST_RECITER_FILE.write_text(reciter, encoding="utf-8")
        outputs.append(output)
        try:
            from bot import notify_exported
            notify_exported(get_surah_name(surah),surah,ayah,text,float(MP3(audio).info.length),output,title)
        except Exception as exc:
            logger.warning("تعذر إرسال إشعار Telegram، لكن الفيديو تم تصديره بنجاح: %s",exc)
    logger.info("اكتمل إنتاج نسختين مختلفتين بآيتين وتصميمين وزخرفتين.")
    return outputs


def render_variants(count: int = 4) -> list[str]:
    """Create multiple videos with distinct palettes and ornaments."""
    if count < 1:
        raise ValueError("count must be at least 1")
    if count > len(STYLE_PRESETS) or count > len(MOTIF_KEYS):
        raise ValueError("Not enough distinct styles or ornaments for requested video count")
    styles = random.sample(list(STYLE_PRESETS), count)
    motifs = random.sample(MOTIF_KEYS, count)
    # Each video in a batch receives a different reciter.
    reciters = _choose_reciters(count)
    outputs = []
    for index, (style_key, motif_key, reciter) in enumerate(zip(styles, motifs, reciters), start=1):
        surah, ayah, text, _ = choose_random_ayah(reciter=reciter)
        SELECTED_AYAH_FILE.write_text(json.dumps({"surah": surah, "ayah": ayah, "text": text}, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("الفيديو %d: الآية %s:%s، القارئ %s، النمط %s، الزخرفة %s", index, surah, ayah, RECITER_NAMES.get(reciter, reciter), STYLE_PRESETS[style_key]["name"], motif_key)
        video, audio, surah, ayah = _render_scene(style_key, motif_key, reciter)
        output = str(ROOT_DIR / f"Quran_Shorts_{index}.mp4")
        _mux(video, audio, output)
        title = build_title(get_surah_name(surah), ayah, reciter)
        (ROOT_DIR / f"title_{index}.txt").write_text(title, encoding="utf-8")
        if index == 1:
            (ROOT_DIR / "title.txt").write_text(title, encoding="utf-8")
        mark_ayah_used(surah, ayah)
        LAST_RECITER_FILE.write_text(reciter, encoding="utf-8")
        outputs.append(output)
        try:
            from bot import notify_exported
            notify_exported(get_surah_name(surah), surah, ayah, text, float(MP3(audio).info.length), output, title)
        except Exception as exc:
            logger.warning("تعذر إرسال إشعار Telegram، لكن الفيديو تم تصديره بنجاح: %s", exc)
    logger.info("اكتمل إنتاج %d فيديوهات بآيات وتصاميم وزخارف مختلفة.", count)
    return outputs


def render_four_variants() -> list[str]:
    """Backward-compatible four-video renderer."""
    return render_variants(4)


def render_six_variants() -> list[str]:
    """Create six videos for the expanded daily publishing schedule."""
    return render_variants(6)


def render_custom(payload: dict, output_path: str, progress_callback=None) -> dict:
    """Render a user-selected contiguous ayah range without changing global random-ayah history."""
    surah = int(payload["surah"])
    ayah_start = int(payload["ayah_start"])
    ayah_end = int(payload["ayah_end"])
    reciter = str(payload.get("reciter") or RECITERS[0])
    style_key = str(payload.get("style") or "midnight")
    motif_key = str(payload.get("motif") or get_style(style_key)["motif"])

    if not 1 <= surah <= len(QURAN_DATA["data"]["surahs"]):
        raise ValueError("رقم السورة غير صالح.")
    surah_data = QURAN_DATA["data"]["surahs"][surah - 1]
    ayah_count = len(surah_data["ayahs"])
    if not 1 <= ayah_start <= ayah_end <= ayah_count:
        raise ValueError("نطاق الآيات غير صالح لهذه السورة.")
    if ayah_end - ayah_start > 4:
        raise ValueError("يمكن إنشاء فيديو من آية واحدة إلى خمس آيات في الطلب الواحد.")
    if reciter not in RECITERS:
        raise ValueError("القارئ المحدد غير مدعوم.")
    if style_key not in STYLE_PRESETS:
        raise ValueError("النمط البصري غير مدعوم.")
    if motif_key not in MOTIF_KEYS:
        raise ValueError("الزخرفة المحددة غير مدعومة.")

    ayahs = []
    for number in range(ayah_start, ayah_end + 1):
        text = str(surah_data["ayahs"][number - 1]["text"]).strip()
        if not text:
            raise ValueError("تعذر تحميل نص إحدى الآيات من مصدر القرآن المحلي.")
        ayahs.append({"ayah": number, "text": text})
    combined_text = " ".join(item["text"] for item in ayahs)
    if len(combined_text) > 1400:
        raise ValueError("نطاق الآيات طويل جداً لفيديو واحد؛ قلّل عدد الآيات.")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if progress_callback:
        progress_callback(7, "preparing_audio", "تم التحقق من الآيات والإعدادات؛ يجري الآن تحميل التلاوة.")
    with tempfile.TemporaryDirectory(prefix="nasamat-render-") as temp_dir:
        temp = Path(temp_dir)
        audio_files = []
        for index, item in enumerate(ayahs, start=1):
            audio_path = temp / f"ayah-{item['ayah']}.mp3"
            download_audio(surah, item["ayah"], str(audio_path), reciter=reciter)
            audio_files.append(audio_path)
            if progress_callback:
                progress = 7 + round(index / len(ayahs) * 11)
                progress_callback(progress, "preparing_audio", f"تم تجهيز التلاوة للآية {item['ayah']} ({index}/{len(ayahs)}).")

        concat_list = temp / "audio-list.txt"
        concat_list.write_text(
            "".join(f"file '{path.as_posix()}'\n" for path in audio_files),
            encoding="utf-8",
        )
        combined_audio = temp / "combined.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
             "-vn", "-c:a", "libmp3lame", "-q:a", "3", str(combined_audio)],
            check=True, cwd=ROOT_DIR, capture_output=True, text=True,
        )

        SELECTED_AYAH_FILE.write_text(
            json.dumps({
                "surah": surah,
                "ayah": ayah_start,
                "ayahs": ayahs,
                "audio_file": str(combined_audio),
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        SELECTED_AUDIO_FILE.write_text(str(combined_audio), encoding="utf-8")
        env_style = os.environ.get("QURAN_STYLE")
        os.environ["QURAN_STYLE"] = style_key
        os.environ["QURAN_MOTIF"] = motif_key
        os.environ["QURAN_RECITER"] = reciter
        try:
            if progress_callback:
                progress_callback(21, "rendering_scene", "اكتمل تجهيز التلاوة؛ يجري تصميم المشهد والخلفية والزخارف.")
            video, audio, _, _ = _render_scene(style_key, motif_key, reciter, progress_callback)
            if progress_callback:
                progress_callback(82, "encoding_video", "اكتمل بناء المشهد؛ يجري دمج الصوت وترميز الفيديو بصيغة MP4.")
            _mux(video, audio, str(output))
            if progress_callback:
                progress_callback(95, "validating_video", "اكتمل الترميز؛ يجري فحص جودة الملف والصوت والأبعاد.")
        finally:
            if env_style is None:
                os.environ.pop("QURAN_STYLE", None)
            else:
                os.environ["QURAN_STYLE"] = env_style
            os.environ.pop("QURAN_MOTIF", None)
            os.environ.pop("QURAN_RECITER", None)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
         "-show_entries", "format=duration", "-of", "json", str(output)],
        check=True, capture_output=True, text=True,
    )
    metadata = json.loads(probe.stdout)
    streams = metadata.get("streams", [])
    video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio_stream = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    if not video_stream or not audio_stream:
        raise RuntimeError("فشل فحص الفيديو: يجب أن يحتوي الملف على صورة وصوت.")
    if int(video_stream.get("width", 0)) != 1080 or int(video_stream.get("height", 0)) != 1920:
        raise RuntimeError("أبعاد الفيديو الناتج غير مطابقة للمقاس العمودي 1080×1920.")
    duration = float(metadata.get("format", {}).get("duration") or 0)
    if duration <= 0 or duration > 180:
        raise RuntimeError("مدة الفيديو الناتج خارج النطاق المسموح.")

    surah_title = get_surah_name(surah).strip()
    for prefix in ("سُورَةُ ", "سورة "):
        if surah_title.startswith(prefix):
            surah_title = surah_title[len(prefix):].strip()
            break
    title = f"🌿 سورة {surah_title} | الآيات {ayah_start}-{ayah_end} — تلاوة قرآنية #قرآن #Shorts"
    title = title[:100]
    (ROOT_DIR / f"{output.stem}.title.txt").write_text(title, encoding="utf-8")
    return {
        "file": str(output),
        "title": title,
        "surah": surah,
        "ayah_start": ayah_start,
        "ayah_end": ayah_end,
        "reciter": reciter,
        "style": style_key,
        "motif": motif_key,
        "duration": duration,
        "width": 1080,
        "height": 1920,
    }
