# -*- coding: utf-8 -*-
"""v1.80.1: полный комплект документов (повестка + join в новой вкладке).

Пересобирает весь обязательный набор: скриншоты, UG/описания/развёртывание/админ,
pptx, видео, Excel, architecture, full kit, test docs, sync frontend/docs.

Запуск: python3 scripts/deliverables/release_v1801_full_kit.py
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
NEWV, NEWD = "1.80.1", "10.12.2026"
NOTE = (
    "v1.80.1: в Конференциях повестка формируется автоматически (спринт/церемония) "
    "или вручную; «Присоединиться» / «В комнату» открывают комнату в отдельной вкладке "
    "браузера (?meet=… + window.open), без оверлея в текущем окне."
)
NOTE_OLD = (
    "v1.80.0: в Конференциях повестка формируется автоматически или вручную; "
    "«Присоединиться» открывает комнату в новой вкладке браузера."
)

ROOM_JS = """()=>{setPerm('editor');applyPerms();
 AUTH.mode='server';AUTH.token='t';AUTH.user='Иванов';AUTH.username='editor';
 LIVE.ritual='daily';LIVE.canAdmin=true;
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
 const sp=compute().cur;
 ST.daily=(ST.daily||[]).concat([{id:'DL-DOC',sprint:sp,participant:'Орлова',yesterday:'',today:'',blocker:'Нет ответа API'}]);
 try{sessionStorage.setItem('confHubTab','rooms');}catch(e){}
 views();activate('conferences');window.scrollTo(0,0);}"""
        )
        pg.wait_for_timeout(450)
        pg.screenshot(path=str(room.SH / "s_conferences.jpg"), type="jpeg", quality=82)
        pg.screenshot(path=str(room.SH / "conferences.jpg"), type="jpeg", quality=82)
        pg.evaluate(ROOM_JS)
        pg.wait_for_timeout(450)
        pg.screenshot(path=str(room.SH / "s_meet_room.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots ok")


def stamp_docx(path: pathlib.Path) -> int:
    doc = Document(str(path))
    changed = 0
    # Drop superseded short stamps from incomplete 1.80.x releases
    for p in list(doc.paragraphs[:25]):
        t = (p.text or "").strip()
        if t.startswith("v1.80.0:") or t.startswith("v1.80.1:") and t != NOTE:
            if "повестка" in t or "Присоединиться" in t or "новой вкладке" in t or "отдельной вкладке" in t:
                # clear old note paragraph content; keep structure, rewrite below
                for r in p.runs:
                    r.text = ""
                if p.runs:
                    p.runs[0].text = NOTE
                    p.runs[0].bold = True
                else:
                    p.add_run(NOTE).bold = True
                changed += 1
    blob = "\n".join(p.text for p in doc.paragraphs[:25])
    if NOTE not in blob and doc.paragraphs:
        idx = min(3, len(doc.paragraphs) - 1)
        new_p = doc.paragraphs[idx].insert_paragraph_before(NOTE)
        for r in new_p.runs:
            r.bold = True
        changed += 1
    for p in doc.paragraphs[:16]:
        for r in p.runs:
            t = r.text or ""
            nt = t
            for old in ("v1.80.0", "v1.79.0", "v1.78.0"):
                nt = nt.replace("PRO · " + old, "PRO · v" + NEWV)
                nt = re.sub(rf"\b{re.escape(old)}\s*·\s*\d{{2}}\.\d{{2}}\.\d{{4}}", "v" + NEWV + " · " + NEWD, nt)
            if nt != t:
                r.text = nt
                changed += 1
    # Body hints for conferences / join
    for p in doc.paragraphs:
        raw = p.text or ""
        if "Конференц" in raw or "Присоединиться" in raw or "повестк" in raw.lower():
            for r in p.runs:
                t = r.text or ""
                nt = t
                if "в той же вкладке" in nt:
                    nt = nt.replace("в той же вкладке", "в новой вкладке браузера")
                if "оверлеем в текущей" in nt:
                    nt = nt.replace("оверлеем в текущей", "отдельной вкладкой")
                if nt != t:
                    r.text = nt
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
            room.set_text(ssh, "Повестка авто/вручную · join в новой вкладке.")
            room.set_paras(
                bsh,
                [
                    "•  Повестка: авто из спринта/церемонии или вручную.",
                    "•  «Заполнить из авто» копирует пункты в ручной список.",
                    "•  «Присоединиться» → отдельная вкладка (?meet=…).",
                    "•  Без оверлея комнаты в текущем окне планировщика.",
                ],
            )
            print("slide", t)
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    txt = r.text or ""
                    for old in ("v1.80.0", "v1.79.0", "v1.78.0"):
                        if old in txt:
                            r.text = txt.replace(old, "v" + NEWV)
                            txt = r.text
    prs.save(str(room.DECK))
    print("pptx", len(prs.slides))


def main():
    # 1) screenshots for UI change
    capture()
    # optional: refresh all NAV shots (heavier) — conferences-focused is enough for this release,
    # but also refresh images in docs from build/shots
    run([sys.executable, str(HERE / "capture_shots.py"), "--only", "conferences,daily,demo,retro,grooming,piboard"])

    for name in [
        "Руководство_пользователя_Планирование_спринта_PRO.docx",
        "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
        "Описание_Планирование_спринта_PRO.docx",
        "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
        "Руководство_администратора_Планирование_спринта_PRO.docx",
    ]:
        print("docx", name, stamp_docx(ROOT / name))

    patch_pptx()
    run([sys.executable, str(HERE / "refresh_images.py")])
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "gen_xlsx.py")])
    run([sys.executable, str(HERE / "build_video.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])

    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:14])
    assert "v1.80.1" in blob, blob[:400]
    assert NOTE[:40] in blob.replace("\n", " ") or "отдельной вкладке" in blob
    print("done", NEWV)


if __name__ == "__main__":
    main()
