-- v1.59: project wiki — spaces + pages (tree, versions/history JSON, links JSON)

CREATE TABLE IF NOT EXISTS wiki_spaces (
    pk BIGSERIAL PRIMARY KEY,
    ws_id TEXT,
    name TEXT,
    kind TEXT,
    home_page_id TEXT,
    owner TEXT,
    visibility TEXT,
    ord INTEGER
);

CREATE TABLE IF NOT EXISTS wiki_pages (
    pk BIGSERIAL PRIMARY KEY,
    wp_id TEXT,
    space_id TEXT,
    parent_id TEXT,
    title TEXT,
    slug TEXT,
    body TEXT,
    status TEXT,
    labels TEXT,
    links TEXT,
    history TEXT,
    author TEXT,
    updated_by TEXT,
    updated_at TEXT,
    ord INTEGER
);
