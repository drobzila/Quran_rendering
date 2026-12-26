from __future__ import annotations
import json
import os
from pathlib import Path
from manim import *
from manim import config as manim_config
from mutagen.mp3 import MP3
from .audio import download_audio
from .config import BRAND_NAME, FONT_NAME, SELECTED_AYAH_FILE, SELECTED_AUDIO_FILE, STYLE_PRESETS, MAX_LINES_PER_PAGE, get_style
from .data import get_surah_name, to_arabic_indic_digits
from .selection import choose_random_ayah
from .visuals import build_background, decorative_motif, decorative_frame

def wrap_text(text: str) -> list[str]:
    """Wrap the complete ayah without splitting, reordering, or dropping words."""
    normalized = " ".join(text.split())
    if not normalized: return []
    max_width = manim_config.frame_width - 1.0
    lines, current = [], ""
    for word in normalized.split(" "):
        candidate = f"{current} {word}".strip()
        measured = Text(candidate, font=FONT_NAME, font_size=66)
        if current and measured.width > max_width:
            lines.append(current); current = word
        else: current = candidate
    if current: lines.append(current)
    if " ".join(lines).split() != normalized.split():
        raise ValueError("حدث اختلاف أثناء تنسيق الآية؛ تم إيقاف إنشاء الفيديو لمنع فقدان أي كلمة.")
    return lines

def paginate(lines: list[str]) -> list[list[str]]:
    return [lines[i:i+MAX_LINES_PER_PAGE] for i in range(0,len(lines),MAX_LINES_PER_PAGE)]

def make_block(lines: list[str], style=None) -> VGroup:
    style = style or get_style("green")
    texts = [Text(line,font=FONT_NAME,font_size=66,color=style["text"]) for line in lines]
    return VGroup(*texts).arrange(DOWN,buff=.32).move_to(ORIGIN)

class QuranScene(Scene):
    def construct(self):
        style_key = os.environ.get("QURAN_STYLE","green")
        style = get_style(style_key if style_key in STYLE_PRESETS else "green")
        self.camera.background_color = style["top"]
        self.add(build_background(style))
        self.add(decorative_frame(style))
        motif = decorative_motif(style,os.environ.get("QURAN_MOTIF") or style["motif"])
        self.add(motif)
        selected = None
        if SELECTED_AYAH_FILE.exists():
            selected = json.loads(SELECTED_AYAH_FILE.read_text(encoding="utf-8"))
        if selected and selected.get("ayahs"):
            surah = int(selected["surah"])
            ayahs = selected["ayahs"]
            ayah = int(ayahs[0]["ayah"])
            text = " ".join(
                f'{item["text"].strip()} ﴿{to_arabic_indic_digits(item["ayah"])}﴾'
                for item in ayahs
            )
        elif selected:
            surah,ayah,text = int(selected["surah"]),int(selected["ayah"]),selected["text"]
            ayahs = [{"ayah": ayah, "text": text}]
        else:
            surah,ayah,text,_ = choose_random_ayah()
            ayahs = [{"ayah": ayah, "text": text}]
            selected = {"surah": surah, "ayah": ayah, "text": text}
            SELECTED_AYAH_FILE.write_text(json.dumps(selected,ensure_ascii=False,indent=2),encoding="utf-8")
        surah_name = get_surah_name(surah)
        audio_file = selected.get("audio_file")
        if not audio_file or not Path(audio_file).is_file():
            audio_file = download_audio(surah,ayah,str(SELECTED_AUDIO_FILE.parent/f"audio_{surah}_{ayah}.mp3"))
        SELECTED_AUDIO_FILE.write_text(audio_file,encoding="utf-8")
        audio_length = float(MP3(audio_file).info.length)
        wrapped = wrap_text(text)
        if " ".join(wrapped).split() != " ".join(text.split()).split():
            raise ValueError("الآية المعروضة لا تطابق النص الأصلي؛ تم إيقاف التصدير لتجنب حذف الكلمات.")
        block = make_block(wrapped,style)
        max_width,max_height = config.frame_width-1.2,manim_config.frame_height-6.0
        block.scale(min(1.0,max_width/block.width,max_height/block.height)).move_to(ORIGIN+DOWN*.1)
        heading = VGroup(
            Text(surah_name,font=FONT_NAME,font_size=46,color=style["text"]),
            Text(
                f'آية {to_arabic_indic_digits(ayah)}' if len(ayahs) == 1 else
                f'الآيات {to_arabic_indic_digits(ayahs[0]["ayah"])}–{to_arabic_indic_digits(ayahs[-1]["ayah"])}',
                font=FONT_NAME,font_size=30,color=style["accent"]
            ),
        ).arrange(DOWN,buff=.18).move_to(UP*(config.frame_height/2-2.1))
        divider = Line(LEFT*.55,RIGHT*.55,color=style["gold"],stroke_width=1.8).next_to(heading,DOWN,buff=.48)
        footer = Text(BRAND_NAME,font=FONT_NAME,font_size=30,color=style["info"]).move_to(DOWN*(config.frame_height/2-1.45))
        # A soft halo, deliberately subtle so it never washes out the glyphs.
        scale = style["glow_size"] / 0.40
        glow = VGroup(*[Circle(radius=(1.5+i*.7)*scale,stroke_width=0,fill_color=style["glow"],fill_opacity=style["glow_strength"]*.04) for i in range(5)]).move_to(block.get_center()+DOWN*(style["glow_y"]-.5)*config.frame_height)
        self.add(glow)
        entrance = min(.8,max(.2,audio_length*.15))
        self.play(FadeIn(heading,shift=DOWN*.12),FadeIn(divider),FadeIn(block,shift=UP*.12),FadeIn(footer),run_time=entrance,rate_func=smooth)
        # Animate the motif during the entrance only. Keeping its updater alive
        # throughout the recitation forces Manim to render thousands of frames.
        # Freeze it before the long static hold so Manim can reuse a single frame.
        motif.clear_updaters()
        self.wait(max(.1,audio_length-entrance)+.1)
