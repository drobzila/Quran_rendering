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
config.frame_width, config.frame_height = 9, 16
config.pixel_width, config.pixel_height = 1080, 1920
VIDEO_TITLE = ""
FALLBACK_TITLES = ["تلاوة قرآنية مؤثرة 🌿", "راحة نفسية مع القرآن الكريم", "آيات تريح القلب 🤍", "استمع لكلام الله بخشوع", "تلاوة هادئة للقلب والروح", "القرآن الكريم بصوت جميل", "آيات من القرآن الكريم", "تلاوة قصيرة ومؤثرة", "سكينة وطمأنينة مع القرآن", "أجمل التلاوات القرآنية", "دقيقة من الجمال القرآني", "تلاوة تلامس القلب", "نور القرآن الكريم ✨", "كلام الله يريح القلوب", "استمع وتدبر آيات الله"]
FONT_NAME = "Amiri"
FONT_SIZE_AYAH = 72
WRAP_WIDTH_CHARS = 42
MAX_LINES_PER_PAGE = 5
LINE_SPACING = 0.5
BRAND_NAME = "نسمات القرآن"
RECITERS = ["ar.husary", "ar.abdulbasitmurattal", "ar.minshawi", "ar.mahermuaiqly"]
RECITER = "ar.husary"
SHORTS_OUTPUT = "Quran_Shorts.mp4"
MIN_AYAH_CHARACTERS, MIN_DURATION, MAX_DURATION = 100, 8, 25
TEMP_AUDIO = str(ROOT_DIR / "temp.mp3")
SELECTED_AYAH_FILE = ROOT_DIR / "selected_ayah.json"
SELECTED_AUDIO_FILE = ROOT_DIR / "selected_audio.txt"
TITLE_FILE = ROOT_DIR / "title.txt"

# Each preset defines a genuinely contrasting palette, text contrast, and ornament behavior.
STYLE_PRESETS = {
    # Dark emerald: warm ivory ayah text with restrained jade and antique-gold details.
    "green": {"name":"زمردي","top":"#05251F","bottom":"#0B3B32","text":"#F5F1DF","accent":"#83D7B7","info":"#C8DCCF","gold":"#D9B86C","glow":"#42A98A","motif_opacity":0.075,"motion":0.0},
    # Pale blue parchment: deep navy text keeps the recitation crisp rather than washed out.
    "midnight": {"name":"ليلي","top":"#DCE8F2","bottom":"#BFD2E3","text":"#17334D","accent":"#315E83","info":"#3D5870","gold":"#8A6A35","glow":"#7CA4C9","motif_opacity":0.065,"motion":0.012},
    # Royal indigo: soft ivory text, lavender ornament, and a muted gold highlight.
    "royal": {"name":"ملكي","top":"#17152F","bottom":"#30264F","text":"#F7F0DE","accent":"#C9B6F0","info":"#DCD4ED","gold":"#E4C77A","glow":"#A68BD8","motif_opacity":0.075,"motion":0.0},
    # Deep teal: cool pearl text and turquoise accents, distinct from the emerald preset.
    "ocean": {"name":"فيروزي عميق","top":"#062D3A","bottom":"#0B4852","text":"#E6F5F1","accent":"#67C5C3","info":"#C5E1DE","gold":"#D4B36A","glow":"#50AEB0","motif_opacity":0.065,"motion":0.01},
    # Warm parchment: dark espresso text with earthy bronze details.
    "sand": {"name":"صحراوي","top":"#F4E8D2","bottom":"#E3CFAC","text":"#342719","accent":"#805A2F","info":"#69553E","gold":"#8F642F","glow":"#C49A5B","motif_opacity":0.055,"motion":0.0},
    # Graphite blue: cool near-white text and steel-blue ornament.
    "slate": {"name":"رصين","top":"#171F2B","bottom":"#303D4B","text":"#F1F4F6","accent":"#B7C9D8","info":"#D6DFE7","gold":"#CBB47B","glow":"#8196AA","motif_opacity":0.055,"motion":0.008},
    # Oxblood and copper: deliberately avoids pink accents.
    "burgundy": {"name":"عنابي","top":"#2B1018","bottom":"#4A1C25","text":"#F8EFE4","accent":"#D7A56D","info":"#E6D7C8","gold":"#D5B16D","glow":"#B66B45","motif_opacity":0.07,"motion":0.0},
    # Clean warm ivory: dark brown typography and restrained heritage-gold details.
    "ivory": {"name":"عاجي","top":"#FFF9EE","bottom":"#EDE0C9","text":"#30271D","accent":"#8B633D","info":"#66513C","gold":"#8F642F","glow":"#C8A66B","motif_opacity":0.045,"motion":0.0},
    # Near-black charcoal: silver-white typography with cool metallic details.
    "obsidian": {"name":"فضي أسود","top":"#080B10","bottom":"#1B222B","text":"#EEF2F5","accent":"#B9C6D5","info":"#D2D8E0","gold":"#B7C5D5","glow":"#8194AA","motif_opacity":0.045,"motion":0.006},
    # Aubergine violet: pale lilac typography and champagne-gold details, not magenta.
    "plum": {"name":"بنفسجي هادئ","top":"#21172F","bottom":"#392746","text":"#F2ECFA","accent":"#C2A9E8","info":"#D9CFE7","gold":"#D8BF86","glow":"#9B7CC5","motif_opacity":0.06,"motion":0.01},
}
MOTIF_KEYS = ["rosette", "eight_point_star", "nested_medallion", "diamond_lattice", "flower", "archwork"]
