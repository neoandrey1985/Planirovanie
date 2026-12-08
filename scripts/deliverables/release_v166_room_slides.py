# -*- coding: utf-8 -*-
"""Слайды комнаты ритуала в презентации: макет со снимком, без чужих карточек.

Снимки: build/shots/s_meet_daily.jpg и s_meet_room.jpg (этот же скрипт их снимает).
Идемпотентно. Запуск: python scripts/deliverables/release_v166_room_slides.py
"""
import copy
import pathlib

from playwright.sync_api import sync_playwright
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

ROOT = pathlib.Path(__file__).resolve().parents[2]
DECK = ROOT / "Презентация_приложения.pptx"
SH = ROOT / "build" / "shots"
APP = (ROOT / "frontend" / "index.html").as_uri()

SLIDES = [
    ("🎥", "Комната ритуала", "Дэйли, груминг, демо, ретро и PI — в одном месте.", "s_meet_daily.jpg", [
        "•  «В приложении» или ссылка на Телемост, Dion, Zoom.",
        "•  Таймер и повестка собираются из данных раздела.",
        "•  «Присоединиться» открывает комнату на этом сервере.",
        "•  Запись видна участникам и лежит у текущего спринта.",
    ]),
    ("📹", "Видео внутри приложения", "LiveKit · сигналинг /rtc · TCP 7881 · UDP 7882.", "s_meet_room.jpg", [
        "•  Редактор включает камеру, микрофон и экран.",
        "•  Наблюдатель смотрит и слушает, без публикации.",
        "•  Без камеры вы остаётесь в комнате.",
        "•  На этой машине node_ip — 127.0.0.1; в сети — LAN-адрес.",
    ]),
]
DROP_MARKERS = (
    "Видеопоток идёт у провайдера, в приложение попадает только ссылка.",
    "Провайдер «В приложении» на дэйли, груминге, демо, ретро и PI.",
    "«Присоединиться» больше не обрывается сразу после нажатия.",
)
DAILY_JS = """()=>{setPerm('editor');applyPerms();
 const b=meetBag('daily'); b.provider='В приложении';
 views(); activate('daily'); window.scrollTo(0,0);
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""
ROOM_JS = """()=>{setPerm('editor');applyPerms();
 const b=meetBag('daily'); b.provider='В приложении';
 views(); activate('daily');
 document.getElementById('ml_title').textContent='Дэйли';
 document.getElementById('ml_status').textContent='ritual-daily';
 document.getElementById('ml_rec').hidden=false;
 const grid=document.getElementById('ml_grid'); grid.innerHTML='';
 [['Иванов А.','#1a3348'],['Петрова М.','#243044']].forEach(([name,bg])=>{
   const el=document.createElement('div'); el.className='ml-tile';
   el.innerHTML='<div class="ml-videos" style="min-height:280px;background:'+bg+'"></div><div class="ml-name"></div>';
   el.querySelector('.ml-name').textContent=name; grid.appendChild(el);
 });
 document.getElementById('meetlive').classList.add('open');
 const t=document.getElementById('toast'); if(t) t.classList.remove('show');}"""


def capture():
    SH.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(APP)
        pg.wait_for_function("() => typeof activate === 'function' && typeof meetBag === 'function'")
        pg.evaluate(DAILY_JS)
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(SH / "s_meet_daily.jpg"), type="jpeg", quality=82)
        pg.evaluate(ROOM_JS)
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SH / "s_meet_room.jpg"), type="jpeg", quality=82)
        ctx.close()
        b.close()
    print("shots", SH / "s_meet_daily.jpg", SH / "s_meet_room.jpg")


def texts(s):
    return [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]


def title_of(s):
    t = texts(s)
    wide = [sh for sh in t if sh.top < 900000 and sh.width > 3000000]
    src = wide[0] if wide else (t[0] if t else None)
    return src.text_frame.text.strip().split("\n")[0] if src else ""


def blob(s):
    return "\n".join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame)


def set_text(shape, text):
    tb = shape.text_frame._txBody
    ps = tb.findall(qn("a:p"))
    for p in ps[1:]:
        tb.remove(p)
    runs = ps[0].findall(qn("a:r"))
    for r in runs[1:]:
        ps[0].remove(r)
    runs[0].find(qn("a:t")).text = text


def set_paras(shape, lines):
    tb = shape.text_frame._txBody
    ps = tb.findall(qn("a:p"))
    tpl = copy.deepcopy(ps[0])
    for p in ps:
        tb.remove(p)
    for ln in lines:
        p = copy.deepcopy(tpl)
        runs = p.findall(qn("a:r"))
        for r in runs[1:]:
            p.remove(r)
        runs[0].find(qn("a:t")).text = ln
        tb.append(p)


def parts(s):
    t = texts(s)
    icon = next(sh for sh in s.shapes if sh.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and sh.has_text_frame)
    body = next(sh for sh in t if sh.text_frame.text.strip().startswith("•"))
    rest = [sh for sh in t if sh._element is not icon._element and sh._element is not body._element]
    pic = next(sh for sh in s.shapes if sh.shape_type == MSO_SHAPE_TYPE.PICTURE)
    return icon, rest[0], rest[1], body, pic


def delete_slide(prs, index):
    sld = prs.slides._sldIdLst[index]
    rId = sld.get(qn("r:id"))
    prs.part.drop_rel(rId)
    prs.slides._sldIdLst.remove(sld)


def clone_after(prs, src, pos, shot):
    new = prs.slides.add_slide(src.slide_layout)
    for sh in list(new.shapes):
        sh._element.getparent().remove(sh._element)
    bg = src._element.cSld.find(qn("p:bg"))
    if bg is not None:
        new._element.cSld.insert(0, copy.deepcopy(bg))
    pic = None
    for sh in src.shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            pic = sh
            continue
        new.shapes._spTree.append(copy.deepcopy(sh._element))
    if pic is not None:
        new.shapes.add_picture(str(SH / shot), pic.left, pic.top, pic.width, pic.height)
    lst = prs.slides._sldIdLst
    el = lst[-1]
    lst.remove(el)
    lst.insert(pos, el)
    return new


def set_picture(slide, pic, path):
    blip = pic._element.find(".//" + qn("a:blip"))
    slide.part.related_part(blip.get(qn("r:embed")))._blob = pathlib.Path(path).read_bytes()


def main():
    capture()
    prs = Presentation(str(DECK))
    drop = [i for i, s in enumerate(prs.slides) if any(m in blob(s) for m in DROP_MARKERS)]
    for i in reversed(drop):
        print("drop slide", i + 1, title_of(prs.slides[i]))
        delete_slide(prs, i)
    # Сохранить и открыть заново: иначе новый слайд получает имя удалённой части и файл двоится.
    prs.save(str(DECK))
    prs = Presentation(str(DECK))
    src = next(s for s in prs.slides if title_of(s) == "Демо спринта (Sprint Review)")
    anchor = next(i for i, s in enumerate(prs.slides) if title_of(s) == "Scrum-церемонии: Дэйли и Груминг")
    for k, (ic, title, sub, shot, bullets) in enumerate(SLIDES):
        s = next((x for x in prs.slides if title_of(x) == title), None)
        if s is None:
            s = clone_after(prs, src, anchor + 1 + k, shot)
        icon, tsh, ssh, bsh, psh = parts(s)
        set_text(icon, ic)
        set_text(tsh, title)
        set_text(ssh, sub)
        set_paras(bsh, bullets)
        set_picture(s, psh, SH / shot)
        print("slide", title)
    prs.save(str(DECK))
    print("saved", DECK.name, "slides", len(prs.slides))


if __name__ == "__main__":
    main()
