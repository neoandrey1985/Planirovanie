# -*- coding: utf-8 -*-
"""Исправить хвост презентации: слайды после «Итог» (72–77) сломаны.

Диагноз:
- 72–74, 76–77: клон обзорного макета («Единая среда…» + 6 карточек) поверх заголовка фичи.
- 75: доменная auth + чужой блок «Спринты считаются автоматически».
- Все шесть стоят ПОСЛЕ «Итог» — лишние в конце колоды.
- «Вход без 502» / Flyway — операционный hotfix, не слайд продукта.

План:
1. Удалить все слайды после «Итог».
2. Дополнить Kanban (21) и Портфель (65) фактами из битых слайдов.
3. Вставить нормальные feature-слайды (wiki, доменный вход, практики) ПЕРЕД «Итог».
4. sync frontend/docs.

Запуск: python scripts/deliverables/fix_pptx_tail_slides.py
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

from playwright.sync_api import sync_playwright
from pptx import Presentation

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_v166_room_slides as room  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
DECK = ROOT / "Презентация_приложения.pptx"
SH = ROOT / "build" / "shots"
APP = (ROOT / "frontend" / "index.html").as_uri()

# Detect broken tail: overview marketing copy leaked into feature slides.
BROKEN_MARKERS = (
    "Единая среда для планирования по двухнедельным спринтам",
    "Спринты считаются автоматически.",
    "Вход без 502",
    "Flyway · одна версия — один скрипт",
)

NEW_SLIDES = [
    (
        "📖",
        "База знаний (wiki)",
        "Пространства, дерево, версии и live-блоки.",
        "s_wiki.jpg",
        [
            "•  Spaces → дерево Markdown-страниц.",
            "•  Версии, связи с бэклогом.",
            "•  Live-блоки sprint-kpis / risks / portfolio.",
            "•  WYSIWYG-редактор и исходник Markdown.",
        ],
        "Интеграции со всеми продуктами Atlassian",  # insert after
    ),
    (
        "🔐",
        "Доменная аутентификация",
        "LDAP · Kerberos/SPNEGO · гибрид с локальным admin.",
        "s_auth.jpg",
        [
            "•  LDAP/AD: логин формы → каталог, JIT-пользователь.",
            "•  Kerberos: «Войти через Windows» (SPNEGO).",
            "•  Гибрид: локальный ADMIN для аварийного входа.",
            "•  Группы AD → VIEWER / EDITOR / ADMIN.",
        ],
        "Роли и доступ (серверная авторизация)",
    ),
    (
        "🧭",
        "Практики планирования",
        "Ревью · PI · Kanban · SLE · ворота · прослеживаемость.",
        "s_pm_practices.jpg",
        [
            "•  Итог спринт-ревью: решение и принятые задачи.",
            "•  Цели PI, confidence vote; риски — ROAM.",
            "•  Класс обслуживания и политика колонки Kanban.",
            "•  SLE в аналитике; ворота этапа и матрица трассировки.",
        ],
        "Программная доска (PI Planning)",
    ),
]


def capture():
    SH.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(APP)
        pg.wait_for_function("() => typeof activate === 'function'")

        def shot(js: str, name: str):
            pg.evaluate(js)
            pg.wait_for_timeout(450)
            pg.screenshot(path=str(SH / name), type="jpeg", quality=82)
            print("shot", name)

        shot(
            """()=>{setPerm('editor');applyPerms();views();activate('kanban');
              const t=document.getElementById('toast'); if(t) t.classList.remove('show');
              window.scrollTo(0,0);}""",
            "s_kanban.jpg",
        )
        shot(
            """()=>{setPerm('editor');applyPerms();views();activate('portfolio');
              const t=document.getElementById('toast'); if(t) t.classList.remove('show');
              window.scrollTo(0,0);}""",
            "s_portfolio.jpg",
        )
        shot(
            """()=>{setPerm('editor');applyPerms();views();activate('wiki');
              const t=document.getElementById('toast'); if(t) t.classList.remove('show');
              window.scrollTo(0,0);}""",
            "s_wiki.jpg",
        )
        shot(
            """()=>{setPerm('editor');applyPerms();views();activate('analytics');
              const t=document.getElementById('toast'); if(t) t.classList.remove('show');
              window.scrollTo(0,0);}""",
            "s_pm_practices.jpg",
        )
        # Login modal with domain button visible (forced)
        shot(
            """()=>{
              const box=document.getElementById('loginmodal');
              if(box) box.classList.add('open');
              const btn=document.getElementById('lg_spnego');
              if(btn) btn.style.display='';
              const note=document.getElementById('lg_note');
              if(note) note.textContent='Гибридный вход: домен (LDAP) / Windows (Kerberos). Локальный admin — аварийный вход.';
              const t=document.getElementById('toast'); if(t) t.classList.remove('show');
            }""",
            "s_auth.jpg",
        )
        ctx.close()
        b.close()


def drop_after_summary(prs: Presentation) -> int:
    """Remove only the broken tail after «Итог» (never touch overview slides)."""
    titles = [room.title_of(s) for s in prs.slides]
    try:
        ito = next(i for i, t in enumerate(titles) if t == "Итог")
    except StopIteration:
        raise SystemExit("slide «Итог» not found")
    removed = 0
    for i in range(len(prs.slides) - 1, ito, -1):
        print("drop", i + 1, room.title_of(prs.slides[i])[:60])
        room.delete_slide(prs, i)
        removed += 1
    return removed


def enrich_existing(prs: Presentation):
    # Kanban slide: mention column reorder
    s = next(x for x in prs.slides if room.title_of(x) == "Kanban-доски по направлениям")
    icon, tsh, ssh, bsh, psh = room.parts(s)
    room.set_text(ssh, "Ролевые доски, релизная и порядок колонок.")
    room.set_paras(
        bsh,
        [
            "•  Вкладки досок по ролям + «Все задачи» и «Релизная доска».",
            "•  Перетаскивание карточки меняет статус; синхронно с Бэклогом и Гантом.",
            "•  Администратор создаёт доски и колонки; порядок колонок — за ⠿.",
            "•  Порядок сохраняется в настройках доски после перезагрузки.",
        ],
    )
    if (SH / "s_kanban.jpg").exists():
        room.set_picture(s, psh, SH / "s_kanban.jpg")
    print("enriched Kanban")

    s = next(x for x in prs.slides if room.title_of(x) == "Портфель проектов")
    # Compact card layout (not bullet feature layout) — update subtitle + body shapes.
    shapes = [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
    # icon, title, subtitle, body
    if len(shapes) >= 4:
        room.set_text(shapes[2], "PMO-обзор и история инициатив.")
        room.set_text(
            shapes[3],
            "Несколько проектов: RAG, health, velocity, бюджет.\n"
            "Снимок текущего проекта и здоровье портфеля.\n"
            "История из экспорта Claude.ai: гайд, Sprint PRO, прототип SPA.",
        )
    pic = next(sh for sh in s.shapes if sh.shape_type == room.MSO_SHAPE_TYPE.PICTURE)
    if (SH / "s_portfolio.jpg").exists():
        room.set_picture(s, pic, SH / "s_portfolio.jpg")
    print("enriched Portfolio")


def insert_new(prs: Presentation):
    src = next(x for x in prs.slides if room.title_of(x) == "Kanban-доски по направлениям")
    for ic, title, sub, shot, bullets, after in NEW_SLIDES:
        existing = next((x for x in prs.slides if room.title_of(x) == title), None)
        if existing is not None:
            icon, tsh, ssh, bsh, psh = room.parts(existing)
            room.set_text(icon, ic)
            room.set_text(tsh, title)
            room.set_text(ssh, sub)
            room.set_paras(bsh, bullets)
            room.set_picture(existing, psh, SH / shot)
            print("updated existing", title)
            continue
        pos = next(i for i, x in enumerate(prs.slides) if room.title_of(x) == after) + 1
        s = room.clone_after(prs, src, pos, shot)
        icon, tsh, ssh, bsh, psh = room.parts(s)
        room.set_text(icon, ic)
        room.set_text(tsh, title)
        room.set_text(ssh, sub)
        room.set_paras(bsh, bullets)
        room.set_picture(s, psh, SH / shot)
        print("added", title, "at", pos + 1)


def verify(prs: Presentation):
    titles = [room.title_of(s) for s in prs.slides]
    assert titles[-1] == "Итог", f"last={titles[-1]!r}"
    assert "Что это" in titles and "Дорожная карта" in titles
    for need in ("База знаний (wiki)", "Доменная аутентификация", "Практики планирования"):
        assert need in titles, need
    # no product slides after summary; no ops hotfix slide
    ito = titles.index("Итог")
    assert ito == len(titles) - 1
    for i, s in enumerate(prs.slides):
        b = room.blob(s)
        assert "Вход без 502" not in b, f"ops slide left at {i+1}"
        # broken hybrid: feature title + overview card grid
        if "Единая среда для планирования по двухнедельным спринтам" in b:
            t = room.title_of(s)
            assert t in ("Что это", "Дорожная карта", "Кросс-функциональная команда", "Управление кросс-функциональной командой"), t
    print("ok slides", len(prs.slides), "last=", titles[-1])


def main():
    capture()
    prs = Presentation(str(DECK))
    n = drop_after_summary(prs)
    prs.save(str(DECK))
    # reopen after deletes (same as room_slides)
    prs = Presentation(str(DECK))
    enrich_existing(prs)
    insert_new(prs)
    prs.save(str(DECK))
    prs = Presentation(str(DECK))
    verify(prs)
    subprocess.check_call([sys.executable, str(HERE / "sync_served_docs.py")], cwd=str(ROOT))
    print("removed", n, "broken tail slides; deck ready")


if __name__ == "__main__":
    main()
