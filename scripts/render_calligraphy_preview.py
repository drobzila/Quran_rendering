"""Render a local word-synchronized calligraphy preview; never touches production state."""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from quran_renderer.config import ROOT_DIR, STYLE_PRESETS, MOTIF_KEYS
from quran_renderer.data import QURAN_DATA, load_used
from quran_renderer.mp3quran import prepare_ayah_preview


def choose_preview_ayah() -> tuple[int, int, str]:
    used = load_used()
    candidates = []
    # Start with short surahs from Ad-Duha (93) through An-Nas (114).
    # This keeps the first timing/render tests compact and easy to inspect.
    for surah_no in range(93, 115):
        surah = QURAN_DATA["data"]["surahs"][surah_no - 1]
        for ayah_no, item in enumerate(surah["ayahs"], start=1):
            text = " ".join(item["text"].split())
            if f"{surah_no}:{ayah_no}" not in used and text:
                candidates.append((surah_no, ayah_no, item["text"]))
    if not candidates:
        raise RuntimeError("لا توجد آيات مناسبة للمعاينة في قائمة الآيات الحالية.")
    random.shuffle(candidates)
    return candidates[0]


def main() -> Path:
    style_key = random.choice(list(STYLE_PRESETS))
    motif_key = random.choice(MOTIF_KEYS)
    surah, ayah, text = choose_preview_ayah()

    preview_dir = ROOT_DIR / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    audio_path = preview_dir / f"mp3quran_{surah}_{ayah}.mp3"
    selection = prepare_ayah_preview(
        surah, ayah, text, preview_dir / "audio_cache", audio_path
    )
    selection.update({"surah": surah, "ayah": ayah, "text": text})
    preview_ayah_file = preview_dir / "selected_ayah.json"
    preview_ayah_file.write_text(
        json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["QURAN_STYLE"] = style_key
    env["QURAN_MOTIF"] = motif_key
    env["QURAN_PREVIEW_AYAH_FILE"] = str(preview_ayah_file)
    scene_file = ROOT_DIR / "experiments" / "calligraphy_preview.py"
    scene_name = f"CalligraphyPreview_{surah}_{ayah}"
    subprocess.run(
        ["manim", "-qh", str(scene_file), "CalligraphyPreview", "-o", scene_name],
        cwd=ROOT_DIR, env=env, check=True,
    )

    candidates = list((ROOT_DIR / "media" / "videos").rglob(f"*{scene_name}.mp4"))
    if not candidates:
        raise FileNotFoundError("Manim لم ينتج فيديو المعاينة.")
    rendered = max(candidates, key=lambda p: p.stat().st_mtime)
    output = preview_dir / "calligraphy_preview.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(rendered), "-vf", "scale=1080:1920",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", str(output),
        ],
        cwd=ROOT_DIR, check=True,
    )
    print(f"\nتم إنشاء المعاينة: {output}")
    print(
        f"الآية: {surah}:{ayah} | القارئ: {selection['reciter']} "
        f"| التلاوة: {selection['recitation_code']}"
    )
    print(f"النمط: {style_key} | الزخرفة: {motif_key}")
    print("المصدر: MP3Quran v4 — توقيت الكلمات.")
    print("لم يتم النشر أو تعديل used_ayahs أو ملفات الإنتاج.")
    return output


if __name__ == "__main__":
    main()
