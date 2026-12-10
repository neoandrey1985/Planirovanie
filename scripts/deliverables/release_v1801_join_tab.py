# -*- coding: utf-8 -*-
"""v1.80.1: join opens a real new browser tab (?meet= + window.open).

Запуск: python3 scripts/deliverables/release_v1801_join_tab.py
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
NEWV, NEWD = "1.80.1", "10.12.2026"
NOTE = (
    "v1.80.1: «Присоединиться» открывает комнату в отдельной вкладке браузера "
    "(ссылка ?meet=… + window.open; без оверлея в текущей вкладке)."
)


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
            nt = t.replace("PRO · v1.80.0", "PRO · v" + NEWV)
            nt = re.sub(r"\bv1\.80\.0\s*·\s*\d{2}\.\d{2}\.\d{4}", "v" + NEWV + " · " + NEWD, nt)
            if nt != t:
                r.text = nt
                changed += 1
    doc.save(str(path))
    return changed


def patch_pptx():
    prs = Presentation(str(room.DECK))
    for s in prs.slides:
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if "v1.80.0" in (r.text or ""):
                        r.text = r.text.replace("v1.80.0", "v" + NEWV)
    prs.save(str(room.DECK))
    print("pptx ok")


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def main():
    for name in [
        "Руководство_пользователя_Планирование_спринта_PRO.docx",
        "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
        "Описание_Планирование_спринта_PRO.docx",
        "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
        "Руководство_администратора_Планирование_спринта_PRO.docx",
    ]:
        print("docx", name, stamp_docx(ROOT / name))
    patch_pptx()
    run([sys.executable, str(HERE / "build_full_kit_docs.py")])
    run([sys.executable, str(HERE / "build_test_docs.py")])
    run([sys.executable, str(HERE / "build_architecture_doc.py")])
    run([sys.executable, str(HERE / "sync_served_docs.py")])
    blob = "\n".join(p.text for p in Document(str(ROOT / "Описание_Планирование_спринта_PRO.docx")).paragraphs[:12])
    assert "v1.80.1" in blob
    print("done", NEWV)


if __name__ == "__main__":
    main()
