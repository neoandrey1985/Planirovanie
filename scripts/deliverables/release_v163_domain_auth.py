# -*- coding: utf-8 -*-
"""v1.63.0: stamp existing narrative docs with domain-auth release note + version bump."""
import pathlib
import re
from docx import Document

ROOT = pathlib.Path(__file__).resolve().parents[2]
NEWV, OLDV = "1.63.0", "1.62.1"
NOTE = (
    "v1.63.0: доменная аутентификация — LDAP/AD bind, Kerberos/SPNEGO (Integrated Windows Auth) "
    "и гибрид с локальным администратором; см. Runbook, матрицу ролей и API-справочник."
)

DOCS = [
    "Руководство_пользователя_Планирование_спринта_PRO.docx",
    "Иллюстрированное_описание_Планирование_спринта_PRO.docx",
    "Описание_Планирование_спринта_PRO.docx",
    "Инструкция_по_развёртыванию_Планирование_спринта_PRO.docx",
    "Руководство_администратора_Планирование_спринта_PRO.docx",
]


def bump_text(s: str) -> str:
    if not s:
        return s
    s2 = s.replace(OLDV, NEWV).replace("v" + OLDV, "v" + NEWV)
    s2 = re.sub(r"v?1\.62\.0", "v" + NEWV if s2.startswith("v") or "v1." in s else NEWV, s2)
    return s2


def patch(path: pathlib.Path):
    if not path.exists():
        print("skip missing", path.name)
        return
    doc = Document(str(path))
    changed = 0
    for p in doc.paragraphs:
        t = p.text
        nt = bump_text(t)
        if nt != t:
            for r in p.runs:
                r.text = bump_text(r.text)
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
    # prepend release note as first body paragraph after title-ish block
    if doc.paragraphs:
        # insert near top
        p0 = doc.paragraphs[min(3, len(doc.paragraphs) - 1)]
        if NOTE not in "\n".join(x.text for x in doc.paragraphs[:12]):
            new_p = p0.insert_paragraph_before(NOTE)
            for r in new_p.runs:
                r.bold = True
            changed += 1
    doc.save(str(path))
    print("patched", path.name, "edits~", changed)


def main():
    for name in DOCS:
        patch(ROOT / name)
    # pptx version strings — light touch via zip would be heavier; leave to full slide regen if needed
    print("done domain-auth doc stamp", NEWV)


if __name__ == "__main__":
    main()
