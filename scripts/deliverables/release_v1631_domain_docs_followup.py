# -*- coding: utf-8 -*-
"""v1.63.1: добить презентацию и пробелы в комплекте по доменной auth (follow-up к 1.63.0)."""
import copy
import pathlib

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

ROOT = pathlib.Path(__file__).resolve().parents[2]
DECK = ROOT / "Презентация_приложения.pptx"
NEWV = "1.63.1"
TITLE = "Доменная аутентификация"
SUB = "LDAP · Kerberos/SPNEGO · гибрид с локальным admin"
BULLETS = [
    "LDAP/AD bind: логин/пароль формы → каталог; JIT app_users (auth_provider=LDAP).",
    "Kerberos/SPNEGO: «Войти через Windows» → /api/auth/negotiate + keytab/SPN.",
    "Гибрид: AUTH_LOCAL_USERS=all|admin-only; локальный ADMIN для аварийного входа.",
    "Группы AD → роли VIEWER/EDITOR/ADMIN; тот же Bearer для SPA, analytics, WebSocket.",
]


def clone_slide(prs, src):
    blank = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank)
    for shp in src.shapes:
        el = copy.deepcopy(shp.element)
        slide.shapes._spTree.insert_element_before(el, "p:extLst")
    return slide


def find_slide(prs, needle):
    for i, s in enumerate(prs.slides):
        for shp in s.shapes:
            if shp.has_text_frame and needle in shp.text_frame.text:
                return i, s
    return None, None


def set_shape_text(slide, idx, text):
    shapes = [s for s in slide.shapes if s.has_text_frame]
    if idx < len(shapes):
        tf = shapes[idx].text_frame
        if tf.paragraphs:
            if tf.paragraphs[0].runs:
                tf.paragraphs[0].runs[0].text = text
                for r in tf.paragraphs[0].runs[1:]:
                    r.text = ""
            else:
                tf.paragraphs[0].text = text


def ensure_slide(prs):
    if any(TITLE in (shp.text_frame.text if shp.has_text_frame else "")
           for s in prs.slides for shp in s.shapes):
        print("pptx: slide already present")
        return
    _, anchor = find_slide(prs, "Support")
    if anchor is None:
        _, anchor = find_slide(prs, "Параметры")
    src = anchor or prs.slides[min(2, len(prs.slides) - 1)]
    slide = clone_slide(prs, src)
    # Clear picture-heavy content by rewriting first text shapes
    shapes = [s for s in slide.shapes if s.has_text_frame]
    if shapes:
        set_shape_text(slide, 0, TITLE)
    if len(shapes) > 1:
        set_shape_text(slide, 1, SUB + "\n" + "\n".join("•  " + b for b in BULLETS))
    else:
        box = slide.shapes.add_textbox(Inches(0.6), Inches(1.8), Inches(12), Inches(4.5))
        tf = box.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        p.text = SUB
        p.font.size = Pt(18)
        p.font.color.rgb = RGBColor(45, 91, 227)
        for b in BULLETS:
            p = tf.add_paragraph()
            p.text = "•  " + b
            p.font.size = Pt(16)
            p.level = 0
    print("pptx: added", TITLE)


def main():
    prs = Presentation(str(DECK))
    ensure_slide(prs)
    prs.save(str(DECK))
    print("saved", DECK.name)


if __name__ == "__main__":
    main()
