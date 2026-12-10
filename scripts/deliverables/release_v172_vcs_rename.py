# -*- coding: utf-8 -*-
"""v1.72.0: «Ритуалы» → «ВКС» в конференциях, презентации и narrative-доках.

Не трогает «шаблоны ритуалов» на доске (это facilitation-шаблоны, не видеосвязь).
API query `ritual=` оставляем как есть (технический ключ).

Запуск: python scripts/deliverables/release_v172_vcs_rename.py
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

from docx import Document
from pptx import Presentation

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_v166_room_slides as room  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
NEWV, NEWD = "1.72.0", "10.12.2026"
NOTE = (
    "v1.72.0: в «Конференциях» группа закреплённых комнат дэйли/груминга/демо/ретро/PI "
    "называется «ВКС» (раньше — «Ритуалы»). Подписи карточек и тексты про комнаты встреч "
    "приведены к тому же термину. Шаблоны доски по-прежнему — «шаблоны ритуалов»."
)

# Longer phrases first.
REPLACEMENTS = [
    ("Комнаты ритуалов", "Комнаты ВКС"),
    ("комнаты ритуалов", "комнаты ВКС"),
    ("видеосервер ритуалов", "видеосервер ВКС"),
    ("видеосервере ритуалов", "видеосервере ВКС"),
    ("Конференции ритуалов", "Конференции ВКС"),
    ("конференциях ритуалов", "конференциях ВКС"),
    ("Конференция ритуала", "Конференция ВКС"),
    ("комната ритуала", "комната ВКС"),
    ("Комната ритуала", "Комната ВКС"),
    ("комнату ритуала", "комнату ВКС"),
    ("странице ритуала", "странице церемонии"),
    ("записей ритуала", "записей церемонии"),
    ("ссылка на ритуал", "ссылка на ВКС"),
    ("ссылку на ритуал", "ссылку на ВКС"),
    ("время ритуала", "время ВКС"),
    ("таймер ритуала", "таймер ВКС"),
    ("Таймер ритуала", "Таймер ВКС"),
    ("закреплёнными ритуалами", "закреплёнными ВКС"),
    ("закреплены ритуалы", "закреплены ВКС"),
    ("Ритуалы закреплены", "ВКС закреплены"),
    ("ритуалы закреплены", "ВКС закреплены"),
    ("рядом с ритуалами", "рядом с ВКС"),
    ("Ритуал ·", "ВКС ·"),
    ("«Ритуалы»", "«ВКС»"),
    ("«Ритуал»", "«ВКС»"),
]

SKIP_MARKERS = (
    "шаблон",  # шаблоны ритуалов на доске
)


def rewrite(text: str) -> str:
    if not text:
        return text
    low = text.lower()
    if "шаблон" in low and "ритуал" in low:
        # Keep board-template wording; still allow unrelated meet phrases if both appear.
        # Prefer leave whole paragraph if it's primarily about board templates.
        if "шаблон" in low.split("ритуал")[0][-40:] or "шаблоны ритуалов" in low:
            return text
    out = text
    for a, b in REPLACEMENTS:
        out = out.replace(a, b)
    # leftover plural/singular for meet context (avoid board)
    if "шаблон" not in out.lower():
        out = re.sub(r"\bРитуалы\b", "ВКС", out)
        out = re.sub(r"\bритуалы\b", "ВКС", out)
        out = re.sub(r"\bРитуал\b", "ВКС", out)
        out = re.sub(r"\bритуал\b", "ВКС", out)
        out = re.sub(r"\bритуалов\b", "ВКС", out)
        out = re.sub(r"\bритуала\b", "ВКС", out)
        out = re.sub(r"\bритуалами\b", "ВКС", out)
    return out


def patch_docx(path: pathlib.Path) -> int:
    doc = Document(str(path))
    changed = 0

    def touch_runs(paragraphs):
        nonlocal changed
        for p in paragraphs:
            for r in p.runs:
                nt = rewrite(r.text)
                if nt != r.text:
                    r.text = nt
                    changed += 1

    touch_runs(doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                touch_runs(cell.paragraphs)

    # cover stamp + note
    blob = "\n".join(p.text for p in doc.paragraphs[:16])
    if NOTE not in blob and doc.paragraphs:
        # insert after title block
        idx = min(3, len(doc.paragraphs) - 1)
        new_p = doc.paragraphs[idx].insert_paragraph_before(NOTE)
        for r in new_p.runs:
            r.bold = True
        changed += 1
    # bump cover stamp only (not historical changelog lines like «v1.71.0: …»)
    for p in doc.paragraphs[:12]:
        for r in p.runs:
            t = r.text
            nt = t
            if "PRO · v1.71.0" in t:
                nt = t.replace("PRO · v1.71.0", "PRO · v" + NEWV)
            elif re.fullmatch(r"v?1\.71\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", (t or "").strip()):
                nt = "v" + NEWV + " · " + NEWD
            if nt != t:
                r.text = nt
                changed += 1
    doc.save(str(path))
    return changed


def patch_pptx():
    prs = Presentation(str(room.DECK))
    # Rename slide title Комната ритуала → Комната ВКС
    for s in prs.slides:
        t = room.title_of(s)
        b = room.blob(s)
        if t == "Комната ритуала" or "Комната ритуала" in b:
            try:
                icon, tsh, ssh, bsh, psh = room.parts(s)
            except Exception:
                # compact layouts
                shapes = [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
                for sh in shapes:
                    room.set_text(sh, rewrite(sh.text_frame.text))
                print("rewrote compact", t)
                continue
            room.set_text(tsh, "Комната ВКС")
            room.set_text(ssh, "Дэйли, груминг, демо, ретро и PI — в одном месте.")
            room.set_paras(
                bsh,
                [
                    "•  «В приложении» или ссылка на Телемост, Dion, Zoom.",
                    "•  Таймер и повестка собираются из данных раздела.",
                    "•  «Присоединиться» открывает ту же комнату, что в «Конференциях».",
                    "•  Запись видна участникам и лежит у текущего спринта.",
                ],
            )
            print("slide Комната ВКС")
        elif t == "Конференции":
            icon, tsh, ssh, bsh, psh = room.parts(s)
            room.set_text(ssh, "Свои комнаты, ВКС и настройки входа.")
            room.set_paras(
                bsh,
                [
                    "•  ВКС закреплены и открывают ту же комнату, что церемония.",
                    "•  Комнату можно сохранить или открыть на 4 часа.",
                    "•  Перед входом — устройства, масштаб, шумоподавление и сетка фонов.",
                    "•  В комнате — чат, запись и список участников по кнопке.",
                ],
            )
            print("slide Конференции")
        elif t == "Видео внутри приложения":
            # no ritual word expected; leave
            pass
        else:
            # generic text rewrite on any leftover
            if "ритуал" in b.lower():
                for sh in s.shapes:
                    if sh.has_text_frame and "ритуал" in sh.text_frame.text.lower():
                        if "шаблон" in sh.text_frame.text.lower():
                            continue
                        # multi-para bodies
                        tf = sh.text_frame
                        full = tf.text
                        nf = rewrite(full)
                        if nf != full and "\n" in full:
                            room.set_paras(sh, [ln for ln in nf.split("\n") if ln.strip() or ln == ""])
                        elif nf != full:
                            room.set_text(sh, nf)
                        print("rewrote", t, "shape")
    prs.save(str(room.DECK))
    titles = [room.title_of(s) for s in prs.slides]
    assert "Комната ВКС" in titles
    assert "Комната ритуала" not in titles
    print("pptx slides", len(prs.slides))


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def main():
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
    # keep future meet-doc scripts consistent
    for rel in [
        "scripts/deliverables/release_v171_meet_docs.py",
        "scripts/deliverables/release_v166_room_slides.py",
        "scripts/deliverables/release_v167_conferences.py",
        "scripts/deliverables/build_video.py",
    ]:
        p = ROOT / rel
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8")
        nt = rewrite(t)
        # board slides file should keep шаблоны ритуалов — rewrite() already skips those paragraphs when both present;
        # but file-level rewrite of release_board is not in list. For room_slides title string:
        if "release_v166_room_slides" in rel:
            nt = t.replace("Комната ритуала", "Комната ВКС").replace("комнаты ритуала", "комнаты ВКС").replace(
                "Слайды комнаты ритуала", "Слайды комнаты ВКС"
            )
        if "release_v171_meet_docs" in rel:
            nt = (
                t.replace("Свои комнаты, ритуалы и настройки входа.", "Свои комнаты, ВКС и настройки входа.")
                .replace("•  Ритуалы закреплены и открывают ту же комнату, что церемония.", "•  ВКС закреплены и открывают ту же комнату, что церемония.")
                .replace('"Комната ритуала"', '"Комната ВКС"')
                .replace("Комната ритуала", "Комната ВКС")
            )
        if "release_v167_conferences" in rel:
            nt = (
                t.replace("Ритуалы закреплены", "ВКС закреплены")
                .replace("рядом с ритуалами", "рядом с ВКС")
                .replace("•  Ритуалы закреплены и открывают ту же комнату.", "•  ВКС закреплены и открывают ту же комнату.")
            )
        if "build_video" in rel:
            nt = t.replace("комната ритуала", "комната ВКС")
        if nt != t:
            p.write_text(nt, encoding="utf-8")
            print("script", rel)
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "gen_xlsx.py")])
    run([sys.executable, str(HERE / "build_video.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])
    # verify
    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:8])
    assert "v1.72.0" in blob and "ВКС" in blob
    prs = Presentation(str(room.DECK))
    assert room.title_of(prs.slides[-1]) == "Итог"
    print("done", NEWV)


if __name__ == "__main__":
    main()
