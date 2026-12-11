# -*- coding: utf-8 -*-
"""v1.81.0: Конференции как в Streamami — фоны, права, реакции. Полный комплект документов.

Запуск: python3 scripts/deliverables/release_v181_conf_parity.py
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
NEWV, NEWD = "1.81.0", "11.12.2026"
NOTE = (
    "v1.81.0: Конференции — расширенный каталог фонов и свой снимок в браузере; "
    "вкладки Звук/Видео/Фон/Права/Реакции в хабе и в комнате; права участников "
    "(микрофон, камера, экран, чат, рука, реакции) с синхронизацией ведущим; 32 реакции и звук."
)
HEAD = "Конференции: фоны, права и реакции (v1.81.0)"
BODY = [
    "В разделе «Конференции» меню «Настройки» разложено на «Звук», «Видео», «Фон на встрече», «Права участников» и «Реакции». В комнате то же меню: «Ещё → Настройки».",
    "Фонов больше: кухня, кафе, домашние и рабочие комнаты, переговорные, растения, город за окном и узоры. «Без фона» и «Размытие» остаются. Кнопка «+» загружает свой снимок — он хранится только в этом браузере; крестик убирает его.",
    "Права участников — микрофон, камера, экран, чат, поднятая рука и реакции. Одни права на все комнаты. Ведущий и соведущий этими ограничениями не связаны; изменения синхронизируются в комнате.",
    "Реакций 32. Тот же набор на кнопке смайла и во вкладке «Реакции». Звук реакции включается отдельно.",
]

ROOM_JS = """()=>{setPerm('editor');applyPerms();
 AUTH.mode='server';AUTH.token='t';AUTH.user='Иванов';AUTH.username='editor';
 LIVE.ritual='daily';LIVE.canAdmin=true;LIVE.rights=mlBlankRights();
 document.getElementById('ml_title').textContent='Дэйли';
 document.getElementById('ml_status').textContent='ritual-daily · 2 уч.';
 mlLobby(false);
 const grid=document.getElementById('ml_grid');grid.innerHTML='';
 [['Иванов','#1a3348','editor'],['Петрова','#243044','p2']].forEach(([name,bg,id])=>{
  const el=document.createElement('div');el.className='ml-tile';el.dataset.id=id;
  el.innerHTML='<div class="ml-videos" style="min-height:200px;background:'+bg+'"></div><div class="ml-name"></div>';
  el.querySelector('.ml-name').textContent=name;grid.appendChild(el);
 });
 mlLayout();
 document.getElementById('ml_side').hidden=false;mlSideTab('meet');mlAgendaPaint();
 document.getElementById('meetlive').classList.add('open');
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""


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
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(APP)
        pg.wait_for_function("() => typeof activate === 'function' && typeof meetPrefs === 'function'")
        pg.evaluate(
            """()=>{setPerm('editor');applyPerms();
 try{sessionStorage.setItem('confHubTab','settings');sessionStorage.setItem('confSetTab','bg');}catch(e){}
 views();activate('conferences');window.scrollTo(0,0);}"""
        )
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(room.SH / "s_conferences.jpg"), type="jpeg", quality=82)
        pg.screenshot(path=str(room.SH / "conferences.jpg"), type="jpeg", quality=82)
        pg.evaluate(
            """()=>{const b=document.querySelector('#v_conferences [data-conf-set="rights"]');if(b)b.click();}"""
        )
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(room.SH / "s_conf_rights.jpg"), type="jpeg", quality=82)
        pg.evaluate(
            """()=>{const b=document.querySelector('#v_conferences [data-conf-set="reacts"]');if(b)b.click();}"""
        )
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(room.SH / "s_conf_reacts.jpg"), type="jpeg", quality=82)
        pg.evaluate(ROOM_JS)
        pg.wait_for_timeout(400)
        pg.evaluate("()=>mlOpenSettings('bg')")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(room.SH / "s_meet_settings.jpg"), type="jpeg", quality=82)
        pg.evaluate("()=>{mlClosePops();}")
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(room.SH / "s_meet_room.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots ok")


def stamp_docx(path: pathlib.Path, illustrated: bool = False) -> int:
    doc = Document(str(path))
    changed = 0
    for p in list(doc.paragraphs[:30]):
        t = (p.text or "").strip()
        if t.startswith("v1.80.") or t.startswith("v1.81.0:"):
            if any(x in t for x in ("Конференц", "повестк", "Присоединиться", "фон", "Права", "реакц", "вкладке")):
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
    for p in doc.paragraphs[:20]:
        for r in p.runs:
            t = r.text or ""
            nt = t
            for old in ("v1.80.1", "v1.80.0", "v1.79.0", "v1.78.0"):
                nt = nt.replace("PRO · " + old, "PRO · v" + NEWV)
                nt = re.sub(
                    rf"\b{re.escape(old)}\s*·\s*\d{{2}}\.\d{{2}}\.\d{{4}}",
                    "v" + NEWV + " · " + NEWD,
                    nt,
                )
                nt = nt.replace(old, "v" + NEWV if old.startswith("v") else NEWV)
            if nt != t:
                r.text = nt
                changed += 1
    if not any((p.text or "").strip() == HEAD for p in doc.paragraphs):
        doc.add_paragraph(HEAD, style="Heading 1")
        for line in BODY:
            doc.add_paragraph(line, style="List Bullet")
        if illustrated:
            shot = room.SH / "s_conferences.jpg"
            if shot.exists():
                doc.add_picture(str(shot), width=Cm(16))
        changed += 1
    doc.save(str(path))
    return changed


def patch_pptx():
    prs = Presentation(str(room.DECK))
    for s in prs.slides:
        t = room.title_of(s)
        if t == "Конференции":
            try:
                icon, tsh, ssh, bsh, psh = room.parts(s)
            except Exception:
                continue
            room.set_text(ssh, "Фоны · права участников · 32 реакции.")
            room.set_paras(
                bsh,
                [
                    "•  Настройки: Звук / Видео / Фон / Права / Реакции.",
                    "•  Расширенный каталог фонов + свой снимок в браузере.",
                    "•  Права участников синхронизирует ведущий.",
                    "•  32 реакции; звук включается отдельно.",
                ],
            )
            print("slide", t)
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    txt = r.text or ""
                    for old in ("v1.80.1", "v1.80.0", "v1.79.0", "v1.78.0"):
                        if old in txt:
                            r.text = txt.replace(old, "v" + NEWV)
                            txt = r.text
    prs.save(str(room.DECK))
    print("pptx", len(prs.slides))


def main():
    capture()
    run([sys.executable, str(HERE / "capture_shots.py"), "--only", "conferences,daily,demo,retro,grooming,piboard"])

    docs = [
        ("Руководство_пользователя_Планирование_спринта_PRO.docx", False),
        ("Иллюстрированное_описание_Планирование_спринта_PRO.docx", True),
        ("Описание_Планирование_спринта_PRO.docx", False),
        ("Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx", False),
        ("Руководство_администратора_Планирование_спринта_PRO.docx", False),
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

    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:40])
    assert "1.81.0" in blob or "v1.81.0" in blob, blob[:500]
    assert "Права участников" in blob or "32 реакц" in blob or "свой снимок" in blob, blob[:600]
    print("done", NEWV)


if __name__ == "__main__":
    main()
