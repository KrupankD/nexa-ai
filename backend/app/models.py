import sqlite3
from contextlib import contextmanager
from .config import DATA

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,guest INTEGER NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,title TEXT NOT NULL,mode TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,conversation_id INTEGER NOT NULL REFERENCES conversations ON DELETE CASCADE,role TEXT NOT NULL,content TEXT NOT NULL,sources TEXT DEFAULT '[]',created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,conversation_id INTEGER NOT NULL REFERENCES conversations ON DELETE CASCADE,name TEXT NOT NULL,embedding TEXT NOT NULL,index_data BLOB NOT NULL,chunks TEXT NOT NULL,stats TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS feedback(message_id INTEGER PRIMARY KEY REFERENCES messages ON DELETE CASCADE,user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,rating INTEGER CHECK(rating IN (-1,1)),created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,conversation_id INTEGER REFERENCES conversations ON DELETE SET NULL,mode TEXT NOT NULL,seconds REAL NOT NULL,tokens INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS chat_owner ON conversations(user_id);
CREATE INDEX IF NOT EXISTS message_chat ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS document_chat ON documents(conversation_id);
"""


@contextmanager
def db():
    conn = sqlite3.connect(DATA / "nexa.sqlite", timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    with db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)


if __name__ == "__main__":
    init()
