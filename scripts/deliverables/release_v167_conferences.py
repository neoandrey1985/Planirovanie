# -*- coding: utf-8 -*-
"""v1.67.0: штамп документов и слайд раздела «Конференции»."""
import pathlib
import runpy
import sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_v166_room_slides as room  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = (ROOT / "frontend" / "index.html").as_uri()
SHOT = "s_conferences.jpg"


def stamp():
    ns = runpy.run_path(str(HERE / "release_v166_video.py"))
    g = ns["main"].__globals__
    g["NEWV"] = "1.67.0"
    g["OLDV"] = "1.66.2"
    g["NOTE"] = (
        "v1.67.0: раздел «Конференции». Ритуалы закреплены, свои комнаты можно сохранить или открыть на 4 часа. "
        "Карточка комнаты в церемониях остаётся. Перед входом — камера и микрофон. "
        "В комнате видно, включены ли они и идёт ли запись."
    )
    g["TITLE"] = "Конференции"
    ns["main"]()


def capture():
    room.SH.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(APP)
        pg.wait_for_function("() => typeof activate === 'function'")
        pg.evaluate("""()=>{setPerm('editor');applyPerms();
          ST.rooms=[{id:'cdemo01',title:'С заказчиком',mode:'saved',host:'admin',sprint:3,allowRec:true,recShare:true,wait:false,exp:0,rec:[]}];
          views();activate('conferences');window.scrollTo(0,0);}""")
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(room.SH / SHOT), type="jpeg", quality=82)
        ctx.close()
        b.close()


def slide():
    from pptx import Presentation
    prs = Presentation(str(room.DECK))
    if any(room.title_of(s) == "Конференции" for s in prs.slides):
        print("pptx: slide already present")
        prs.save(str(room.DECK))
        return
    src = next(s for s in prs.slides if room.title_of(s) == "Видео внутри приложения")
    pos = next(i for i, s in enumerate(prs.slides) if room.title_of(s) == "Видео внутри приложения") + 1
    s = room.clone_after(prs, src, pos, SHOT)
    icon, tsh, ssh, bsh, psh = room.parts(s)
    room.set_text(icon, "🎥")
    room.set_text(tsh, "Конференции")
    room.set_text(ssh, "Свои комнаты рядом с ритуалами.")
    room.set_paras(bsh, [
        "•  Ритуалы закреплены и открывают ту же комнату.",
        "•  Комнату можно сохранить или начать на 4 часа.",
        "•  Перед входом — камера, микрофон и зеркало.",
        "•  В комнате видно устройства, речь и запись.",
    ])
    room.set_picture(s, psh, room.SH / SHOT)
    prs.save(str(room.DECK))
    print("pptx: added Конференции")


if __name__ == "__main__":
    stamp()
    capture()
    slide()
