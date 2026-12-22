"""Render a local calligraphy preview without reserving an ayah or touching publishing."""
from __future__ import annotations

import json
import os
import random
import subprocess
from pathlib import Path

from quran_renderer.audio import download_audio
from quran_renderer.config import (
    ROOT_DIR, RECITERS, SELECTED_AYAH_FILE, SELECTED_AUDIO_FILE,
    STYLE_PRESETS, MOTIF_KEYS,
)
from quran_renderer.selection import choose_random_ayah


def main() -> Path:
    # Random palette and ornament are local-preview-only.
    style_key = random.choice(list(STYLE_PRESETS))
    motif_key = random.choice(MOTIF_KEYS)
    reciter = random.choice(RECITERS)

    surah, ayah, text, _ = choose_random_ayah(reciter=reciter)
    (ROOT_DIR / "previews").mkdir(parents=True, exist_ok=True)
    preview_ayah_file = ROOT_DIR / "previews" / "selected_ayah.json"
    preview_audio_file = ROOT_DIR / "previews" / "selected_audio.txt"
    preview_ayah_file.write_text(
        json.dumps({"surah": surah, "ayah": ayah, "text": text},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    audio_path = ROOT_DIR / "previews" / f"calligraphy_{surah}_{ayah}.mp3"
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    downloaded = download_audio(surah, ayah, str(audio_path), reciter=reciter)
    preview_audio_file.write_text(downloaded, encoding="utf-8")

    env = os.environ.copy()
    env["QURAN_STYLE"] = style_key
    env["QURAN_MOTIF"] = motif_key
    env["QURAN_RECITER"] = reciter
    env["QURAN_PREVIEW_AYAH_FILE"] = str(preview_ayah_file)
    env["QURAN_PREVIEW_AUDIO_FILE"] = str(preview_audio_file)
    scene_file = ROOT_DIR / "experiments" / "calligraphy_preview.py"
    scene_name = f"CalligraphyPreview_{surah}_{ayah}"
    subprocess.run(
        ["manim", "-qh", str(scene_file), "CalligraphyPreview", "-o", scene_name],
        cwd=ROOT_DIR, env=env, check=True,
    )

    candidates = list((ROOT_DIR / "media" / "videos").rglob(f"*{scene_name}.mp4"))
    if not candidates:
        raise FileNotFoundError("Manim did not produce the calligraphy preview video.")
    silent_video = max(candidates, key=lambda p: p.stat().st_mtime)
    output = ROOT_DIR / "previews" / "calligraphy_preview.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(silent_video), "-i", downloaded,
         "-vf", "scale=1080:1920", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", str(output)],
        cwd=ROOT_DIR, check=True,
    )
    print(f"Preview: {output}")
    print(f"Ayah: {surah}:{ayah} | Reciter: {reciter} | Style: {style_key} | Motif: {motif_key}")
    print("No publishing, used_ayahs update, or production renderer changes were performed.")
    return output


if __name__ == "__main__":
    main()
