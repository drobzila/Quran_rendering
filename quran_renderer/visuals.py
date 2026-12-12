from __future__ import annotations
import numpy as np
from manim import *
from .config import FONT_NAME, get_style, resolve_color

def build_background(style=None):
    style = style or get_style("green")
    h, w = config.pixel_height, config.pixel_width
    top = np.array(color_to_rgb(style["top"]), dtype=np.float32) * 255
    bottom = np.array(color_to_rgb(style["bottom"]), dtype=np.float32) * 255
    angle = np.radians(style.get("angle", 90))
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    blend = (xs / w) * np.cos(angle) + (ys / h) * np.sin(angle)
    blend = ((blend - blend.min()) / (blend.max() - blend.min()))[..., None]
    rgb = (top + (bottom - top) * blend).astype(np.uint8)
    return ImageMobject(rgb).set(height=config.frame_height, width=config.frame_width)

def decorative_motif(style=None, motif_key=None):
    style = style or get_style("green")
    motif_key = motif_key or style.get("motif", "rosette")
    if motif_key == "rosette":
        petals = VGroup(*[Circle(radius=.78).move_to(.78*np.array([np.cos(TAU*i/8),np.sin(TAU*i/8),0])) for i in range(8)])
        motif = VGroup(Circle(radius=.82), petals, Circle(radius=1.62), Circle(radius=1.78))
    elif motif_key == "eight_point_star":
        motif = VGroup(RegularPolygon(n=8).scale(1.75), Square(side_length=2.45).rotate(PI/4), Square(side_length=2.45), Circle(radius=.58))
    elif motif_key == "nested_medallion":
        motif = VGroup(Circle(radius=1.8), Circle(radius=1.55), RegularPolygon(n=12).scale(1.35), RegularPolygon(n=6).scale(.95), RegularPolygon(n=6).scale(.62).rotate(PI/6))
    elif motif_key == "diamond_lattice":
        diamonds = VGroup(*[Square(side_length=.78).rotate(PI/4).move_to([x,y,0]) for x in (-1.05,0,1.05) for y in (-1.05,0,1.05)])
        motif = VGroup(diamonds, Square(side_length=3.25).rotate(PI/4))
    elif motif_key == "flower":
        petals = VGroup(*[Ellipse(width=.72,height=1.35).move_to(.68*np.array([np.cos(TAU*i/8),np.sin(TAU*i/8),0])).rotate(TAU*i/8) for i in range(8)])
        motif = VGroup(petals, Circle(radius=.42), Circle(radius=1.55))
    else:
        arches = VGroup(*[Arc(radius=r,start_angle=0,angle=PI,arc_center=ORIGIN).shift(DOWN*.15) for r in (.75,1.05,1.35,1.65)])
        motif = VGroup(arches, Line(LEFT*1.7,RIGHT*1.7).shift(DOWN*.15))
    motif.set_color(resolve_color(style, style.get("motif_color", "accent"))).set_stroke(width=1.5).set(width=4.15).move_to(ORIGIN)
    motif.set_opacity(style.get("motif_opacity", .08))
    speed = style.get("motion", 0)
    if speed:
        motif.add_updater(lambda mob, dt: mob.rotate(TAU*speed*dt))
    return motif

def decorative_divider(width=2.0, style=None):
    color = (style or get_style("green"))["gold"]
    return Line(LEFT*(width/2), RIGHT*(width/2), stroke_color=color, stroke_width=1.5)

def ayah_number_circle(number: str) -> VGroup:
    circle = Circle(radius=.35, color=GOLD, stroke_width=3)
    label = Text(number, font=FONT_NAME, font_size=28, color=GOLD).move_to(circle.get_center())
    return VGroup(circle, label)

def progress_bar(total_width=None, y=None):
    total_width = total_width or config.frame_width-.4
    y = y if y is not None else -(config.frame_height/2-.5)
    track = Line(LEFT*(total_width/2),RIGHT*(total_width/2),stroke_color=GRAY_E,stroke_width=6)
    return track.move_to([0,y,0])

def corner_ornament(x: float, y: float, flip_x: float, flip_y: float, style=None) -> VGroup:
    gold = (style or get_style("green"))["gold"]
    horizontal = Line(ORIGIN,RIGHT*1.0,color=gold,stroke_width=1.2).move_to([x+flip_x*.5,y,0])
    vertical = Line(ORIGIN,DOWN*1.0,color=gold,stroke_width=1.2).move_to([x,y-flip_y*.5,0])
    diamond = Square(side_length=.2,color=gold,stroke_width=1.1,fill_opacity=0).rotate(PI/4).move_to([x+flip_x*.22,y-flip_y*.22,0])
    dot = Dot([x+flip_x*.58,y-flip_y*.58,0],radius=.025,color=gold)
    return VGroup(horizontal,vertical,diamond,dot).set_opacity(.48)

def decorative_frame(style=None):
    """إطار حسب style["frame"]: none / single / double / corners (المنطقة الآمنة للنص تبقى فارغة)."""
    style = style or get_style("green")
    kind = style.get("frame", "double")
    frame = VGroup()
    if kind == "none":
        return frame
    color = resolve_color(style, style.get("frame_color", "gold"))
    w, h = config.frame_width, config.frame_height
    margin = style.get("frame_inset", 23) / 540 * w
    stroke = style.get("frame_width", 3) * 0.35
    inset = .14
    if kind in ("single", "double"):
        frame.add(Rectangle(width=w - 2 * margin, height=h - 2 * margin, stroke_color=color, stroke_width=stroke, fill_opacity=0))
    if kind == "double":
        frame.add(Rectangle(width=w - 2 * (margin + inset), height=h - 2 * (margin + inset), stroke_color=color, stroke_width=stroke * .45, fill_opacity=0).set_opacity(.35))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - margin - .08), sy * (h / 2 - margin - .08)
            if kind == "corners":
                length = 1.0
                x0, y0 = sx * (w / 2 - margin), sy * (h / 2 - margin)
                frame.add(Line([x0, y0, 0], [x0 - sx * length, y0, 0], stroke_color=color, stroke_width=stroke * 1.2))
                frame.add(Line([x0, y0, 0], [x0, y0 - sy * length, 0], stroke_color=color, stroke_width=stroke * 1.2))
            frame.add(Square(side_length=0.20, stroke_color=color, stroke_width=1.1, fill_opacity=0).rotate(PI / 4).move_to([x, y, 0]))
            frame.add(Dot([x, y, 0], radius=0.025, color=color))
    return frame.set_opacity(.52)
