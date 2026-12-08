# -*- coding: utf-8 -*-
"""Generate the complementary documentation kit for «Управление кросс-функциональной командой».

Produces (repo root):
  • Быстрый_старт_Планирование_спринта_PRO.docx
  • Runbook_эксплуатации_Планирование_спринта_PRO.docx
  • Матрица_ролей_и_прав_Планирование_спринта_PRO.docx
  • Импорт_и_экспорт_данных_Планирование_спринта_PRO.docx
  • API_справочник_Планирование_спринта_PRO.docx
  • Сценарий_обучения_Планирование_спринта_PRO.docx  (тренинг + шпаргалка + таймкоды видео)
  • Release_Notes_Планирование_спринта_PRO.docx      (из CHANGELOG в index.html)
  • docs/Шпаргалка_клавиш_и_разделов.md              (краткая шпаргалка)

Also refreshes version stamp to APP_VERSION from frontend/index.html.

Usage: python scripts/deliverables/build_full_kit_docs.py
Deps: python-docx
"""
from __future__ import annotations

import pathlib
import re
from datetime import date

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
VER = re.search(r"const APP_VERSION='([^']+)'", HTML).group(1)
APP_DATE = re.search(r"const APP_DATE='([^']+)'", HTML).group(1)
TODAY = date.today().isoformat()


def _set_run_font(run, size=11, bold=False, color=None):
    run.font.name = "Calibri"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def new_doc(title: str, subtitle: str) -> Document:
    doc = Document()
    sect = doc.sections[0]
    sect.top_margin = sect.bottom_margin = Pt(56)
    sect.left_margin = sect.right_margin = Pt(64)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    p = doc.add_paragraph()
    r = p.add_run(title)
    _set_run_font(r, 22, True, (45, 91, 227))
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    p = doc.add_paragraph()
    r = p.add_run(subtitle)
    _set_run_font(r, 11, False, (90, 107, 130))

    p = doc.add_paragraph()
    r = p.add_run(f"Версия приложения {VER} · дата документа {APP_DATE or TODAY}")
    _set_run_font(r, 10, False, (90, 107, 130))
    doc.add_paragraph()
    return doc


def h(doc, text, level=1):
    p = doc.add_paragraph()
    r = p.add_run(text)
    _set_run_font(r, 16 if level == 1 else 13, True, (14, 20, 28) if level == 1 else (45, 91, 227))
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(4)


def para(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    _set_run_font(r, 11)
    p.paragraph_format.space_after = Pt(4)


def bullets(doc, items):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(it)
        _set_run_font(r, 11)


def table(doc, headers, rows):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    for i, name in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(name)
        _set_run_font(r, 10, True, (255, 255, 255))
        shading = cell._element.get_or_add_tcPr()
        from docx.oxml import OxmlElement

        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "2D5BE3")
        shd.set(qn("w:val"), "clear")
        shading.append(shd)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = t.rows[ri + 1].cells[ci]
            cell.text = ""
            r = cell.paragraphs[0].add_run(str(val))
            _set_run_font(r, 10)
    doc.add_paragraph()


def save(doc: Document, name: str) -> pathlib.Path:
    path = ROOT / name
    doc.save(path)
    print("wrote", path.name, path.stat().st_size, "bytes")
    return path


def parse_changelog():
    m = re.search(r"const CHANGELOG=\[(.*?)\n\];", HTML, re.S)
    if not m:
        return []
    body = m.group(1)
    out = []
    for block in re.finditer(
        r"\{v:'([^']+)',date:'([^']+)',items:\[(.*?)\]\}", body, re.S
    ):
        items = re.findall(r"'((?:\\'|[^'])*)'", block.group(3))
        out.append({"v": block.group(1), "date": block.group(2), "items": items})
    return out


def parse_tour():
    tour = []
    for mm in re.finditer(
        r"\{v:'([^']+)'(?:,shot:'([^']+)')?,h:'([^']*)',p:'((?:\\'|[^'])*)',d:(\d+)\}",
        HTML,
    ):
        tour.append(
            {
                "v": mm.group(1),
                "h": mm.group(3),
                "p": mm.group(4).replace("\\'", "'"),
                "d": int(mm.group(5)),
            }
        )
    return tour


# ---------- documents ----------

def build_quick_start():
    doc = new_doc(
        "Быстрый старт",
        "Первый час и первый спринт в приложении «Управление кросс-функциональной командой»",
    )
    h(doc, "За 5 минут")
    bullets(
        doc,
        [
            "Откройте http://localhost:8080 (после docker compose up --build).",
            "Если включена серверная авторизация — войдите (локальный admin, LDAP или «Войти через Windows» при Kerberos).",
            "Проверка провайдеров: GET /api/auth/providers → local/ldap/kerberos/hybrid.",
            "Иначе выберите роль в меню пользователя: для работы нужен «Редактор» или «Администратор».",
            "Стартовая страница по умолчанию — «Мой день»; при желании смените на «Дашборд» в «Мой профиль».",
            "Пройдите встроенный тур «Обзор» или скачайте видео-обзор в разделе Support.",
        ],
    )
    h(doc, "Первый час — чеклист")
    bullets(
        doc,
        [
            "Команда: проверьте состав и роли участников (раздел «Команда»).",
            "Параметры: дата старта, число спринтов, focus factor, цель проекта.",
            "Бэклог: убедитесь, что есть эпики/истории или создайте проект мастером «＋ → Новый проект».",
            "Приоритизация: RICE или WSJF — отметьте Must/Should на ближайший спринт.",
            "Цель спринта: задайте цель текущего спринта.",
            "Доска / Kanban: разложите задачи текущего спринта по колонкам.",
            "База знаний: создайте пространство проекта и страницу «Обзор» (при необходимости).",
            "Экспорт: сразу сделайте резервную копию JSON (меню пользователя → Данные).",
        ],
    )
    h(doc, "Первый спринт — ритм")
    table(
        doc,
        ["Когда", "Что сделать в приложении"],
        [
            ["Планирование", "Бэклог → оценка → цель спринта → загрузка команды"],
            ["Ежедневно", "«Мой день», Daily, импедименты, доска"],
            ["Середина", "Груминг, риски, зависимости, scope-лог"],
            ["Обзор / демо", "Демо, релиз/вехи, отчёт PPTX"],
            ["Ретро", "Ретроспектива → action items → в бэклог"],
        ],
    )
    h(doc, "Чего не делать в первый день")
    bullets(
        doc,
        [
            "Не нажимайте «Сброс» без экспорта JSON — данные вернутся к демо-набору.",
            "Не работайте под ролью «Просмотр», если нужно сохранять изменения.",
            "Не правьте одновременно одно и то же состояние с двух браузеров без учёта 409 (см. Runbook).",
        ],
    )
    h(doc, "Куда смотреть дальше")
    bullets(
        doc,
        [
            "Полное «Руководство пользователя» и иллюстрированное описание — в Support.",
            "Права ролей — «Матрица ролей и прав».",
            "Данные и Jira — «Импорт и экспорт данных».",
            "Обучение команды — «Сценарий обучения» (60–90 мин).",
        ],
    )
    return save(doc, "Быстрый_старт_Планирование_спринта_PRO.docx")


def build_runbook():
    doc = new_doc(
        "Runbook эксплуатации",
        "Обновление, бэкап, типовые сбои docker/nginx/API и конфликт версий 409",
    )
    h(doc, "Стек")
    para(
        doc,
        "Сервисы docker compose: db (PostgreSQL 16, том pgdata), api (Spring Boot), "
        "analytics (FastAPI), livekit (комнаты ритуалов), web (nginx + SPA). "
        "Внешняя точка входа — http://localhost:8080. Медиа LiveKit: TCP 7881 и UDP 50000–50100. "
        "Записи webm — том recordings. Секрет LIVEKIT_API_SECRET совпадает с livekit/livekit.yaml.",
    )
    h(doc, "Обновление версии")
    bullets(
        doc,
        [
            "git pull (или git fetch && git reset --hard origin/main в Dropbox-клоне).",
            "docker compose up -d --build",
            "Проверить в сайдбаре APP_VERSION и /api/health, /analytics/health через UI/nginx.",
            "Не используйте несуществующий docker-compose.host.yml — в репозитории только docker-compose.yml.",
        ],
    )
    h(doc, "Резервная копия и восстановление")
    bullets(
        doc,
        [
            "Прикладной бэкап: меню пользователя → Данные → «Экспорт в JSON» (полный state).",
            "Восстановление JSON: роль администратора → «Импорт из JSON».",
            "Бэкап БД: docker compose exec -T db pg_dump -U planirovanie planirovanie > backup.sql",
            "Восстановление БД: cat backup.sql | docker compose exec -T db psql -U planirovanie planirovanie "
            "(предварительно остановите api/analytics или работайте на копии тома).",
            "Том Docker: docker volume ls | findstr pgdata — не удаляйте том при обычном down без -v.",
        ],
    )
    h(doc, "Конфликт 409 (version_conflict)")
    para(
        doc,
        "PUT /api/state требует baseVersion. Если другой клиент уже сохранил новую версию, "
        "сервер отвечает 409 и отдаёт свежий state. UI подтягивает данные; повторите правку "
        "на актуальной версии. Не делайте «слепой» повтор PUT со старым baseVersion.",
    )
    h(doc, "Сброс данных")
    para(
        doc,
        "Кнопка «Сброс» (только администратор) возвращает демо-SEED. Перед сбросом — JSON-экспорт. "
        "Сброс необратим на стороне браузера/серверного state.",
    )
    h(doc, "Логи и диагностика")
    bullets(
        doc,
        [
            "docker compose logs -f api | analytics | web | db",
            "Пароль первого admin при AUTH_SEED_DEFAULTS=false печатается в логах api, если APP_ADMIN_PASSWORD не задан.",
            "Индикатор синхронизации в шапке: ошибка сети/401 — проверьте вход и nginx proxy.",
            "Аналитика: ANALYTICS_AUTH_ENABLED=true — те же Bearer-токены, что у Java API.",
        ],
    )
    h(doc, "Доменный вход (LDAP / Kerberos)")
    bullets(
        doc,
        [
            "LDAP: задать LDAP_URL, LDAP_BASE_DN, при необходимости LDAP_DOMAIN / LDAP_USER_DN_PATTERN, "
            "группы LDAP_GROUP_ADMIN|EDITOR|VIEWER, AUTH_LOCAL_USERS=admin-only для жёсткого гибрида.",
            "Kerberos: KERBEROS_SPN + файл KERBEROS_KEYTAB на api-контейнере; опционально KERBEROS_KRB5_CONF.",
            "Проверка: GET /api/auth/providers → ldap/kerberos true; кнопка «Войти через Windows» в UI.",
            "SPNEGO требует доменный ПК / зону intranet и корректный SPN HTTP/hostname.",
        ],
    )
    h(doc, "Типовые поломки")
    table(
        doc,
        ["Симптом", "Что проверить"],
        [
            ["Белый экран / старая версия UI", "Пересборка web, жёсткое обновление браузера, APP_VERSION"],
            ["401 на /api/state", "Войти заново; не протух ли токен"],
            ["403 на запись", "Роль VIEWER — нужны EDITOR/ADMIN"],
            ["LDAP login 401", "LDAP_URL/BASE_DN, UPN/domain, сетевой доступ api→DC, группы"],
            ["SPNEGO 501", "Нет keytab/SPN — kerberos_not_configured"],
            ["SPNEGO 401 negotiate_required", "Браузер не прислал билет; intranet zone / kinit"],
            ["Jira/Slack «не настроена»", "Переменные JIRA_* / SLACK_* в api"],
            ["git pull overwritten", "Сбросить локальные правки: git reset --hard origin/main"],
            ["db unhealthy", "docker compose ps; том; пароль DB_PASSWORD согласован у api/analytics"],
        ],
    )
    return save(doc, "Runbook_эксплуатации_Планирование_спринта_PRO.docx")


def build_roles():
    doc = new_doc(
        "Матрица ролей и прав",
        "Локальные роли UI (PERM) и серверные роли JWT (VIEWER / EDITOR / ADMIN)",
    )
    h(doc, "Роли")
    para(
        doc,
        "В UI: viewer (Просмотр), editor (Редактор), admin (Администратор). "
        "PERM.canEdit = роль ≠ viewer; PERM.canAdmin = роль admin. "
        "На сервере те же уровни: VIEWER / EDITOR / ADMIN (Bearer после /api/auth/login).",
    )
    table(
        doc,
        ["Действие", "Просмотр", "Редактор", "Администратор"],
        [
            ["Чтение разделов, метрик, wiki (чтение)", "Да", "Да", "Да"],
            ["Правка бэклога, досок, wiki, церемоний", "Нет", "Да", "Да"],
            ["Экспорт Excel / PPTX / JSON", "Да*", "Да", "Да"],
            ["Импорт JSON / CSV / Jira sync", "Нет", "Частично**", "Да"],
            ["Сброс к демо-данным", "Нет", "Нет", "Да"],
            ["Параметры проекта (#v_params)", "Нет", "Нет", "Да"],
            ["Управление пользователями /api/auth/users", "Нет", "Нет", "Да"],
            ["Чтение журнала аудита /api/audit", "Нет", "Нет", "Да"],
            ["Запись клиентского аудита /api/audit/client", "Да", "Да", "Да"],
            ["Смена своего пароля / профиля", "Да", "Да", "Да"],
        ],
    )
    para(
        doc,
        "* Экспорт доступен для чтения данных; запись на диск — локально в браузере. "
        "** Импорт CSV и интеграции требуют canEdit; полный импорт JSON и сброс — администратор "
        "(кнопки #imp/#rst скрыты классом body.noadmin).",
    )
    h(doc, "Режимы входа")
    bullets(
        doc,
        [
            "Локальный (без API): роль переключается в меню пользователя (коды admin/editor в параметрах доступа).",
            "Серверный локальный: логин/пароль → opaque Bearer; роль из app_users.",
            "LDAP/AD: тот же логин/пароль, bind к каталогу; JIT-пользователь с auth_provider=LDAP; группы → роль.",
            "Kerberos/SPNEGO: кнопка «Войти через Windows» → /api/auth/negotiate; auth_provider=KERBEROS.",
            "Гибрид: домен для сотрудников + локальный ADMIN (AUTH_LOCAL_USERS=all|admin-only).",
            "Личные настройки (тема, плотность, стартовая страница) остаются доступны viewer.",
        ],
    )
    return save(doc, "Матрица_ролей_и_прав_Планирование_спринта_PRO.docx")


def build_data():
    doc = new_doc(
        "Импорт и экспорт данных",
        "JSON state, Excel, CSV/Jira, интеграции Atlassian и перенос между компьютерами",
    )
    h(doc, "Где живут данные")
    bullets(
        doc,
        [
            "Браузер: localStorage ключ sprintapp.",
            "Сервер: PostgreSQL через документ /api/state (оптимистичная блокировка version).",
            "Резервная копия всегда = экспорт JSON или pg_dump (см. Runbook).",
        ],
    )
    h(doc, "JSON")
    bullets(
        doc,
        [
            "Экспорт: меню пользователя → Данные → «Экспорт в JSON».",
            "Импорт: администратор → «Импорт из JSON» — заменяет состояние.",
            "Перенос на другой ПК: экспорт на исходном → импорт на целевом (под admin).",
        ],
    )
    h(doc, "Excel")
    bullets(
        doc,
        [
            "«Экспорт в Excel» собирает книгу листов из текущего состояния (встроенный exportXlsx).",
            "Образец книги Планирование_спринта_PRO.xlsx лежит в корне репозитория и в Support.",
            "Excel — отчётный/обменный формат; источником правды остаётся JSON/БД.",
        ],
    )
    h(doc, "CSV / Jira в бэклог")
    para(
        doc,
        "Кнопка «Импорт из CSV / Jira» принимает CSV с заголовками. Распознаются синонимы:",
    )
    table(
        doc,
        ["Поле", "Допустимые заголовки"],
        [
            ["title", "title, summary, задача, название, name, tasks"],
            ["id", "id, key, issue key, issuekey, ключ"],
            ["assignee", "assignee, исполнитель, assigned, owner"],
            ["role", "role, роль"],
            ["type", "type, тип, issue type"],
            ["est", "est, story points, оценка, sp, estimate, points"],
            ["status", "status, статус, state"],
            ["sprint", "sprint, спринт, iteration"],
            ["dep", "dep, depends, зависит, depends on, blocks"],
        ],
    )
    para(doc, "Обязателен столбец названия (title/Summary/Задача). Разделитель ; или , определяется автоматически.")
    h(doc, "Синхронизация Jira и Atlassian")
    bullets(
        doc,
        [
            "POST /api/integrations/jira/sync — подтянуть статусы из проекта (нужны JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY).",
            "POST /api/integrations/jira — создать issue.",
            "POST /api/integrations/atlassian/{product} — jira, jsm, confluence, bitbucket, trello, opsgenie, statuspage, bamboo.",
            "GET /api/integrations/status — какие интеграции сконфигурированы.",
            "Slack: SLACK_WEBHOOK_URL или SLACK_BOT_TOKEN + SLACK_CHANNEL.",
        ],
    )
    return save(doc, "Импорт_и_экспорт_данных_Планирование_спринта_PRO.docx")


def build_api():
    doc = new_doc(
        "API-справочник",
        "HTTP API Java (через nginx /api) и Python-аналитика (/analytics) для интеграторов",
    )
    h(doc, "Авторизация")
    bullets(
        doc,
        [
            "POST /api/auth/login {username,password,provider?} → token. provider: auto|local|ldap.",
            "GET /api/auth/providers → {local,ldap,kerberos,hybrid,localUsers,negotiatePath}.",
            "GET|POST /api/auth/negotiate — SPNEGO (WWW-Authenticate: Negotiate); успех → тот же session JSON.",
            "Заголовок Authorization: Bearer <token> на защищённых методах.",
            "Публично: GET /api/health, POST /api/auth/login, GET /api/auth/providers, /api/auth/negotiate, HEAD /api/state.",
            "Чтение (GET): любой аутентифицированный пользователь.",
            "Запись (POST/PUT/DELETE/PATCH): EDITOR или ADMIN.",
            "Исключения: /api/auth/me* — любой вошедший; /api/auth/users** и GET /api/audit — только ADMIN; "
            "POST /api/audit/client — любой вошедший.",
            "Доменные учётки (LDAP/KERBEROS) не меняют локальный пароль (ошибка domain_account).",
        ],
    )
    h(doc, "Состояние приложения")
    table(
        doc,
        ["Метод", "Путь", "Назначение"],
        [
            ["GET", "/api/state", "Документ state + version"],
            ["HEAD", "/api/state", "Проба доступности бэкенда"],
            ["PUT", "/api/state", "Замена state; тело {state, baseVersion}; 409 при конфликте"],
        ],
    )
    h(doc, "Auth и профиль")
    table(
        doc,
        ["Метод", "Путь", "Назначение"],
        [
            ["POST", "/api/auth/login", "Вход"],
            ["POST", "/api/auth/logout", "Выход"],
            ["GET", "/api/auth/me", "Текущий пользователь"],
            ["PUT", "/api/auth/me", "Привязка к участнику команды"],
            ["PUT", "/api/auth/me/password", "Смена пароля"],
            ["GET/POST", "/api/auth/users", "Список / создание (ADMIN)"],
            ["PUT/DELETE", "/api/auth/users/{username}", "Изменение / удаление (ADMIN)"],
        ],
    )
    h(doc, "Комнаты ритуалов")
    table(
        doc,
        ["Метод", "Путь", "Назначение"],
        [
            ["GET", "/api/meetings/token?ritual=", "JWT LiveKit: daily|grooming|demo|retro|pi. VIEWER без публикации"],
            ["POST", "/api/meetings/recordings", "multipart ritual, sprint, file — запись webm (EDITOR)"],
            ["GET", "/api/meetings/recordings/{name}", "Скачать запись (любой вошедший)"],
        ],
    )
    h(doc, "Задачи (пример ресурсного API)")
    table(
        doc,
        ["Метод", "Путь", "Назначение"],
        [
            ["GET", "/api/tasks", "Список задач"],
            ["GET", "/api/tasks/{id}", "Одна задача"],
            ["POST", "/api/tasks", "Создать"],
            ["PUT", "/api/tasks/{id}", "Обновить"],
            ["DELETE", "/api/tasks/{id}", "Удалить"],
        ],
    )
    para(doc, "SPA в основном использует документ /api/state; /api/tasks — образец поэлементного REST.")
    h(doc, "Аудит и интеграции")
    table(
        doc,
        ["Метод", "Путь", "Назначение"],
        [
            ["POST", "/api/audit/client", "Клиентское событие UI"],
            ["GET", "/api/audit?limit=", "Журнал (ADMIN)"],
            ["GET", "/api/integrations/status", "Статус интеграций"],
            ["POST", "/api/integrations/slack", "Сообщение в Slack"],
            ["POST", "/api/integrations/jira", "Создать issue"],
            ["POST", "/api/integrations/jira/sync", "Синхронизация статусов"],
            ["POST", "/api/integrations/atlassian/{product}", "Действие Atlassian-продукта"],
        ],
    )
    h(doc, "Аналитика (Python)")
    table(
        doc,
        ["Метод", "Путь", "Назначение"],
        [
            ["GET", "/analytics/health", "Health (публичный)"],
            ["GET", "/analytics/metrics", "Сводные метрики (Bearer)"],
            ["GET", "/analytics/rice", "RICE"],
            ["GET", "/analytics/burndown", "Burndown"],
            ["GET", "/analytics/dependencies", "Зависимости"],
        ],
    )
    h(doc, "WebSocket доски")
    para(
        doc,
        "Совместное присутствие на доске идёт через WebSocket; авторитетное сохранение холста — "
        "по-прежнему через /api/state. Origins задаются APP_WS_ALLOWED_ORIGINS.",
    )
    return save(doc, "API_справочник_Планирование_спринта_PRO.docx")


def build_training():
    doc = new_doc(
        "Сценарий обучения",
        "Тренинг 60–90 минут, шпаргалка по разделам и таймкоды видео-обзора",
    )
    h(doc, "Цель тренинга")
    para(
        doc,
        "Команда умеет вести спринт в приложении: бэклог → план → доска → метрики → ретро, "
        "знает роли, умеет сделать бэкап JSON и найти документы в Support.",
    )
    h(doc, "Расписание (90 мин)")
    table(
        doc,
        ["Мин", "Блок", "Содержание"],
        [
            ["0–10", "Контекст", "Зачем инструмент; роли Просмотр/Редактор/Админ; вход"],
            ["10–25", "Навигация", "Мой день, дашборд, Ctrl/⌘+K, компактное меню, Support"],
            ["25–45", "Планирование", "Бэклог, RICE/WSJF, цель спринта, загрузка, Гант/иерархия"],
            ["45–60", "Исполнение", "Доска, Kanban, зависимости, риски, «Мой день»"],
            ["60–75", "Знания и отчёты", "Wiki WYSIWYG, Excel/PPTX, JSON-бэкап"],
            ["75–90", "Практика", "Мини-кейс: завести 3 задачи, цель, колонку; Q&A"],
        ],
    )
    h(doc, "Шпаргалка ведущего")
    bullets(
        doc,
        [
            "Демо-данные уже заполнены — удобно для показа метрик.",
            "Для записи включайте роль Редактор; сброс — только после предупреждения.",
            "Видео-обзор (~4.5 мин) можно поставить на 0:00 как тизер или в конце как закрепление.",
        ],
    )
    h(doc, "Шпаргалка по интерфейсу")
    table(
        doc,
        ["Действие", "Где"],
        [
            ["Палитра команд", "Ctrl/⌘+K"],
            ["Сменить роль / войти", "Меню пользователя (аватар)"],
            ["Создать задачу/баг/риск", "Шапка «＋ Создать»"],
            ["Новый проект", "Мастер «Новый проект»"],
            ["Экспорт/импорт", "Меню → Данные"],
            ["Видео и документы", "Справка → Support"],
            ["Личные настройки", "Мой профиль"],
            ["Wiki: пространства/страницы", "База знаний → «+ Пространство» / «+ Страница»"],
            ["Wiki: лента форматирования", "Режим редактирования страницы"],
        ],
    )
    h(doc, "Таймкоды видео-обзора (Обзор_приложения.mp4)")
    tour = parse_tour()
    t = 0
    rows = []
    for i, step in enumerate(tour):
        mm, ss = divmod(int(t / 1000), 60)
        rows.append([f"{mm:02d}:{ss:02d}", step["h"]])
        t += step["d"]
    table(doc, ["Время", "Шаг"], rows)
    para(doc, f"Всего шагов: {len(tour)}. Длительность ≈ {sum(s['d'] for s in tour)/1000:.0f} с.")
    return save(doc, "Сценарий_обучения_Планирование_спринта_PRO.docx")


def build_release_notes():
    doc = new_doc(
        "Release Notes",
        "История изменений для пользователей и администраторов (из CHANGELOG приложения)",
    )
    h(doc, "Как читать")
    para(
        doc,
        "Ниже — выпуски из встроенного CHANGELOG. Актуальная версия совпадает с головой списка. "
        "Полный текст также доступен в UI (блок «История изменений»).",
    )
    for entry in parse_changelog()[:25]:
        h(doc, f"v{entry['v']} · {entry['date']}", level=2)
        bullets(doc, entry["items"] or ["—"])
    return save(doc, "Release_Notes_Планирование_спринта_PRO.docx")


def build_cheatsheet_md():
    tour = parse_tour()
    t = 0
    lines = [
        f"# Шпаргалка — Управление кросс-функциональной командой v{VER}",
        "",
        "## Горячие действия",
        "",
        "| Действие | Где |",
        "|---|---|",
        "| Палитра команд | `Ctrl/⌘+K` |",
        "| Роль / вход | Меню пользователя |",
        "| Доменный Windows-вход | Модалка входа → «Войти через Windows» (`/api/auth/negotiate`) |",
        "| Провайдеры auth | `GET /api/auth/providers` |",
        "| Быстрое создание | Шапка **＋** |",
        "| JSON / Excel / CSV | Меню → Данные |",
        "| Документы | Support |",
        "",
        "## Роли",
        "",
        "- **Просмотр** — только чтение (+ личные настройки).",
        "- **Редактор** — правка данных, интеграции с canEdit.",
        "- **Администратор** — импорт JSON, сброс, параметры, пользователи, аудит.",
        "- Домен: группы LDAP → роль; локальный ADMIN при `AUTH_LOCAL_USERS=admin-only`.",
        "",
        "## Таймкоды видео-обзора",
        "",
        "| Время | Шаг |",
        "|---|---|",
    ]
    for step in tour:
        mm, ss = divmod(int(t / 1000), 60)
        lines.append(f"| {mm:02d}:{ss:02d} | {step['h']} |")
        t += step["d"]
    lines.append("")
    path = ROOT / "docs" / "Шпаргалка_клавиш_и_разделов.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", path.relative_to(ROOT), path.stat().st_size, "bytes")
    return path


def main():
    paths = [
        build_quick_start(),
        build_runbook(),
        build_roles(),
        build_data(),
        build_api(),
        build_training(),
        build_release_notes(),
        build_cheatsheet_md(),
    ]
    print("done", len(paths), "artifacts; APP_VERSION", VER)


if __name__ == "__main__":
    main()
