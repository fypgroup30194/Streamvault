import os, sqlite3, sys, shutil, time
from contextlib import contextmanager

DB = os.getenv("DB_PATH", "streamvault.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL COLLATE NOCASE,
 password_hash BLOB NOT NULL, is_admin INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
 name TEXT NOT NULL, language TEXT DEFAULT 'Any', UNIQUE(user_id,name));
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
 expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS titles(id INTEGER PRIMARY KEY, title TEXT NOT NULL, year INTEGER, kind TEXT NOT NULL,
 genre TEXT DEFAULT '', category TEXT DEFAULT '', language TEXT DEFAULT 'English', rating REAL, overview TEXT DEFAULT '',
 poster TEXT DEFAULT '', backdrop TEXT DEFAULT '', trailer TEXT DEFAULT '', media_url TEXT DEFAULT '', runtime TEXT DEFAULT '',
 people TEXT DEFAULT '', featured INTEGER DEFAULT 0, available INTEGER DEFAULT 1, UNIQUE(title,year,kind));
CREATE TABLE IF NOT EXISTS episodes(id INTEGER PRIMARY KEY, title_id INTEGER NOT NULL REFERENCES titles ON DELETE CASCADE,
 season INTEGER, number INTEGER, name TEXT, overview TEXT, runtime TEXT, UNIQUE(title_id,season,number));
CREATE TABLE IF NOT EXISTS watchlist(profile_id INTEGER REFERENCES profiles ON DELETE CASCADE,
 title_id INTEGER REFERENCES titles ON DELETE CASCADE, PRIMARY KEY(profile_id,title_id));
CREATE TABLE IF NOT EXISTS history(profile_id INTEGER REFERENCES profiles ON DELETE CASCADE,
 title_id INTEGER REFERENCES titles ON DELETE CASCADE, watched INTEGER DEFAULT 0, updated REAL,
 PRIMARY KEY(profile_id,title_id));
CREATE INDEX IF NOT EXISTS idx_titles_kind ON titles(kind, year);
"""

SEED = [  # title, year, kind, genre, category, language
 ("Inception",2010,"Movie","Science Fiction, Action","Hollywood","English"),
 ("Interstellar",2014,"Movie","Science Fiction, Drama","Hollywood","English"),
 ("The Dark Knight",2008,"Movie","Action, Thriller","Hollywood","English"),
 ("1917",2019,"Movie","War, Drama","Award-Winning","English"),
 ("Dunkirk",2017,"Movie","War, History","Hollywood","English"),
 ("Titanic",1997,"Movie","Romance, Drama","Award-Winning","English"),
 ("Gladiator",2000,"Movie","History, Action","Award-Winning","English"),
 ("Get Out",2017,"Movie","Horror, Thriller","Hollywood","English"),
 ("3 Idiots",2009,"Movie","Comedy, Drama","Bollywood","Hindi"),
 ("Dangal",2016,"Movie","Drama","Bollywood","Hindi"),
 ("Parasite",2019,"Movie","Thriller, Drama","Award-Winning","Korean"),
 ("Spirited Away",2001,"Movie","Family, Animation","Family Entertainment","Japanese"),
 ("Breaking Bad",2008,"TV Show","Drama, Thriller","Popular","English"),
 ("Crash Landing on You",2019,"TV Show","Romance, Comedy","Korean Dramas","Korean"),
 ("Diriliş: Ertuğrul",2014,"TV Show","History, Action","Turkish Series","Turkish"),
 ("Planet Earth",2006,"TV Show","Documentary","Documentaries","English"),
]

@contextmanager
def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:
            yield con
    finally:
        con.close()

def query(sql, args=()):
    with connect() as con:
        return con.execute(sql, args).fetchall()

def init():
    with connect() as con:
        con.executescript(SCHEMA)
        if not con.execute("SELECT 1 FROM titles LIMIT 1").fetchone():
            con.executemany("INSERT INTO titles(title,year,kind,genre,category,language) VALUES(?,?,?,?,?,?)", SEED)

def backup():
    if os.path.exists(DB):
        shutil.copy2(DB, f"{DB}.{int(time.time())}.bak")

if __name__ == "__main__":
    init()
    if len(sys.argv) == 3 and sys.argv[1] == "admin":
        backup()
        with connect() as con:
            n = con.execute("UPDATE users SET is_admin=1 WHERE email=?", (sys.argv[2],)).rowcount
        print("Admin granted" if n else "No such user. Sign up first.")
