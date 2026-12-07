# -*- coding: utf-8 -*-
"""v1.59.0: База знаний (wiki) — пространства, дерево, версии, связи, live-блоки.
Обновляет тексты документов/презентации и версию.
Снимок: capture_shots.py --only wiki → build/shots/wiki.jpg.
Идемпотентно. Запуск: python scripts/deliverables/release_v159_wiki.py"""
import copy, glob, os, pathlib, docx
from docx.shared import Inches
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

os.chdir(pathlib.Path(__file__).resolve().parents[2])
SH = pathlib.Path("build/shots")
OLDV, NEWV = "1.58.0", "1.59.0"
REPL = [
    ("Интеграция со всеми продуктами Atlassian: Jira, Jira Service Management, Jira Product Discovery, Confluence, Compass, Bitbucket, Trello, Opsgenie, Statuspage и Bamboo.",
     "Интеграция со всеми продуктами Atlassian: Jira, Jira Service Management, Jira Product Discovery, Confluence, Compass, Bitbucket, Trello, Opsgenie, Statuspage и Bamboo. Внутри приложения — раздел «База знаний» (wiki) как лёгкий аналог Confluence."),
]
UG = ("База знаний (wiki)",
      "Раздел «База знаний» — проектная вики: пространства, дерево страниц, Markdown, версии, связи с бэклогом и live-блоки метрик.",
      ["Пространства (spaces) с видимостью team / editors / admin; страницы образуют дерево через parentId.",
       "Черновик / опубликовано / архив; история версий (до 20 снимков) с восстановлением.",
       "Связи [[task:T-01]], decision / release / sprint ведут в соответствующие разделы.",
       "Live-блоки wiki-live: sprint-kpis, risks-open, portfolio-rag, release-scope, task-table; «Snapshot live» фиксирует текст для аудита.",
       "Хаб «Знания» в компактном меню объединяет wiki, FAQ и Support."],
      [("wiki.jpg", "База знаний: пространство, дерево страниц и live-блоки")])
DESC = ("База знаний (wiki)",
        "В приложении появилась проектная вики: пространства → дерево страниц → Markdown с версиями, связями на бэклог и live-блоками метрик (лёгкий аналог Confluence).")
SLIDE = ("📖", "База знаний (wiki)", "Пространства, дерево, версии и live-блоки.", "wiki.jpg", [
    "•  Spaces → дерево Markdown-страниц.",
    "•  Версии, связи с бэклогом.",
    "•  Live-блоки sprint-kpis / risks / portfolio."])
ANCHOR_SLIDE = "Что это"
ADMIN_NOTE = ("Миграция V16 — база знаний",
              "Flyway V16 добавляет таблицы wiki_spaces и wiki_pages (дерево страниц, labels/links/history в JSON). Коллекции wikiSpaces и wikiPages входят в GET/PUT /api/state.")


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
        for old in (OLDV, "1.57.0", "1.56.1", "1.56.0"):
            if old in p.text and NEWV not in p.text:
                for r in p.runs: r.text = r.text.replace(old, NEWV)
                n += 1
                break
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
            for cand in ("Портфель", "FAQ", "Support", "Обзор", "Дашборд"):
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
                    if fn.startswith("Иллюстрированное") and (SH / "wiki.jpg").exists():
                        add_pic(d, anchor, "wiki.jpg", "База знаний: пространства и live-блоки", 5.8)
                    added = True
        if fn.startswith("Руководство_администратора"):
            if not any(ADMIN_NOTE[0] in p.text for p in d.paragraphs):
                heads = [p for p in d.paragraphs if p.style.name.startswith("Heading")]
                if heads:
                    anchor = heads[-1]
                    put_before(anchor, d.add_paragraph(ADMIN_NOTE[0], style="Heading 2"))
                    put_before(anchor, d.add_paragraph(ADMIN_NOTE[1]))
                    added = True
        if fn.startswith("Инструкция_по_развёртыванию"):
            # ensure version bump only — already in version()
            pass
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
            if shp.has_text_frame:
                for old in (OLDV, "1.57.0", "1.56.1"):
                    if old in shp.text_frame.text and NEWV not in shp.text_frame.text:
                        for p in shp.text_frame.paragraphs:
                            for r in p.runs: r.text = r.text.replace(old, NEWV)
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
