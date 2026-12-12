from quran_renderer.config import STYLE_PRESETS, MOTIF_KEYS
from quran_renderer.scene import wrap_text


def test_has_ten_styles():
    assert len(STYLE_PRESETS) == 10


def test_style_presets_have_required_fields():
    required = {"name", "top", "bottom", "text", "accent", "info", "gold", "glow", "motif_opacity", "motion"}
    for style in STYLE_PRESETS.values():
        assert required <= set(style)


def test_motif_catalog():
    assert len(MOTIF_KEYS) == 6
    assert len(set(MOTIF_KEYS)) == len(MOTIF_KEYS)


def test_wrap_text_preserves_every_word():
    sample = " ".join(["هذه"] * 80)
    lines = wrap_text(sample)
    assert " ".join(lines).split() == sample.split()
    assert all(lines)

def _relative_luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(first: str, second: str) -> float:
    lighter, darker = sorted(
        (_relative_luminance(first), _relative_luminance(second)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def test_ayah_text_has_strong_contrast_on_both_gradient_ends():
    for name, style in STYLE_PRESETS.items():
        for background in (style["top"], style["bottom"]):
            assert _contrast_ratio(style["text"], background) >= 4.5, (
                f"{name} ayah text does not have sufficient contrast on {background}"
            )


def test_secondary_text_has_readable_contrast_on_both_gradient_ends():
    for name, style in STYLE_PRESETS.items():
        for field in ("accent", "info"):
            for background in (style["top"], style["bottom"]):
                assert _contrast_ratio(style[field], background) >= 3.0, (
                    f"{name} {field} does not have sufficient contrast on {background}"
                )

        for background in (style["top"], style["bottom"]):
            assert _contrast_ratio(style["gold"], background) >= 3.0, (
                f"{name} gold divider does not have sufficient contrast on {background}"
            )



def test_get_style_merges_defaults_and_details():
    from quran_renderer.config import get_style, DEFAULTS
    for key in STYLE_PRESETS:
        style = get_style(key)
        assert set(DEFAULTS) <= set(style)
        assert style["motif"] in MOTIF_KEYS
        assert style["frame"] in {"none", "single", "double", "corners"}


def test_all_styles_use_dark_text_on_light_background():
    for name, style in STYLE_PRESETS.items():
        assert _relative_luminance(style["text"]) < 0.05, f"{name} text is not dark"
        assert _relative_luminance(style["top"]) > 0.5, f"{name} background is not light"


def test_ornament_colors_are_readable_on_light_backgrounds():
    from quran_renderer.config import get_style
    for name in STYLE_PRESETS:
        style = get_style(name)
        for field in ("accent", "info", "gold"):
            for background in (style["top"], style["bottom"]):
                assert _contrast_ratio(style[field], background) >= 4.5, f"{name} {field}"
