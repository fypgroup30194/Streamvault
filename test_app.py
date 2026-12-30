import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import auth, database
from streamlit.testing.v1 import AppTest
database.init(); database.init()
assert auth.register("a@b.com", "short")
assert auth.register("a@b.com", "password1") is None
assert auth.register("A@b.com", "password1")
assert auth.login("a@b.com", "wrong") is None
tok = auth.login("a@b.com", "password1")
assert auth.current_user(tok)
database.query("UPDATE users SET is_admin=1")
with database.connect() as c: c.execute("UPDATE users SET is_admin=1")
at = AppTest.from_file("app.py", default_timeout=30)
at.session_state["token"] = tok
at.run(); assert not at.exception, at.exception
for p in ["Movies", "TV Shows", "Categories", "Watchlist", "History", "Search", "Admin"]:
    at.radio(key="page").set_value(p).run(); assert not at.exception, (p, at.exception)
at.radio(key="page").set_value("Home").run()
next(b for b in at.button if b.label == "Inception").click().run()
for label in ["Add to watchlist", "Mark as watched"]:
    next(b for b in at.button if b.label == label).click().run(); assert not at.exception
assert database.query("SELECT * FROM watchlist") and database.query("SELECT * FROM history")
next(b for b in at.button if b.label == "Sign out").click().run()
assert not auth.current_user(tok)
print("All tests passed")
