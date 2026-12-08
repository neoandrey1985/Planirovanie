# -*- coding: utf-8 -*-
"""v1.66.0: штамп версии и абзац о встроенном видеосервере ритуалов."""
import copy
import pathlib

from docx import Document
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

ROOT = pathlib.Path(__file__).resolve().parents[2]
DECK = ROOT / "Презентация_приложения.pptx"
NEWV, OLDV = "1.66.0", "1.65.0"
NOTE = (
    "v1.66.0: свой видеосервер ритуалов. Провайдер «В приложении» открывает комнату на этом сервере "
    "(камера, микрофон, экран). Наблюдатель только смотрит и слушает. Запись видна всем в комнате "
    "и сохраняется у текущего спринта. Для коллег в сети в livekit/livekit.yaml укажите LAN-адрес (node_ip) "
    "и откройте TCP 7881 и UDP 50000–50100."
)
DOCS = [
    "Руководство_пользователя_Планирование_спринта_PRO.docx",
    "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
    "Описание_Планирование_спринта_PRO.docx",
    "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
    "Руководство_администратора_Планирование_спринта_PRO.docx",
]
TITLE = "Видеосервер в приложении"
SUB = "Комната ритуала · LiveKit"
BULLETS = [
    "Провайдер «В приложении» на дэйли, груминге, демо, ретро и PI.",
    "Камера, микрофон и экран у редактора; наблюдатель только смотрит и слушает.",
    "Баннер «Идёт запись» виден всем в комнате, файл webm лежит у спринта.",
    "Сигналинг через nginx /rtc, медиа — TCP 7881 и UDP 50000–50100.",
    "Секрет в livekit.yaml совпадает с LIVEKIT_API_SECRET; для сети — node_ip хоста.",
]


def bump_text(s: str) -> str:
    if not s or ("v" + OLDV + ":") in s:
        return s
    return s.replace(OLDV, NEWV).replace("v" + OLDV, "v" + NEWV)


def patch(path: pathlib.Path):
    if not path.exists():
        print("skip missing", path.name)
        return
    doc = Document(str(path))
    changed = 0
    for p in doc.paragraphs:
        for r in p.runs:
            nt = bump_text(r.text)
            if nt != r.text:
                r.text = nt
                changed += 1
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        nt = bump_text(r.text)
                        if nt != r.text:
                            r.text = nt
                            changed += 1
    body = "\n".join(x.text for x in doc.paragraphs[:16])
    if NOTE not in body and doc.paragraphs:
        p0 = doc.paragraphs[min(3, len(doc.paragraphs) - 1)]
        new_p = p0.insert_paragraph_before(NOTE)
        for r in new_p.runs:
            r.bold = True
        changed += 1
    doc.save(str(path))
    print("patched", path.name, "edits~", changed)


def set_shape_text(slide, idx, text):
    shapes = [s for s in slide.shapes if s.has_text_frame]
    if idx < len(shapes):
        tf = shapes[idx].text_frame
        if tf.paragraphs and tf.paragraphs[0].runs:
            tf.paragraphs[0].runs[0].text = text
            for r in tf.paragraphs[0].runs[1:]:
                r.text = ""
        elif tf.paragraphs:
            tf.paragraphs[0].text = text


def ensure_slide(prs):
    if any(TITLE in (shp.text_frame.text if shp.has_text_frame else "")
           for s in prs.slides for shp in s.shapes):
        print("pptx: slide already present")
        return
    src = prs.slides[min(2, len(prs.slides) - 1)]
    blank = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank)
    for shp in src.shapes:
        el = copy.deepcopy(shp.element)
        slide.shapes._spTree.insert_element_before(el, "p:extLst")
    shapes = [s for s in slide.shapes if s.has_text_frame]
    if shapes:
        set_shape_text(slide, 0, TITLE)
    if len(shapes) > 1:
        set_shape_text(slide, 1, SUB + "\n" + "\n".join("•  " + b for b in BULLETS))
    else:
        box = slide.shapes.add_textbox(Inches(0.6), Inches(1.8), Inches(12), Inches(4.5))
        tf = box.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        p.text = SUB
        p.font.size = Pt(18)
        p.font.color.rgb = RGBColor(45, 91, 227)
        for b in BULLETS:
            p = tf.add_paragraph()
            p.text = "•  " + b
            p.font.size = Pt(16)
    print("pptx: added", TITLE)


def bump_pptx_text(prs):
    n = 0
    for slide in prs.slides:
        for shp in slide.shapes:
            if not shp.has_text_frame:
                continue
            for p in shp.text_frame.paragraphs:
                for r in p.runs:
                    nt = bump_text(r.text)
                    if nt != r.text:
                        r.text = nt
                        n += 1
    print("pptx version stamps", n)


def main():
    for name in DOCS:
        patch(ROOT / name)
    if DECK.exists():
        prs = Presentation(str(DECK))
        bump_pptx_text(prs)
        ensure_slide(prs)
        prs.save(str(DECK))
        print("saved", DECK.name)
    else:
        print("skip missing deck")


if __name__ == "__main__":
    main()
