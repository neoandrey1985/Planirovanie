# -*- coding: utf-8 -*-
"""v1.73.0: хост-очередь, гостевой #meet/, запись, реакции/повестка, E2EE.

- Снимки комнаты с очередью допуска, панелью ведущего, повесткой и реакциями.
- Обновление слайдов «Конференции» / «Окно комнаты» / «Видео внутри приложения».
- Титулы документов → v1.73.0 · 10.12.2026.
- Пересборка kit / architecture / test docs / xlsx / video + sync frontend/docs.

Запуск: python3 scripts/deliverables/release_v173_meet_host.py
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
NEWV, NEWD = "1.73.0", "10.12.2026"
NOTE = (
    "v1.73.0: комната ВКС — очередь допуска (впустить/отклонить), панель ведущего, "
    "реакции и «рука», повестка в комнате; гостевой вход по #meet/<комната>; "
    "надёжнее клиентская запись; опция E2EE и усиленное шумоподавление."
)

CONF_JS = """()=>{setPerm('editor');applyPerms();
 ST.rooms=[{id:'cdemo01',title:'С заказчиком',mode:'saved',host:'admin',sprint:3,allowRec:true,recShare:true,wait:true,exp:0,rec:[]}];
 views();activate('conferences');window.scrollTo(0,0);
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""

ROOM_JS = """()=>{setPerm('editor');applyPerms();
 AUTH.mode='server';AUTH.token='t';AUTH.user='Иванов';AUTH.username='editor';
 meetPrefs().bg='lake';meetPrefs().zoom=100;meetPrefs().noise=true;
 views();activate('conferences');
 LIVE.ritual='cdemo01';LIVE.canAdmin=true;LIVE.knocks=[{id:'guest-anna',name:'Анна'}];LIVE.hands={'p1':true};
 document.getElementById('ml_title').textContent='С заказчиком';
 document.getElementById('ml_status').textContent='custom-cdemo01 · E2EE';
 document.getElementById('ml_rec').hidden=false;
 mlLobby(false);mlSetView('gallery');
 const grid=document.getElementById('ml_grid'); grid.innerHTML='';
 [['Иванов А.','#1a3348','p0'],['Петрова М.','#243044','p1'],['Анна (ждёт)','#2a3b2f','guest-anna']].forEach(([name,bg,id],i)=>{
  const el=document.createElement('div'); el.className='ml-tile'+(i===0?' speak':''); el.dataset.id=id;
  el.innerHTML='<div class="ml-videos" style="min-height:220px;background:'+bg+'"></div><div class="ml-name"></div><div class="ml-micbadge">🎤</div>';
  el.querySelector('.ml-name').textContent=name; grid.appendChild(el);
 });
 mlSetHand('p1',true);mlKnockRender();mlAgendaPaint();
 document.getElementById('ml_people').hidden=false;mlRoster();
 document.getElementById('ml_side').hidden=false;
 document.getElementById('meetlive').classList.add('open');
 mlShowReact('👍');mlShowReact('👏');
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""

LOBBY_JS = """()=>{setPerm('editor');applyPerms();
 document.getElementById('meetlive').classList.add('open');
 mlLobby(true);
 document.getElementById('ml_title').textContent='Дэйли';
 document.getElementById('ml_guest_row').hidden=false;
 document.getElementById('ml_guest_name').value='Гость';
 document.getElementById('ml_pref_e2ee').checked=true;
 document.getElementById('ml_e2ee_row').hidden=false;
 document.getElementById('ml_pref_e2eekey').value='demo-key';
 document.getElementById('ml_people').hidden=true;
 document.getElementById('ml_side').hidden=true;
 document.getElementById('ml_wait').hidden=true;
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""


def capture():
    room.SH.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(APP)
        pg.wait_for_function("() => typeof activate === 'function' && typeof meetPrefs === 'function'")
        pg.evaluate(CONF_JS)
        pg.wait_for_timeout(450)
        pg.screenshot(path=str(room.SH / "s_conferences.jpg"), type="jpeg", quality=82)
        pg.screenshot(path=str(room.SH / "conferences.jpg"), type="jpeg", quality=82)
        pg.evaluate(ROOM_JS)
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(room.SH / "s_meet_room.jpg"), type="jpeg", quality=82)
        pg.evaluate(LOBBY_JS)
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(room.SH / "s_meet_lobby_guest.jpg"), type="jpeg", quality=82)
        pg.evaluate("""()=>{document.getElementById('meetlive').classList.remove('open');
          document.getElementById('ml_settings_panel').hidden=true;
          const b=meetBag('daily'); b.provider='В приложении';
          views(); activate('daily'); window.scrollTo(0,0);}""")
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(room.SH / "s_meet_daily.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots ok")


def stamp_text(text: str) -> str:
    if not text:
        return text
    out = text
    out = out.replace("PRO · v1.72.0", "PRO · v" + NEWV)
    out = out.replace("PRO · v1.71.0", "PRO · v" + NEWV)
    out = re.sub(r"\bv1\.72\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", "v" + NEWV + " · " + NEWD, out)
    out = re.sub(r"\bv1\.71\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", "v" + NEWV + " · " + NEWD, out)
    return out


def patch_docx(path: pathlib.Path) -> int:
    doc = Document(str(path))
    changed = 0

    def touch_runs(paragraphs):
        nonlocal changed
        for p in paragraphs:
            for r in p.runs:
                nt = stamp_text(r.text)
                if nt != r.text:
                    r.text = nt
                    changed += 1

    touch_runs(doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                touch_runs(cell.paragraphs)

    blob = "\n".join(p.text for p in doc.paragraphs[:20])
    if NOTE not in blob and doc.paragraphs:
        idx = min(3, len(doc.paragraphs) - 1)
        new_p = doc.paragraphs[idx].insert_paragraph_before(NOTE)
        for r in new_p.runs:
            r.bold = True
        changed += 1
    for p in doc.paragraphs[:12]:
        for r in p.runs:
            t = r.text
            nt = t
            if "PRO · v1.72.0" in t:
                nt = t.replace("PRO · v1.72.0", "PRO · v" + NEWV)
            elif re.fullmatch(r"v?1\.72\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", (t or "").strip()):
                nt = "v" + NEWV + " · " + NEWD
            if nt != t:
                r.text = nt
                changed += 1
    # Narrative: replace older meet bullets where still Zoom-only
    for p in doc.paragraphs:
        low = p.text.lower()
        if "в комнате" in low and "чат" in low and "очеред" not in low and "e2ee" not in low:
            for r in p.runs:
                if "чат" in r.text.lower() or "участник" in r.text.lower():
                    nt = r.text
                    if "очеред" not in nt.lower():
                        nt = nt.replace(
                            "чат, запись и список участников",
                            "очередь допуска, панель ведущего, реакции, повестка, чат и запись; гостевая ссылка #meet/… и E2EE",
                        ).replace(
                            "чат и список участников",
                            "очередь допуска, реакции, повестка, чат; #meet/… и E2EE",
                        )
                    if nt != r.text:
                        r.text = nt
                        changed += 1
    doc.save(str(path))
    return changed


def patch_pptx():
    prs = Presentation(str(room.DECK))
    for s in prs.slides:
        t = room.title_of(s)
        if t == "Конференции":
            icon, tsh, ssh, bsh, psh = room.parts(s)
            room.set_text(ssh, "Свои комнаты, ВКС, допуск и гостевая ссылка.")
            room.set_paras(
                bsh,
                [
                    "•  ВКС закреплены и открывают ту же комнату, что церемония.",
                    "•  Очередь допуска и панель ведущего (мик, камера, исключить).",
                    "•  Гостевой вход по ссылке #meet/<комната> без полного UI.",
                    "•  Реакции, «рука», повестка в комнате; опция E2EE.",
                ],
            )
            print("slide Конференции")
        elif t in ("Окно комнаты", "Комната ВКС", "Видео внутри приложения"):
            try:
                icon, tsh, ssh, bsh, psh = room.parts(s)
            except Exception:
                continue
            if t == "Видео внутри приложения":
                room.set_text(ssh, "LiveKit в приложении: от лобби до записи.")
                room.set_paras(
                    bsh,
                    [
                        "•  Предпросмотр, устройства, шумоподавление и E2EE-ключ.",
                        "•  Галерея / спикер, чат, участники и повестка рядом.",
                        "•  Запись Full HD с повтором загрузки на сервер.",
                        "•  Ведущий управляет допуском и устройствами гостей.",
                    ],
                )
            else:
                room.set_text(tsh, "Окно комнаты")
                room.set_text(ssh, "Как Zoom: панель, допуск, реакции и повестка.")
                room.set_paras(
                    bsh,
                    [
                        "•  Нижняя панель: мик, камера, экран, чат, рука, реакции.",
                        "•  Очередь «ждёт» с кнопками Впустить / Отклонить.",
                        "•  Повестка из данных ВКС открывается в боковой панели.",
                        "•  Ссылка копируется как #meet/<id> для гостей.",
                    ],
                )
            print("slide", t)
    # cover / footer stamps
    for s in prs.slides:
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if "v1.72.0" in (r.text or ""):
                        r.text = r.text.replace("v1.72.0", "v" + NEWV)
                    if "10.12.2026" in (r.text or "") and "v1.73" not in (r.text or ""):
                        pass
    prs.save(str(room.DECK))
    print("pptx slides", len(prs.slides))


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def main():
    capture()
    docs = [
        "Руководство_пользователя_Планирование_спринта_PRO.docx",
        "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
        "Описание_Планирование_спринта_PRO.docx",
        "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
        "Руководство_администратора_Планирование_спринта_PRO.docx",
    ]
    for name in docs:
        n = patch_docx(ROOT / name)
        print("docx", name, "edits~", n)
    patch_pptx()
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "gen_xlsx.py")])
    run([sys.executable, str(HERE / "build_video.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])
    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:12])
    assert "v1.73.0" in blob, blob[:400]
    assert "E2EE" in blob or "очеред" in blob.lower() or "#meet" in blob
    prs = Presentation(str(room.DECK))
    assert room.title_of(prs.slides[-1]) == "Итог"
    print("done", NEWV)


if __name__ == "__main__":
    main()
