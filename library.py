"""library.py - every member's shelf of documents. Lumi searches ALL of them, and every
answer can point to the exact document, page and passage it used.

* The TEXT pieces of a document stay until the member deletes it (or uploads too many:
  we keep the newest MAX_DOCS).
* The original PDF is kept KEEP_DAYS days (7), so "Open page" can show the real page.
  After that only the text stays (the same rule as before: old uploads go after 7 days)."""
import os
import re

MAX_DOCS = int(os.getenv("MAX_DOCS") or 5)           # how many documents Lumi reads at once

TABLES = """
CREATE TABLE IF NOT EXISTS documents (
    id bigserial PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    name text NOT NULL,
    kind text NOT NULL DEFAULT '',
    pieces jsonb NOT NULL,
    data bytea,
    created timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS documents_user ON documents (user_id, created);
INSERT INTO documents (user_id, name, kind, pieces)
    SELECT c.user_id, 'My earlier course', 'old', c.pieces FROM courses c
    WHERE NOT EXISTS (SELECT 1 FROM documents d WHERE d.user_id = c.user_id);
DELETE FROM courses c WHERE EXISTS (SELECT 1 FROM documents d WHERE d.user_id = c.user_id)
"""


def kind_of(name):
    return name.rsplit(".", 1)[-1].lower()[:10] if "." in name else ""


def pdf_page(where):
    """'page 7' -> 7 (only real PDF pages can be opened at a page)."""
    found = re.fullmatch(r"page (\d+)", where or "")
    return int(found.group(1)) if found else None


def save(user_id, name, data, pieces):
    """Put a document on the shelf. Same name again = it replaces the old copy.
    Gives back the new document number."""
    import db
    from psycopg.types.json import Jsonb
    kind = kind_of(name)
    keep = data if kind == "pdf" else None             # only PDFs can open at a page
    with db.pool.connection() as line:
        line.execute("DELETE FROM documents WHERE user_id = %s AND name = %s", (user_id, name))
        new = line.execute("INSERT INTO documents (user_id, name, kind, pieces, data) "
                           "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                           (user_id, name[:200], kind, Jsonb(pieces), keep)).fetchone()["id"]
        line.execute("""DELETE FROM documents WHERE user_id = %s AND id NOT IN (
                        SELECT id FROM documents WHERE user_id = %s
                        ORDER BY created DESC, id DESC LIMIT %s)""", (user_id, user_id, MAX_DOCS))
    return new


def shelf(user_id):
    """The member's documents, newest first (without the big parts)."""
    import db
    return db.many("""SELECT id, name, kind, created, jsonb_array_length(pieces) AS pieces,
                      data IS NOT NULL AS can_open FROM documents WHERE user_id = %s
                      ORDER BY created DESC, id DESC""", user_id)


def pieces_for(user_id):
    """All the pieces of all the member's documents. Every piece knows its document.
    Gives (pieces, key). The key changes when the shelf changes (for the search cache)."""
    import db
    rows = db.many("SELECT id, name, pieces, data IS NOT NULL AS can_open FROM documents "
                   "WHERE user_id = %s ORDER BY id", user_id)
    pieces = []
    for r in rows:
        for p in r["pieces"]:
            pieces.append({**p, "doc_id": r["id"], "doc": r["name"],
                           "can_open": r["can_open"] and pdf_page(p.get("where")) is not None})
    return pieces, tuple(r["id"] for r in rows)


def remove(user_id, doc_id):
    import db
    return db.do("DELETE FROM documents WHERE id = %s AND user_id = %s", doc_id, user_id)


def original(user_id, doc_id):
    """The PDF itself, only for its owner, only while we still keep it."""
    import db
    return db.one("SELECT name, data FROM documents WHERE id = %s AND user_id = %s "
                  "AND kind = 'pdf' AND data IS NOT NULL", doc_id, user_id)


def forget_old_files(days):
    """After KEEP_DAYS: delete the original files, keep the text (the worker calls this)."""
    import db
    return db.do("UPDATE documents SET data = NULL WHERE data IS NOT NULL "
                 "AND created < now() - make_interval(days => %s)", days)
