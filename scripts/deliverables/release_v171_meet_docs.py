# -*- coding: utf-8 -*-
"""v1.71.0: полный док-комплект для комнаты (Zoom-панель) + правка презентации.

- Снимки раздела «Конференции» и окна комнаты (панель / настройки / фоны).
- Обновление слайдов «Видео внутри приложения» и «Конференции», новый слайд «Окно комнаты».
- Титулы документов → v1.71.0 · 10.12.2026 (вместо застрявшего v1.61.1).
- Пересборка видеообзора и sync frontend/docs.

Запуск: python scripts/deliverables/release_v171_meet_docs.py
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
NEWV, NEWD = "1.71.0", "10.12.2026"
OLD_VER, OLD_DATE = "1.61.1", "07.12.2026"

CONF_JS = """()=>{setPerm('editor');applyPerms();
 ST.rooms=[{id:'cdemo01',title:'С заказчиком',mode:'saved',host:'admin',sprint:3,allowRec:true,recShare:true,wait:false,exp:0,rec:[]}];
 views();activate('conferences');window.scrollTo(0,0);
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""

ROOM_JS = """()=>{setPerm('editor');applyPerms();
 meetPrefs().bg='lake';meetPrefs().zoom=100;meetPrefs().noise=true;
 views();activate('conferences');
 document.getElementById('ml_title').textContent='С заказчиком';
 document.getElementById('ml_status').textContent='custom-cdemo01';
 document.getElementById('ml_rec').hidden=false;
 mlLobby(false);mlSetView('gallery');
 const grid=document.getElementById('ml_grid'); grid.innerHTML='';
 [['Иванов А.','#1a3348'],['Петрова М.','#243044'],['Сидоров К.','#2a3b2f']].forEach(([name,bg],i)=>{
  const el=document.createElement('div'); el.className='ml-tile'+(i===0?' speak':''); el.dataset.id='p'+i;
  el.innerHTML='<div class="ml-videos" style="min-height:220px;background:'+bg+'"></div><div class="ml-name"></div><div class="ml-micbadge">🎤</div>';
  el.querySelector('.ml-name').textContent=name; grid.appendChild(el);
 });
 mlRoster();
 document.getElementById('meetlive').classList.add('open');
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""

SETTINGS_JS = """()=>{setPerm('editor');applyPerms();
 meetPrefs().bg='office';
 document.getElementById('ml_title').textContent='С заказчиком';
 mlLobby(false);
 document.getElementById('meetlive').classList.add('open');
 mlPaintBgGrid(document.getElementById('ml_set_bg'), meetPrefs().bg);
 document.getElementById('ml_settings_panel').hidden=false;
 document.getElementById('ml_set_noise').checked=true;
 document.getElementById('ml_set_mirror').checked=true;
 document.getElementById('ml_set_zoom').value='120';
 document.getElementById('ml_set_zoom_lab').textContent='120%';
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
        pg.evaluate(ROOM_JS)
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(room.SH / "s_meet_room.jpg"), type="jpeg", quality=82)
        pg.evaluate(SETTINGS_JS)
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(room.SH / "s_meet_settings.jpg"), type="jpeg", quality=82)
        # also keep daily card shot current
        pg.evaluate("""()=>{document.getElementById('meetlive').classList.remove('open');
          document.getElementById('ml_settings_panel').hidden=true;
          const b=meetBag('daily'); b.provider='В приложении';
          views(); activate('daily'); window.scrollTo(0,0);}""")
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(room.SH / "s_meet_daily.jpg"), type="jpeg", quality=82)
        # generic conferences NAV shot used by capture_shots naming
        pg.evaluate(CONF_JS)
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(room.SH / "conferences.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots ok")


def _stamp_run(text: str) -> str:
    # Cover stuck on v1.61.1 / 07.12.2026 while changelog head is already v1.71.0.
    t = text.replace("v" + OLD_VER, "v" + NEWV)
    t = t.replace(OLD_DATE, NEWD)
    return t


def bump_covers():
    files = [
        "Руководство_пользователя_Планирование_спринта_PRO.docx",
        "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
        "Описание_Планирование_спринта_PRO.docx",
        "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
        "Руководство_администратора_Планирование_спринта_PRO.docx",
    ]
    for name in files:
        path = ROOT / name
        doc = Document(str(path))
        changed = 0
        for p in doc.paragraphs[:20]:
            for r in p.runs:
                nt2 = _stamp_run(r.text)
                if nt2 != r.text:
                    r.text = nt2
                    changed += 1
        for table in doc.tables[:3]:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for r in p.runs:
                            nt2 = _stamp_run(r.text)
                            if nt2 != r.text:
                                r.text = nt2
                                changed += 1
        doc.save(str(path))
        print("cover", name, "edits~", changed)


def update_pptx():
    prs = Presentation(str(room.DECK))
    # Update existing meet slides
    updates = {
        "Видео внутри приложения": (
            "📹",
            "LiveKit · галерея / спикер · /rtc · TCP 7881 · UDP 7882.",
            [
                "•  Нижняя панель — иконки: микрофон, камера, экран, чат, фон, настройки.",
                "•  У микрофона и камеры — меню выбора устройства.",
                "•  Галерея равных плиток или крупный «Спикер».",
                "•  Фон по маске человека; набор пейзажей и кабинетов без внешней службы.",
            ],
            "s_meet_room.jpg",
        ),
        "Конференции": (
            "🎥",
            "Свои комнаты, ритуалы и настройки входа.",
            [
                "•  Ритуалы закреплены и открывают ту же комнату, что церемония.",
                "•  Комнату можно сохранить или открыть на 4 часа.",
                "•  Перед входом — устройства, масштаб, шумоподавление и сетка фонов.",
                "•  В комнате — чат, запись и список участников по кнопке.",
            ],
            "s_conferences.jpg",
        ),
        "Комната ритуала": (
            "🎥",
            "Дэйли, груминг, демо, ретро и PI — в одном месте.",
            [
                "•  «В приложении» или ссылка на Телемост, Dion, Zoom.",
                "•  Таймер и повестка собираются из данных раздела.",
                "•  «Присоединиться» открывает ту же комнату, что в «Конференциях».",
                "•  Запись видна участникам и лежит у текущего спринта.",
            ],
            "s_meet_daily.jpg",
        ),
    }
    for title, (ic, sub, bullets, shot) in updates.items():
        s = next((x for x in prs.slides if room.title_of(x) == title), None)
        if s is None:
            print("missing slide", title)
            continue
        icon, tsh, ssh, bsh, psh = room.parts(s)
        room.set_text(icon, ic)
        room.set_text(tsh, title)
        room.set_text(ssh, sub)
        room.set_paras(bsh, bullets)
        room.set_picture(s, psh, room.SH / shot)
        print("updated", title)

    # Add / refresh «Окно комнаты» slide after Конференции
    title_new = "Окно комнаты"
    s = next((x for x in prs.slides if room.title_of(x) == title_new), None)
    if s is None:
        src = next(x for x in prs.slides if room.title_of(x) == "Конференции")
        pos = next(i for i, x in enumerate(prs.slides) if room.title_of(x) == "Конференции") + 1
        s = room.clone_after(prs, src, pos, "s_meet_settings.jpg")
        print("added", title_new)
    icon, tsh, ssh, bsh, psh = room.parts(s)
    room.set_text(icon, "⚙️")
    room.set_text(tsh, title_new)
    room.set_text(ssh, "Настройки, фон и чат не уезжают с экрана.")
    room.set_paras(bsh, [
        "•  «Настройки» — превью, устройства, шумоподавление и масштаб.",
        "•  Фон выбирается сеткой миниатюр; лицо остаётся кадром камеры.",
        "•  Чат идёт по data-каналу LiveKit, список участников — отдельной кнопкой.",
        "•  «Выйти» справа; запись и ссылка на комнату под рукой.",
    ])
    room.set_picture(s, psh, room.SH / "s_meet_settings.jpg")
    prs.save(str(room.DECK))
    print("pptx saved, slides", len(prs.slides))


def run(cmd: list[str]):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def main():
    capture()
    bump_covers()
    update_pptx()
    run([sys.executable, str(HERE / "refresh_images.py")])
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "gen_xlsx.py")])
    run([sys.executable, str(HERE / "build_video.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])
    # verify covers no longer stuck on old stamp
    for name in [
        "Руководство_пользователя_Планирование_спринта_PRO.docx",
        "Описание_Планирование_спринта_PRO.docx",
        "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
    ]:
        blob = "\n".join(p.text for p in Document(str(ROOT / name)).paragraphs[:10])
        assert ("v" + NEWV) in blob, name
        assert ("v" + OLD_VER) not in blob, f"{name} still has v{OLD_VER}"
        print("verify", name, "ok")
    prs = Presentation(str(room.DECK))
    titles = {room.title_of(s) for s in prs.slides}
    for need in ("Видео внутри приложения", "Конференции", "Окно комнаты", "Комната ритуала"):
        assert need in titles, need
    video = next(s for s in prs.slides if room.title_of(s) == "Видео внутри приложения")
    assert "галерея" in room.blob(video).lower() or "Галерея" in room.blob(video)
    print("done release docs", NEWV, "pptx slides", len(prs.slides))


if __name__ == "__main__":
    main()
