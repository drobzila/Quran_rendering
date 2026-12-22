from __future__ import annotations
import glob
import json
import os
import random
import subprocess
import uuid
from pathlib import Path
from mutagen.mp3 import MP3
from .audio import download_audio, build_title
from .config import ROOT_DIR, SELECTED_AYAH_FILE, SELECTED_AUDIO_FILE, LAST_RECITER_FILE, STYLE_PRESETS, MOTIF_KEYS, SHORTS_OUTPUT, RECITERS, get_style, logger
from .audio import RECITER_NAMES
from .data import get_surah_name, mark_ayah_used
from .scene import QuranScene
from .selection import choose_random_ayah

def _render_scene(style_key: str, motif_key: str, reciter: str) -> tuple[str, str, int, int]:
    selected = json.loads(SELECTED_AYAH_FILE.read_text(encoding="utf-8"))
    surah, ayah = int(selected["surah"]), int(selected["ayah"])
    token = uuid.uuid4().hex[:10]
    scene_name = f"QuranScene_{style_key}_{motif_key}_{token}"
    env = os.environ.copy(); env["QURAN_STYLE"] = style_key; env["QURAN_MOTIF"] = motif_key; env["QURAN_RECITER"] = reciter
    scene_file = ROOT_DIR / "Quran.py"
    subprocess.run(["manim","-qh",str(scene_file),"QuranScene","-o",scene_name],check=True,cwd=ROOT_DIR,env=env)
    matches = glob.glob(str(ROOT_DIR / "media" / "videos" / "**" / f"*{scene_name}.mp4"),recursive=True)
    if not matches: raise FileNotFoundError(f"لم يتم العثور على فيديو Manim الناتج: {scene_name}")
    video = max(matches,key=os.path.getmtime)
    audio = SELECTED_AUDIO_FILE.read_text(encoding="utf-8").strip()
    return video,audio,surah,ayah

def _mux(video: str, audio: str, output_path: str) -> None:
    output = Path(output_path); output.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(["ffmpeg","-y","-i",video,"-i",audio,"-vf","scale=1080:1920","-c:v","libx264","-c:a","copy","-shortest",str(output)],check=True,cwd=ROOT_DIR)
    if not output.exists() or output.stat().st_size == 0: raise RuntimeError("لم يتم إنشاء ملف الفيديو النهائي")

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
    # The project currently has four configured reciters; allow safe repeats for six daily videos.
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
