# -*- coding: utf-8 -*-
"""v1.58.0: Портфель — история проектов из экспорта Claude.ai.
Обновляет тексты документов/презентации и версию.
Снимок: capture_shots.py --only portfolio → build/shots/portfolio.jpg.
Идемпотентно. Запуск: python scripts/deliverables/release_v158_portfolio_history.py"""
import copy, glob, os, pathlib, docx
from docx.shared import Inches
from docx.text.paragraph import Paragraph
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

os.chdir(pathlib.Path(__file__).resolve().parents[2])
SH = pathlib.Path("build/shots")
OLDV, NEWV = "1.57.0", "1.58.0"
REPL = [
    ("Портфельный обзор нескольких проектов: статус RAG, health, velocity, бюджет и прогресс.",
     "Портфельный обзор нескольких проектов: статус RAG, health, velocity, бюджет и прогресс; в демо — история инициатив из экспорта Claude.ai (How to use Claude, Sprint PRO, прототип «Планирование спринтов»)."),
]
UG = ("Портфель: история из Claude.ai",
      "В разделе «Портфель» в демо-данных и при миграции состояния появляются записи истории проектов из экспорта Claude.ai.",
      ["PO-04 «How to use Claude» — стартовый Claude Project с гайдом по промптам.",
       "PO-05 «Sprint PRO — дашборд планирования» — Frames-артефакт по книге Excel (28 листов).",
       "PO-06 «Планирование спринтов — приложение» — прототип SPA (18 версий Frames), предшественник текущего приложения.",
       "Недостающие записи дозаполняются при migrate() без затирания пользовательского портфеля."],
      [("portfolio.jpg", "Портфель: демо + история проектов Claude.ai")])
DESC = ("Портфель: история Claude.ai",
        "В портфель добавлена история проектов из экспорта Claude.ai: стартовый гайд, дашборд Sprint PRO и прототип SPA «Планирование спринтов».")
SLIDE = ("🗂", "Портфель: история Claude.ai", "Проекты из экспорта Claude в портфеле.", "portfolio.jpg", [
    "•  How to use Claude — стартовый Project.",
    "•  Sprint PRO — дашборд по Excel-книге.",
    "•  Прототип SPA → текущее приложение."])
ANCHOR_SLIDE = "Что это"


def put_before(anchor, p):
    anchor._p.addprevious(p._p); return p


def add_pic(d, anchor, img, cap, width):
    if not (SH / img).exists():
        print("   ! нет снимка", img); return
    p = d.add_paragraph(); p.alignment = 1; p.add_run().add_picture(str(SH / img), width=Inches(width)); put_before(anchor, p)
    c = d.add_paragraph(cap); c.alignment = 1
    for r in c.runs: r.italic = True
    put_before(anchor, c)


def set_par(p, text):
    for r in p.runs[1:]: r.text = ""
    if p.runs: p.runs[0].text = text
    else: p.add_run(text)


def replace_in(d, a, b):
    n = 0
    for p in d.paragraphs:
        if a in p.text and b not in p.text:
            set_par(p, p.text.replace(a, b)); n += 1
    return n


def version(d):
    pars = list(d.paragraphs) + [p for t in d.tables for r in t.rows for c in r.cells for p in c.paragraphs] \
        + [p for s in d.sections for hf in (s.header, s.footer) for p in hf.paragraphs]
    n = 0
    for p in pars:
        if OLDV in p.text:
            for r in p.runs: r.text = r.text.replace(OLDV, NEWV)
            n += 1
    return n


def next_heading(d, i):
    return next(p for p in d.paragraphs[i + 1:] if p.style.name.startswith("Heading"))


def heading(d, text, lvl="Heading 2"):
    return next(k for k, p in enumerate(d.paragraphs) if p.style.name == lvl and p.text.strip() == text)


def add_section(d, after_title, sec, width):
    title, text, bullets, pics = sec
    if any(p.text == title for p in d.paragraphs): return False
    try:
        anchor = next_heading(d, heading(d, after_title))
    except StopIteration:
        heads = [i for i, p in enumerate(d.paragraphs) if p.style.name.startswith("Heading 2")]
        if not heads: return False
        anchor = next_heading(d, heads[-1])
    put_before(anchor, d.add_paragraph(title, style="Heading 2")); put_before(anchor, d.add_paragraph(text))
    for b in bullets: put_before(anchor, d.add_paragraph(b, style="List Bullet"))
    for img, cap in pics: add_pic(d, anchor, img, cap, width)
    return True


def bump_docs():
    for fn in sorted(glob.glob("*.docx")) + sorted(glob.glob("Тестовая документация/*.docx")):
        d = docx.Document(fn); n = version(d); r = 0
        for a, b in REPL: r += replace_in(d, a, b)
        added = False
        if fn.startswith("Руководство_пользователя"):
            for cand in ("Портфель", "Обзор", "Дашборд", "Планирование"):
                try:
                    added = add_section(d, cand, UG, 5.8); break
                except StopIteration:
                    continue
            if not added:
                heads = [(i, p.text) for i, p in enumerate(d.paragraphs) if p.style.name == "Heading 2"]
                if heads:
                    added = add_section(d, heads[-2][1] if len(heads) > 1 else heads[-1][1], UG, 5.8)
        if fn.startswith("Описание_") or fn.startswith("Иллюстрированное"):
            if not any(DESC[0] in p.text for p in d.paragraphs):
                heads = [p for p in d.paragraphs if p.style.name.startswith("Heading")]
                if heads:
                    anchor = heads[-1]
                    put_before(anchor, d.add_paragraph(DESC[0], style="Heading 2"))
                    put_before(anchor, d.add_paragraph(DESC[1]))
                    if fn.startswith("Иллюстрированное") and (SH / "portfolio.jpg").exists():
                        add_pic(d, anchor, "portfolio.jpg", "Портфель с историей Claude.ai", 5.8)
                    added = True
        d.save(fn); print(fn, "ver", n, "repl", r, "sec", added)


def clone_slide(prs, src):
    blank = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank)
    for shp in src.shapes:
        el = copy.deepcopy(shp.element); slide.shapes._spTree.insert_element_before(el, "p:extLst")
    return slide


def find_slide(prs, title):
    for i, s in enumerate(prs.slides):
        for shp in s.shapes:
            if shp.has_text_frame and title in shp.text_frame.text: return i, s
    return None, None


def set_shape_text(slide, idx, text):
    shapes = [s for s in slide.shapes if s.has_text_frame]
    if idx < len(shapes):
        tf = shapes[idx].text_frame
        if tf.paragraphs:
            if tf.paragraphs[0].runs: tf.paragraphs[0].runs[0].text = text
            else: tf.paragraphs[0].text = text


def bump_pptx():
    prs = Presentation("Презентация_приложения.pptx")
    for s in prs.slides:
        for shp in s.shapes:
            if shp.has_text_frame and OLDV in shp.text_frame.text:
                for p in shp.text_frame.paragraphs:
                    for r in p.runs: r.text = r.text.replace(OLDV, NEWV)
    if not any(SLIDE[1] in (shp.text_frame.text if shp.has_text_frame else "") for s in prs.slides for shp in s.shapes):
        ai, anchor = find_slide(prs, ANCHOR_SLIDE)
        src = anchor or prs.slides[min(2, len(prs.slides) - 1)]
        slide = clone_slide(prs, src)
        set_shape_text(slide, 0, SLIDE[0] + "  " + SLIDE[1])
        set_shape_text(slide, 1, SLIDE[2])
        img = SH / SLIDE[3]
        if img.exists():
            for shp in list(slide.shapes):
                if shp.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    slide.shapes.add_picture(str(img), shp.left, shp.top, width=shp.width)
                    break
            else:
                slide.shapes.add_picture(str(img), Inches(0.5), Inches(2.0), width=Inches(9))
        print("pptx: added slide", SLIDE[1])
    else:
        print("pptx: slide already present")
    prs.save("Презентация_приложения.pptx"); print("pptx saved")


if __name__ == "__main__":
    bump_docs()
    bump_pptx()
    print("done", NEWV)
