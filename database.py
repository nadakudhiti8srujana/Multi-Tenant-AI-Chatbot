
import sqlite3

def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute('''
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT,
        tenant TEXT
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS chat_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tenant TEXT,
        session_id TEXT,
        question TEXT,
        answer TEXT
    )
    ''')

    conn.commit()
    conn.close()

init_db()
