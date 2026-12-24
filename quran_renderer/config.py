from __future__ import annotations
import logging
from pathlib import Path
from manim import config

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR
ASSETS_DIR = ROOT_DIR / "assets"
FONT_DIR = ASSETS_DIR / "fonts"
QURAN_FILE = ROOT_DIR / "quran.json"
USED_FILE = ROOT_DIR / "used_ayahs.json"
FONT_FILE = ROOT_DIR / "Amiri-Regular.ttf"
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("quran_renderer")
# Keep the portrait coordinate system, but let Manim CLI flags control pixel resolution and FPS.
# Setting pixel_width/pixel_height here overrides -r and can silently force full-resolution rendering.
config.frame_width, config.frame_height = 9, 16
VIDEO_TITLE = ""
FALLBACK_TITLES = ["تلاوة قرآنية مؤثرة 🌿", "راحة نفسية مع القرآن الكريم", "آيات تريح القلب 🤍", "استمع لكلام الله بخشوع", "تلاوة هادئة للقلب والروح", "القرآن الكريم بصوت جميل", "آيات من القرآن الكريم", "تلاوة قصيرة ومؤثرة", "سكينة وطمأنينة مع القرآن", "أجمل التلاوات القرآنية", "دقيقة من الجمال القرآني", "تلاوة تلامس القلب", "نور القرآن الكريم ✨", "كلام الله يريح القلوب", "استمع وتدبر آيات الله"]
FONT_NAME = "Amiri"
FONT_SIZE_AYAH = 72
WRAP_WIDTH_CHARS = 42
MAX_LINES_PER_PAGE = 5
LINE_SPACING = 0.5
BRAND_NAME = "نسمات القرآن"
# Six verified AlQuran Cloud audio editions; every generated video selects one.
RECITERS = [
    "ar.husary",
    "ar.abdulbasitmurattal",
    "ar.minshawi",
    "ar.mahermuaiqly",
    "ar.alafasy",
    "ar.muhammadayyoub",
]
RECITER = "ar.husary"  # Backward-compatible fallback only.
SHORTS_OUTPUT = "Quran_Shorts.mp4"
MIN_AYAH_CHARACTERS, MIN_DURATION, MAX_DURATION = 100, 8, 25
TEMP_AUDIO = str(ROOT_DIR / "temp.mp3")
SELECTED_AYAH_FILE = ROOT_DIR / "selected_ayah.json"
SELECTED_AUDIO_FILE = ROOT_DIR / "selected_audio.txt"
LAST_RECITER_FILE = ROOT_DIR / "last_reciter.txt"
TITLE_FILE = ROOT_DIR / "title.txt"

STYLE_PRESETS = {
    "green": {"name":"زمردي","top":"#E4F2E9","bottom":"#C5E1D1","text":"#000000","accent":"#1F6B52","info":"#2F5A49","gold":"#6F5526","glow":"#5FB394","motif_opacity":0.06,"motion":0.0},
    "midnight": {"name":"سماوي","top":"#DCE8F2","bottom":"#BFD2E3","text":"#000000","accent":"#274D6E","info":"#34506A","gold":"#6F5226","glow":"#7CA4C9","motif_opacity":0.065,"motion":0.012},
    "royal": {"name":"ملكي","top":"#E8E4F5","bottom":"#CFC6EA","text":"#000000","accent":"#4B3A8C","info":"#46406B","gold":"#63501F","glow":"#8F78D0","motif_opacity":0.06,"motion":0.0},
    "ocean": {"name":"فيروزي عميق","top":"#DDF0F2","bottom":"#BADDE2","text":"#000000","accent":"#11636B","info":"#2D5A60","gold":"#6F5526","glow":"#4AA3BF","motif_opacity":0.06,"motion":0.01},
    "sand": {"name":"صحراوي","top":"#F4E8D2","bottom":"#E3CFAC","text":"#000000","accent":"#6B4A25","info":"#5E4A34","gold":"#74511F","glow":"#C49A5B","motif_opacity":0.055,"motion":0.0},
    "slate": {"name":"رصين","top":"#DDE1EA","bottom":"#C3CAD8","text":"#000000","accent":"#3D4F6B","info":"#444E5E","gold":"#5C4D25","glow":"#8196AA","motif_opacity":0.055,"motion":0.008},
    "burgundy": {"name":"عنابي","top":"#F4E3E3","bottom":"#E6C5C6","text":"#000000","accent":"#7A2E3B","info":"#5E3C3F","gold":"#6F4F22","glow":"#B66B45","motif_opacity":0.06,"motion":0.0},
    "ivory": {"name":"عاجي","top":"#FFF9EE","bottom":"#EDE0C9","text":"#000000","accent":"#74502F","info":"#5C4933","gold":"#74511F","glow":"#C8A66B","motif_opacity":0.045,"motion":0.0},
    "obsidian": {"name":"فضي","top":"#EDEDED","bottom":"#D4D4D4","text":"#000000","accent":"#3A4656","info":"#4A4F57","gold":"#5A5340","glow":"#8194AA","motif_opacity":0.045,"motion":0.006},
    "plum": {"name":"بنفسجي هادئ","top":"#EFE6F5","bottom":"#DCCBEA","text":"#000000","accent":"#5E3A8A","info":"#5A4670","gold":"#6F5526","glow":"#9B7CC5","motif_opacity":0.06,"motion":0.01},
}
MOTIF_KEYS = ["rosette", "eight_point_star", "nested_medallion", "diamond_lattice", "flower", "archwork"]

# ---- التخصيص الإضافي ----
# القيم الافتراضية لأي نمط لم تُحدَّد له قيمة
DEFAULTS = {
    # الزخرفة
    "motif": "rosette",        # واحد من MOTIF_KEYS
    "motif_color": "accent",   # "accent" | "gold" | "text" | أو لون hex مباشر
    "motif_size": 120,         # حجم الوحدة المتكررة بالبكسل
    # الإطار
    "frame": "single",         # "none" | "single" | "double" | "corners"
    "frame_color": "gold",     # "gold" | "accent" | hex
    "frame_inset": 23,         # البعد عن حافة الفيديو
    "frame_width": 3,
    # التدرج
    "angle": 90,               # 90 = عمودي (top→bottom)، 135 = قطري، 0 = أفقي
    # التوهج
    "glow_strength": 0.20,     # 0 = بدون توهج
    "glow_size": 0.40,         # نصف قطر التوهج كنسبة من العرض
    "glow_y": 0.50,            # موضع التوهج عمودياً (0 أعلى، 1 أسفل)
    "glow_blur": 60,           # نعومة الحواف
}
STYLE_DETAILS = {
    "green":    {"motif":"eight_point_star","frame":"double","angle":100,"glow_strength":0.22},
    "midnight": {"motif":"archwork","frame":"single","angle":90,"motif_color":"accent"},
    "royal":    {"motif":"nested_medallion","frame":"double","angle":120,"motif_color":"gold"},
    "ocean":    {"motif":"diamond_lattice","frame":"single","angle":80,"glow_strength":0.25},
    "sand":     {"motif":"rosette","frame":"corners","angle":90,"frame_color":"accent"},
    "slate":    {"motif":"diamond_lattice","frame":"corners","angle":135,"glow_strength":0.15},
    "burgundy": {"motif":"flower","frame":"double","angle":110,"motif_color":"gold"},
    "ivory":    {"motif":"rosette","frame":"single","angle":90,"glow_strength":0.15},
    "obsidian": {"motif":"archwork","frame":"none","angle":90,"glow_strength":0.12},
    "plum":     {"motif":"flower","frame":"corners","angle":125,"glow_strength":0.22},
}

def get_style(key):
    """النمط الكامل = الأساسي + الافتراضي + التخصيص. الكود القديم الذي يقرأ STYLE_PRESETS لا يتأثر."""
    return {**DEFAULTS, **STYLE_PRESETS[key], **STYLE_DETAILS.get(key, {})}

def resolve_color(style, value):
    """يقبل اسم حقل لوني من النمط (مثل "gold") أو لوناً hex مباشراً."""
    return style[value] if value in style else value
