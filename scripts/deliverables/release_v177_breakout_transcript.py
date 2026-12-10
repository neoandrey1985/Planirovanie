# -*- coding: utf-8 -*-
"""v1.77.0: сессионные залы, конспект речи, план встречи.

Запуск: python3 scripts/deliverables/release_v177_breakout_transcript.py
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

from docx import Document
from playwright.sync_api import sync_playwright
from pptx import Presentation

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_v166_room_slides as room  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = (ROOT / "frontend" / "index.html").as_uri()
NEWV, NEWD = "1.77.0", "10.12.2026"
NOTE = (
    "v1.77.0: сессионные залы (2–6) с таймером и «собрать всех», конспект речи "
    "в браузере → протокол и action items, план встречи в карточке ВКС с напоминанием "
    "в разделе Конференции."
)

ROOM_JS = """()=>{setPerm('editor');applyPerms();
 AUTH.mode='server';AUTH.token='t';AUTH.user='Иванов';AUTH.username='editor';
 LIVE.ritual='daily';LIVE.canAdmin=true;LIVE.parentRitual='';
 LIVE.breakout={parent:'daily',rooms:[{id:'cbhall1',title:'Зал 1'},{id:'cbhall2',title:'Зал 2'}],endsAt:Date.now()+600000,assigned:{editor:'cbhall1'}};
 LIVE.transcript=[{at:Date.now(),who:'Иванов',text:'Нужно сделать задачу по API'},{at:Date.now(),who:'Петрова',text:'Договорились взять в спринт'}];
 document.getElementById('ml_title').textContent='Дэйли · сессионные залы';
 document.getElementById('ml_status').textContent='ritual-daily · 2 уч.';
 mlLobby(false);
 const grid=document.getElementById('ml_grid');grid.innerHTML='';
 [['Иванов','#1a3348','editor'],['Петрова','#243044','p2']].forEach(([name,bg,id])=>{
  const el=document.createElement('div');el.className='ml-tile';el.dataset.id=id;
  el.innerHTML='<div class="ml-videos" style="min-height:200px;background:'+bg+'"></div><div class="ml-name"></div><div class="ml-micbadge">🎤</div>';
  el.querySelector('.ml-name').textContent=name;grid.appendChild(el);
 });
 mlLayout();document.getElementById('ml_side').hidden=false;mlAgendaPaint();mlBreakoutPaint();mlTranscriptPaint();
 document.getElementById('meetlive').classList.add('open');
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""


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
 const when=new Date(Date.now()+45*60*1000).toISOString().slice(0,16);
 ST.meetings=ST.meetings||{};
 ST.meetings.daily=Object.assign(meetBag('daily'),{provider:'В приложении',host:'Иванов',schedule:{at:when,who:'Иванов;Петрова',note:'синк'}});
 views();activate('conferences');window.scrollTo(0,0);}"""
        )
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(room.SH / "s_conferences.jpg"), type="jpeg", quality=82)
        pg.evaluate(ROOM_JS)
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(room.SH / "s_meet_room.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots ok")


def stamp_docx(path: pathlib.Path) -> int:
    doc = Document(str(path))
    changed = 0
    blob = "\n".join(p.text for p in doc.paragraphs[:20])
    if NOTE not in blob and doc.paragraphs:
        idx = min(3, len(doc.paragraphs) - 1)
        new_p = doc.paragraphs[idx].insert_paragraph_before(NOTE)
        for r in new_p.runs:
            r.bold = True
        changed += 1
    for p in doc.paragraphs[:14]:
        for r in p.runs:
            t = r.text or ""
            nt = t.replace("PRO · v1.76.0", "PRO · v" + NEWV)
            nt = re.sub(r"\bv1\.76\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", "v" + NEWV + " · " + NEWD, nt)
            if nt != t:
                r.text = nt
                changed += 1
    doc.save(str(path))
    return changed


def patch_pptx():
    prs = Presentation(str(room.DECK))
    for s in prs.slides:
        t = room.title_of(s)
        if t in ("Конференции", "Окно комнаты", "Комната ВКС"):
            try:
                icon, tsh, ssh, bsh, psh = room.parts(s)
            except Exception:
                continue
            if t == "Конференции":
                room.set_text(ssh, "Сессионные залы, конспект и план встречи.")
                room.set_paras(
                    bsh,
                    [
                        "•  Сессионные залы 2–6 с таймером и сбором.",
                        "•  Конспект речи → протокол и action items.",
                        "•  План встречи в карточке ВКС.",
                        "•  Напоминание в разделе Конференции.",
                    ],
                )
            else:
                room.set_text(tsh, "Окно комнаты")
                room.set_text(ssh, "Залы и конспект в боковой панели.")
                room.set_paras(
                    bsh,
                    [
                        "•  Открытие залов и «собрать всех».",
                        "•  Старт/стоп конспекта речи.",
                        "•  Наследование ведущего в сессии.",
                        "•  Протокол с transcript и actions.",
                    ],
                )
            print("slide", t)
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if "v1.76.0" in (r.text or ""):
                        r.text = r.text.replace("v1.76.0", "v" + NEWV)
    prs.save(str(room.DECK))
    print("pptx", len(prs.slides))


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def main():
    capture()
    for name in [
        "Руководство_пользователя_Планирование_спринта_PRO.docx",
        "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
        "Описание_Планирование_спринта_PRO.docx",
        "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
        "Руководство_администратора_Планирование_спринта_PRO.docx",
    ]:
        print("docx", name, stamp_docx(ROOT / name))
    patch_pptx()
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "gen_xlsx.py")])
    run([sys.executable, str(HERE / "build_video.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])
    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:12])
    assert "v1.77.0" in blob
    print("done", NEWV)


if __name__ == "__main__":
    main()
