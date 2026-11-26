import sqlite3
from flask import current_app, g

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 username TEXT NOT NULL COLLATE NOCASE UNIQUE,
 email TEXT COLLATE NOCASE UNIQUE,
 password_hash TEXT NOT NULL,
 role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('admin','user')),
 is_active INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 last_login_at TEXT
);
CREATE TABLE IF NOT EXISTS conversations (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 title TEXT NOT NULL DEFAULT 'محادثة جديدة',
 user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS conversation_memory (
 conversation_id INTEGER PRIMARY KEY,
 summary TEXT NOT NULL DEFAULT '',
 summarized_through_id INTEGER NOT NULL DEFAULT 0,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 conversation_id INTEGER NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('user','assistant')),
 content TEXT NOT NULL,
 model TEXT,
 attachment_name TEXT,
 attachment_text TEXT,
 attachment_data BLOB,
 attachment_mime_type TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);
'''

def get_db():
    if "db" not in g:
        # Wait briefly if another request is writing, instead of failing immediately.
        g.db = sqlite3.connect(
            current_app.config["DATABASE_PATH"],
            timeout=30,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 30000")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db(app):
    with app.app_context():
        db = sqlite3.connect(app.config["DATABASE_PATH"], timeout=30)
        try:
            # WAL allows readers to continue while a request writes to the database.
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("PRAGMA synchronous = NORMAL")
            db.execute("PRAGMA busy_timeout = 30000")
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript(SCHEMA)
            # Upgrade existing databases without deleting messages or memory.
            conversation_columns = {row[1] for row in db.execute("PRAGMA table_info(conversations)").fetchall()}
            if "user_id" not in conversation_columns:
                db.execute("ALTER TABLE conversations ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE")
            db.execute("CREATE INDEX IF NOT EXISTS idx_conversations_user_updated ON conversations(user_id, updated_at DESC)")
            # Upgrade existing Phase 1-3.1 databases without deleting conversations.
            columns = {row[1] for row in db.execute("PRAGMA table_info(messages)").fetchall()}
            if "attachment_name" not in columns:
                db.execute("ALTER TABLE messages ADD COLUMN attachment_name TEXT")
            if "attachment_text" not in columns:
                db.execute("ALTER TABLE messages ADD COLUMN attachment_text TEXT")
            if "attachment_data" not in columns:
                db.execute("ALTER TABLE messages ADD COLUMN attachment_data BLOB")
            if "attachment_mime_type" not in columns:
                db.execute("ALTER TABLE messages ADD COLUMN attachment_mime_type TEXT")
            db.commit()
        finally:
            db.close()
