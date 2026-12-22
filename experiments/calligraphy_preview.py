"""Experimental calligraphy scene driven by MP3Quran word-level timestamps."""
from __future__ import annotations

import json
import os
from pathlib import Path

from manim import *

from quran_renderer.config import FONT_NAME, STYLE_PRESETS, get_style
from quran_renderer.data import get_surah_name, to_arabic_indic_digits
from quran_renderer.visuals import build_background, decorative_frame, decorative_motif


class CalligraphyPreview(Scene):
    """Reveal each word at its measured recitation time, preserving repeats."""

    def construct(self):
        selected_path = Path(os.environ["QURAN_PREVIEW_AYAH_FILE"])
        selected = json.loads(selected_path.read_text(encoding="utf-8"))
        surah, ayah = int(selected["surah"]), int(selected["ayah"])
        audio_path = selected["audio_path"]
        audio_length = int(selected["audio_duration_ms"]) / 1000
        word_data = selected["words"]
        timing_data = sorted(selected["timings"], key=lambda item: item["start_ms"])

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
        self.play(FadeIn(heading, shift=DOWN * 0.10), run_time=0.55)

        # Arrange Arabic words from right to left, wrapping only between words.
        max_width, font_size, gap = 7.35, 66, 0.18
        word_objects = {}
        lines, current, used_width = [], [], 0.0
        for item in word_data:
            position = int(item["position"])
            word = Text(item["text"], font=FONT_NAME, font_size=font_size, color=style["text"])
            word_objects[position] = word
            needed = word.width + (gap if current else 0.0)
            if current and used_width + needed > max_width:
                lines.append(current)
                current, used_width, needed = [], 0.0, word.width
            current.append((position, word))
            used_width += needed
        if current:
            lines.append(current)

        line_gap = 1.16
        total_height = max(0, len(lines) - 1) * line_gap
        start_y = total_height / 2 - 0.12
        for line_index, line in enumerate(lines):
            x = max_width / 2
            y = start_y - line_index * line_gap
            for _, word in line:
                word.move_to([x - word.width / 2, y, 0])
                x -= word.width + gap

        # Audio and visual events share the same zero point after the title.
        self.add_sound(audio_path, time_offset=self.time)
        elapsed = 0.0
        visible_positions = set()
        for event in timing_data:
            position = int(event["position"])
            word = word_objects.get(position)
            if word is None:
                continue
            start = max(0.0, int(event["start_ms"]) / 1000)
            duration = max(0.06, (int(event["end_ms"]) - int(event["start_ms"])) / 1000)
            if start > elapsed:
                self.wait(start - elapsed)
                elapsed = start

            # Keep each animation shorter than the time until the next event.
            # This prevents Manim animation time from accumulating and pushing
            # later words noticeably away from their measured audio timestamps.
            next_start = next(
                (int(item["start_ms"]) / 1000 for item in timing_data
                 if int(item["start_ms"]) / 1000 > start + 0.001),
                audio_length,
            )
            available = max(0.035, next_start - max(start, elapsed))
            if position not in visible_positions:
                run_time = min(0.12, max(0.035, duration * 0.35), available)
                self.play(Write(word), run_time=run_time, rate_func=smooth)
                elapsed += run_time
                visible_positions.add(position)
            else:
                run_time = min(0.09, max(0.035, duration * 0.20), available)
                self.play(
                    Indicate(word, color=style["gold"], scale_factor=1.035),
                    run_time=run_time,
                )
                elapsed += run_time

        if elapsed < audio_length:
            self.wait(audio_length - elapsed)

        # Leave the complete verse visible for a short, calm reading beat.
        self.wait(0.8)
