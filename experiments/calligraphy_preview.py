"""Experimental calligraphy-first ayah scene. Isolated from the production QuranScene."""
from __future__ import annotations

import json
import os
from pathlib import Path

from manim import *
from mutagen.mp3 import MP3

from quran_renderer.config import (
    FONT_NAME, ROOT_DIR, SELECTED_AYAH_FILE, SELECTED_AUDIO_FILE,
    STYLE_PRESETS, MOTIF_KEYS, get_style,
)
from quran_renderer.data import get_surah_name, to_arabic_indic_digits
from quran_renderer.visuals import build_background, decorative_frame, decorative_motif


class CalligraphyPreview(Scene):
    """Reveal Arabic words with a gentle calligraphic stroke and light underline."""

    def construct(self):
        ayah_file = Path(os.environ.get("QURAN_PREVIEW_AYAH_FILE", str(SELECTED_AYAH_FILE)))
        audio_file = Path(os.environ.get("QURAN_PREVIEW_AUDIO_FILE", str(SELECTED_AUDIO_FILE)))
        selected = json.loads(ayah_file.read_text(encoding="utf-8"))
        surah, ayah, ayah_text = selected["surah"], selected["ayah"], selected["text"]
        audio_path = audio_file.read_text(encoding="utf-8").strip()
        audio_length = float(MP3(audio_path).info.length)

        style_key = os.environ.get("QURAN_STYLE", "ivory")
        if style_key not in STYLE_PRESETS:
            style_key = "ivory"
        style = get_style(style_key)
        self.camera.background_color = style["top"]
        self.add(build_background(style))
        self.add(decorative_frame(style))
        motif_key = os.environ.get("QURAN_MOTIF") or style.get("motif") or "rosette"
        self.add(decorative_motif(style, motif_key))

        heading = Text(
            f"{get_surah_name(surah)}  •  آية {to_arabic_indic_digits(ayah)}",
            font=FONT_NAME, font_size=35, color=style["accent"],
        ).move_to(UP * 5.25)
        self.play(FadeIn(heading, shift=DOWN * 0.12), run_time=0.7)

        # Keep the original word order. The first Arabic word is placed at the
        # right edge; subsequent words flow left, then continue on the next line.
        max_width = 7.35
        font_size = 67
        gap = 0.20
        words = [Text(w, font=FONT_NAME, font_size=font_size, color=style["text"])
                 for w in " ".join(ayah_text.split()).split()]
        lines: list[list[Text]] = []
        current: list[Text] = []
        used_width = 0.0
        for word in words:
            needed = word.width + (gap if current else 0.0)
            if current and used_width + needed > max_width:
                lines.append(current)
                current, used_width = [], 0.0
                needed = word.width
            current.append(word)
            used_width += needed
        if current:
            lines.append(current)

        line_gap = 1.12
        total_height = max(0, len(lines) - 1) * line_gap
        start_y = total_height / 2 - 0.15
        for line_index, line in enumerate(lines):
            x = max_width / 2
            y = start_y - line_index * line_gap
            for word in line:
                word.move_to([x - word.width / 2, y, 0])
                x -= word.width + gap

        all_words = [word for line in lines for word in line]
        available = max(2.0, min(8.0, audio_length * 0.58))
        per_word = max(0.12, min(0.42, available / max(1, len(all_words))))
        for word in all_words:
            # Write gives the impression of ink being laid down without
            # changing, reshaping, or replacing the Quranic glyphs.
            self.play(Write(word), run_time=per_word, rate_func=smooth)
            underline = Line(
                word.get_corner(DOWN + LEFT) + DOWN * 0.08,
                word.get_corner(DOWN + RIGHT) + DOWN * 0.08,
                color=style["gold"], stroke_width=2.2,
            ).set_opacity(0.78)
            self.play(Create(underline), run_time=0.16)
            self.play(FadeOut(underline), run_time=0.12)

        # Let the complete ayah remain readable for the rest of the recitation.
        elapsed = 0.7 + len(all_words) * (per_word + 0.28)
        self.wait(max(0.5, audio_length - elapsed))
