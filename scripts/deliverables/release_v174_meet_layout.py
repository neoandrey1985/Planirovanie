# -*- coding: utf-8 -*-
"""v1.74.0: pin/сеть/low-CPU, чат→задача, протокол, таймер/блокеры, UX.

Запуск: python3 scripts/deliverables/release_v174_meet_layout.py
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
NEWV, NEWD = "1.74.0", "10.12.2026"
NOTE = (
    "v1.74.0: в комнате ВКС — закрепление участника, индикатор сети и low-CPU; "
    "чат сохраняется у спринта и создаёт задачу; после выхода пишется протокол; "
    "в панели таймер и блокеры; тест динамика и горячие клавиши M/V/Esc."
)

ROOM_JS = """()=>{setPerm('editor');applyPerms();
 AUTH.mode='server';AUTH.token='t';AUTH.user='Иванов';AUTH.username='editor';
 LIVE.ritual='daily';LIVE.canAdmin=true;LIVE.pinId='p1';LIVE.netQ={p0:'excellent',p1:'poor'};LIVE.view='speaker';
 document.getElementById('ml_title').textContent='Дэйли';
 document.getElementById('ml_status').textContent='ritual-daily · low-CPU';
 document.getElementById('ml_rec').hidden=false;document.getElementById('ml_rec').textContent='● Идёт запись · Иванов';
 mlLobby(false);mlSetView('speaker');
 const grid=document.getElementById('ml_grid');grid.innerHTML='';
 [['Иванов','#1a3348','p0'],['Петрова','#243044','p1']].forEach(([name,bg,id])=>{
  const el=document.createElement('div');el.className='ml-tile'+(id==='p1'?' pinned':'');el.dataset.id=id;
  el.innerHTML='<div class="ml-videos" style="min-height:220px;background:'+bg+'"></div><div class="ml-name"></div><div class="ml-micbadge">🎤</div><button type="button" class="ml-pinbtn">📌</button><div class="ml-net '+(id==='p1'?'poor':'excellent')+'">'+(id==='p1'?'слабая сеть':'сеть ок')+'</div>';
  el.querySelector('.ml-name').textContent=name;grid.appendChild(el);
 });
 mlLayout();document.getElementById('ml_side').hidden=false;mlAgendaPaint();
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
        pg.evaluate("""()=>{setPerm('editor');applyPerms();views();activate('conferences');window.scrollTo(0,0);}""")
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
            nt = t.replace("PRO · v1.73.0", "PRO · v" + NEWV)
            nt = re.sub(r"\bv1\.73\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", "v" + NEWV + " · " + NEWD, nt)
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
                room.set_text(ssh, "Pin, протокол, таймер и горячие клавиши.")
                room.set_paras(
                    bsh,
                    [
                        "•  Закрепление участника и индикатор качества сети.",
                        "•  Чат у спринта и «/задача» прямо в бэклог.",
                        "•  После выхода — протокол встречи в карточке ВКС.",
                        "•  Таймер и блокеры в боковой панели; M/V/Esc.",
                    ],
                )
            else:
                room.set_text(tsh, "Окно комнаты")
                room.set_text(ssh, "Раскладка, протокол и клавиши как в Meet.")
                room.set_paras(
                    bsh,
                    [
                        "•  Pin/spotlight и low-CPU для слабых клиентов.",
                        "•  Бейдж «идёт запись» показывает, кто начал.",
                        "•  Тест динамика перед входом; адаптив панели.",
                        "•  Повестка, таймер и блокеры рядом с видео.",
                    ],
                )
            print("slide", t)
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if "v1.73.0" in (r.text or ""):
                        r.text = r.text.replace("v1.73.0", "v" + NEWV)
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
    assert "v1.74.0" in blob
    print("done", NEWV)


if __name__ == "__main__":
    main()
