# -*- coding: utf-8 -*-
"""v1.82.0: знак приложения в шапке и favicon (вариант A — спринт и рост).

Запуск: python3 scripts/deliverables/release_v182_logo.py
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

from docx import Document
from docx.shared import Cm
from playwright.sync_api import sync_playwright
from pptx import Presentation

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_v166_room_slides as room  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = (ROOT / "frontend" / "index.html").as_uri()
NEWV, NEWD = "1.82.0", "11.12.2026"
NOTE = (
    "v1.82.0: в шапке — знак приложения (рамка, три столбца ролей/потоков, "
    "дуга спринта и шеврон роста); тот же знак во вкладке браузера (favicon.svg)."
)
HEAD = "Знак приложения (v1.82.0)"
BODY = [
    "В шапке слева от названия — знак приложения: рамка, три столбца (роли и потоки команды), дуга спринта и шеврон роста. Раньше на этом месте была синяя точка.",
    "Тот же знак открывается во вкладке браузера (файл favicon.svg). В тёмной теме рамка знака в шапке берёт цвета панели и текста.",
    "На узком экране название скрывается, знак остаётся рядом с меню и поиском.",
]
REPL = {
    "Меню пользователя (аватар ▾): «Мой профиль» (тема, плотность, стартовая страница, пароль), роль и вход, данные (Excel, отчёт PPTX, JSON, импорт, сброс), видеообзор, «Выйти».":
        "В шапке — знак приложения. Меню пользователя (аватар ▾): «Мой профиль» (тема, плотность, стартовая страница, пароль), роль и вход, данные (Excel, отчёт PPTX, JSON, импорт, сброс), видеообзор, «Выйти».",
    "Меню пользователя (аватар ▾): «Мой профиль» (там же тема, плотность, стартовая страница и пароль — глава 21), роль и вход, данные (Excel, отчёт PPTX, JSON, импорт JSON и CSV/Jira, сброс), видеообзор, «Выйти».":
        "В шапке — знак приложения. Меню пользователя (аватар ▾): «Мой профиль» (там же тема, плотность, стартовая страница и пароль — глава 21), роль и вход, данные (Excel, отчёт PPTX, JSON, импорт JSON и CSV/Jira, сброс), видеообзор, «Выйти».",
    "На телефоне шапка не переполняется: название приложения скрывается, остаются меню, поиск, «＋ Создать», точка состояния и аватар.":
        "На телефоне шапка не переполняется: название приложения скрывается, остаются знак приложения, меню, поиск, «＋ Создать», точка состояния и аватар.",
}
OLD_VERS = ("v1.81.0", "v1.80.1", "v1.80.0", "v1.79.0")


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def set_text(p, text):
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ""
    else:
        p.add_run(text)


def capture():
    room.SH.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
        pg = ctx.new_page()
        pg.goto(APP)
        pg.wait_for_function("() => typeof activate === 'function'")
        pg.evaluate("()=>{try{endTour&&endTour()}catch(e){} views(); activate('myday');}")
        pg.wait_for_timeout(400)
        brand = pg.locator(".brand")
        brand.screenshot(path=str(room.SH / "s_brand_logo.jpg"), type="jpeg", quality=90)
        pg.locator("header.top").screenshot(path=str(room.SH / "s_header_logo.jpg"), type="jpeg", quality=88)
        pg.screenshot(path=str(room.SH / "s_myday.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots ok")


def stamp_docx(path: pathlib.Path, illustrated: bool = False) -> int:
    doc = Document(str(path))
    changed = 0
    for p in list(doc.paragraphs[:30]):
        t = (p.text or "").strip()
        if t.startswith("v1.81.") or t.startswith("v1.82.0:"):
            if any(x in t for x in ("Конференц", "фон", "Права", "реакц", "знак", "favicon", "шапке")):
                set_text(p, NOTE)
                for r in p.runs:
                    r.bold = True
                changed += 1
    blob = "\n".join(p.text for p in doc.paragraphs[:30])
    if NOTE not in blob and doc.paragraphs:
        idx = min(3, len(doc.paragraphs) - 1)
        new_p = doc.paragraphs[idx].insert_paragraph_before(NOTE)
        for r in new_p.runs:
            r.bold = True
        changed += 1
    for p in doc.paragraphs:
        if p.text in REPL:
            set_text(p, REPL[p.text])
            changed += 1
        raw = p.text or ""
        # Не переписывать чужие changelog-строки (конференции и т.п.) на номер этого релиза.
        if re.match(r"^v1\.\d+\.\d+:", raw.strip()) and "знак" not in raw.lower() and "favicon" not in raw.lower():
            continue
        for r in p.runs:
            t = r.text or ""
            nt = t
            for old in OLD_VERS:
                nt = nt.replace("PRO · " + old, "PRO · v" + NEWV)
                nt = re.sub(
                    rf"\b{re.escape(old)}\s*·\s*\d{{2}}\.\d{{2}}\.\d{{4}}",
                    "v" + NEWV + " · " + NEWD,
                    nt,
                )
            if ("PRO · v" + NEWV) in nt or "Управление кросс-функциональной командой PRO" in raw:
                nt = nt.replace(" · 10.12.2026", " · " + NEWD)
            if nt != t:
                r.text = nt
                changed += 1
    if not any((p.text or "").strip() == HEAD for p in doc.paragraphs):
        doc.add_paragraph(HEAD, style="Heading 1")
        for line in BODY:
            doc.add_paragraph(line, style="List Bullet")
        if illustrated:
            shot = room.SH / "s_header_logo.jpg"
            if shot.exists():
                doc.add_picture(str(shot), width=Cm(16))
        changed += 1
    if path.name.startswith("Release_Notes"):
        if not any((p.text or "").startswith("v1.82.0") for p in doc.paragraphs):
            anchor = next((p for p in doc.paragraphs if (p.text or "").startswith("v1.81.0")), None)
            if anchor is not None:
                head = anchor.insert_paragraph_before("v1.82.0 · 2026-12-11")
                head.style = anchor.style
                for line in BODY:
                    anchor.insert_paragraph_before(line, style="List Bullet")
                changed += 1
            else:
                doc.add_paragraph("v1.82.0 · 2026-12-11", style="Heading 1")
                for line in BODY:
                    doc.add_paragraph(line, style="List Bullet")
                changed += 1
    doc.save(str(path))
    return changed


def patch_pptx():
    prs = Presentation(str(room.DECK))
    for s in prs.slides:
        t = room.title_of(s)
        if t == "Простая навигация":
            try:
                icon, tsh, ssh, bsh, psh = room.parts(s)
            except Exception:
                continue
            room.set_text(ssh, "Знак в шапке · 15 пунктов меню.")
            room.set_paras(
                bsh,
                [
                    "•  Знак приложения слева от названия (и во вкладке браузера).",
                    "•  Родственные разделы — вкладки одного пункта.",
                    "•  «Все разделы» — полный список с поиском.",
                    "•  На телефоне остаётся знак, меню и поиск.",
                ],
            )
            print("slide", t)
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    txt = r.text or ""
                    for old in OLD_VERS:
                        if old in txt:
                            r.text = txt.replace(old, "v" + NEWV)
                            txt = r.text
    prs.save(str(room.DECK))
    print("pptx", len(prs.slides))


def main():
    capture()
    run([sys.executable, str(HERE / "capture_shots.py"), "--only", "myday,params,support"])

    docs = [
        ("Руководство_пользователя_Планирование_спринта_PRO.docx", False),
        ("Иллюстрированное_описание_Планирование_спринта_PRO.docx", True),
        ("Описание_Планирование_спринта_PRO.docx", False),
        ("Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx", False),
        ("Руководство_администратора_Планирование_спринта_PRO.docx", False),
        ("Release_Notes_Планирование_спринта_PRO.docx", False),
    ]
    for name, ill in docs:
        print("docx", name, stamp_docx(ROOT / name, illustrated=ill))

    patch_pptx()
    run([sys.executable, str(HERE / "refresh_images.py")])
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "gen_xlsx.py")])
    run([sys.executable, str(HERE / "build_video.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])

    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:50])
    assert "1.82.0" in blob or "v1.82.0" in blob, blob[:500]
    assert "знак" in blob.lower() or "favicon" in blob.lower(), blob[:600]
    print("done", NEWV)


if __name__ == "__main__":
    main()
