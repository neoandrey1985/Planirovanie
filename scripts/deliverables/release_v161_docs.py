# -*- coding: utf-8 -*-
"""v1.61.1: актуализация документации под Базу знаний после v1.60–v1.61.

Что обновляет:
  • версию во всех .docx / .pptx до 1.61.1;
  • тексты про wiki: WYSIWYG-лента Confluence-стиля, создание/удаление
    пространств и страниц, хранение Markdown;
  • слайд презентации «База знаний»;
  • дату на титулах (07.12.2026).

Снимок: build/shots/wiki.jpg (переснять capture_shots.py --only wiki).
Идемпотентно. Запуск: python scripts/deliverables/release_v161_docs.py
"""
import copy, glob, os, pathlib, re, docx
from docx.shared import Inches
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

os.chdir(pathlib.Path(__file__).resolve().parents[2])
SH = pathlib.Path("build/shots")
NEWV = "1.61.1"
OLD_VERS = ("1.61.0", "1.60.2", "1.60.1", "1.60.0", "1.59.0", "1.58.0", "1.57.0")

REPL = [
    # outdated WYSIWYG ribbon wording (v1.60.0)
    ("В режиме правки — визуальный редактор с лентой Шрифт / Абзац / Рисование / Вставка. Страницы хранятся как Markdown; live-блоки и связи с бэклогом сохраняются.",
     "В режиме правки — визуальный редактор с компактной лентой в стиле Confluence (стили, списки, цвет, таблица, Live-блоки через «+», undo/redo). Страницы хранятся как Markdown; live-блоки и связи с бэклогом сохраняются."),
    ("В приложении появилась проектная вики: пространства → дерево страниц → Markdown с версиями, связями на бэклог и live-блоками метрик (лёгкий аналог Confluence).",
     "Проектная вики: пространства и страницы создаются и удаляются редактором; WYSIWYG-редактор с лентой в стиле Confluence; хранение Markdown с версиями, связями на бэклог и live-блоками метрик."),
    ("Раздел «База знаний» — проектная вики: пространства, дерево страниц, Markdown, версии, связи с бэклогом и live-блоки метрик.",
     "Раздел «База знаний» — проектная вики: создание/удаление пространств и страниц, WYSIWYG-редактор, Markdown, версии, связи с бэклогом и live-блоки метрик."),
    ("Пространства (spaces) с видимостью team / editors / admin; страницы образуют дерево через parentId.",
     "Редактор создаёт пространства (с домашней страницей «Обзор») и страницы; удаление — × в списках или «Удалить» на странице. Страницы образуют дерево через parentId."),
    ("После обновления до v1.60.0 Flyway применит миграцию V16 (wiki_spaces / wiki_pages). Раздел «База знаний» доступен в меню «Знания».",
     "Миграция V16 (wiki_spaces / wiki_pages) уже в схеме. С v1.61 редактор создаёт и удаляет пространства и страницы; WYSIWYG-лента — в стиле Confluence. Раздел «База знаний» — в меню «Знания»."),
    ("v1.60.0 · 29.10.2026", "v1.61.1 · 07.12.2026"),
    ("· v1.60.0 · 29.10.2026", "· v1.61.1 · 07.12.2026"),
]

UG_BULLETS_ADD = [
    "Создание и удаление пространств и страниц (кнопки «＋», × в списках, «Удалить» на тулбаре); новое пространство получает страницу «Обзор».",
    "WYSIWYG-лента в стиле Confluence: одна строка, меню ▾ для оформления/списков/выравнивания/цвета, таблица с выбором размера, Live-блоки через «+».",
]

SLIDE_TITLE = "База знаний (wiki)"
SLIDE_SUB = "WYSIWYG, пространства и страницы."
SLIDE_BULLETS = [
    "•  Создание/удаление spaces и страниц.",
    "•  Лента Confluence-стиля, таблица, Live.",
    "•  Markdown, версии, связи с бэклогом.",
]


def set_par(p, text):
    for r in p.runs[1:]:
        r.text = ""
    if p.runs:
        p.runs[0].text = text
    else:
        p.add_run(text)


def replace_in(d, a, b):
    n = 0
    for p in d.paragraphs:
        if a in p.text and b not in p.text:
            set_par(p, p.text.replace(a, b))
            n += 1
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    if a in p.text and b not in p.text:
                        set_par(p, p.text.replace(a, b))
                        n += 1
    return n


def version(d):
    pars = list(d.paragraphs) + [p for t in d.tables for r in t.rows for c in r.cells for p in c.paragraphs] \
        + [p for s in d.sections for hf in (s.header, s.footer) for p in hf.paragraphs]
    n = 0
    for p in pars:
        for old in OLD_VERS:
            if old in p.text and NEWV not in p.text:
                for r in p.runs:
                    r.text = r.text.replace(old, NEWV)
                if old in p.text:  # runs didn't cover whole text
                    set_par(p, p.text.replace(old, NEWV))
                n += 1
                break
    return n


def ensure_bullets_after(d, after_title, bullets):
    """Append missing bullets under a Heading 2 section."""
    idxs = [i for i, p in enumerate(d.paragraphs) if p.style.name.startswith("Heading") and after_title in p.text]
    if not idxs:
        return 0
    start = idxs[0]
    end = len(d.paragraphs)
    for i in range(start + 1, len(d.paragraphs)):
        if d.paragraphs[i].style.name.startswith("Heading"):
            end = i
            break
    existing = "\n".join(p.text for p in d.paragraphs[start:end])
    added = 0
    anchor = d.paragraphs[end] if end < len(d.paragraphs) else None
    for b in bullets:
        if b in existing:
            continue
        p = d.add_paragraph(b, style="List Bullet")
        if anchor is not None:
            anchor._p.addprevious(p._p)
        added += 1
    return added


def bump_docs():
    for fn in sorted(glob.glob("*.docx")) + sorted(glob.glob("Тестовая документация/*.docx")):
        d = docx.Document(fn)
        n = version(d)
        r = 0
        for a, b in REPL:
            r += replace_in(d, a, b)
        bullets = 0
        if fn.startswith("Руководство_пользователя"):
            bullets = ensure_bullets_after(d, "База знаний (wiki)", UG_BULLETS_ADD)
            # also refresh WYSIWYG heading body if still old-ish
            for p in d.paragraphs:
                if p.text.strip() == "База знаний: WYSIWYG":
                    # next non-empty paragraph
                    pass
        d.save(fn)
        print(fn, "ver", n, "repl", r, "bullets", bullets)


def find_slide(prs, title):
    for i, s in enumerate(prs.slides):
        for shp in s.shapes:
            if shp.has_text_frame and title in shp.text_frame.text:
                return i, s
    return None, None


def set_shape_text(slide, idx, text):
    shapes = [s for s in slide.shapes if s.has_text_frame]
    if idx < len(shapes):
        tf = shapes[idx].text_frame
        if tf.paragraphs:
            if tf.paragraphs[0].runs:
                tf.paragraphs[0].runs[0].text = text
            else:
                tf.paragraphs[0].text = text


def bump_pptx():
    prs = Presentation("Презентация_приложения.pptx")
    # version bump everywhere
    for s in prs.slides:
        for shp in s.shapes:
            if not shp.has_text_frame:
                continue
            for p in shp.text_frame.paragraphs:
                for r in p.runs:
                    for old in OLD_VERS:
                        if old in r.text:
                            r.text = r.text.replace(old, NEWV)
    i, slide = find_slide(prs, SLIDE_TITLE)
    if slide is None:
        print("pptx: wiki slide missing — skip content update")
    else:
        # subtitle / bullets: rewrite known text frames when they mention spaces/tree
        shapes = [s for s in slide.shapes if s.has_text_frame]
        for shp in shapes:
            t = shp.text_frame.text
            if "Пространства, дерево" in t or "spaces" in t.lower() or "Live-блоки" in t or "Markdown-страниц" in t:
                # replace whole frame with new subtitle or bullets
                if "•" in t or "Spaces" in t or "Live" in t:
                    # bullet block
                    tf = shp.text_frame
                    lines = SLIDE_BULLETS
                    for pi, para in enumerate(tf.paragraphs):
                        txt = lines[pi] if pi < len(lines) else ""
                        if para.runs:
                            para.runs[0].text = txt
                            for rr in para.runs[1:]:
                                rr.text = ""
                        else:
                            para.text = txt
                    # clear leftover paragraphs
                    for pi in range(len(lines), len(tf.paragraphs)):
                        para = tf.paragraphs[pi]
                        if para.runs:
                            para.runs[0].text = ""
                            for rr in para.runs[1:]:
                                rr.text = ""
                        else:
                            para.text = ""
                elif "Пространства" in t and "live" in t.lower():
                    set_shape_text(slide, shapes.index(shp), SLIDE_SUB)
        # refresh picture from wiki.jpg if present
        img = SH / "wiki.jpg"
        if img.exists():
            for shp in list(slide.shapes):
                if shp.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    slide.shapes.add_picture(str(img), shp.left, shp.top, width=shp.width)
                    break
        print("pptx: updated wiki slide")
    prs.save("Презентация_приложения.pptx")
    print("pptx saved", NEWV)


if __name__ == "__main__":
    bump_docs()
    bump_pptx()
    print("done", NEWV)
