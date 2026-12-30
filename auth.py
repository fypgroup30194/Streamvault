import hashlib, re, secrets, sqlite3, time
import bcrypt
from database import connect, query

def _h(token):
    return hashlib.sha256(token.encode()).hexdigest()

def register(email, password):
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return "Enter a valid email address."
    if len(password) < 8 or len(password.encode()) > 72 or not (re.search("[A-Za-z]", password) and re.search(r"\d", password)):
        return "Use 8 to 72 characters with at least one letter and one number."
    try:
        with connect() as con:
            uid = con.execute("INSERT INTO users(email,password_hash) VALUES(?,?)",
                              (email, bcrypt.hashpw(password.encode(), bcrypt.gensalt()))).lastrowid
            con.execute("INSERT INTO profiles(user_id,name) VALUES(?,?)", (uid, email.split("@")[0]))
    except sqlite3.IntegrityError:
        return "That email is already registered."

def login(email, password):
    row = query("SELECT * FROM users WHERE email=?", (email.strip(),))
    if not row or len(password.encode()) > 72 or not bcrypt.checkpw(password.encode(), row[0]["password_hash"]):
        return None
    token = secrets.token_urlsafe(32)
    with connect() as con:
        con.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        con.execute("INSERT INTO sessions VALUES(?,?,?)", (_h(token), row[0]["id"], time.time() + 8 * 3600))
    return token

def current_user(token):
    rows = query("SELECT u.id,u.email,u.is_admin FROM sessions s JOIN users u ON u.id=s.user_id "
                 "WHERE token_hash=? AND expires>?", (_h(token or ""), time.time()))
    return rows[0] if rows else None

def logout(token):
    with connect() as con:
        con.execute("DELETE FROM sessions WHERE token_hash=?", (_h(token or ""),))
