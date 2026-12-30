import html, logging, os, time
from urllib.parse import quote
import streamlit as st
import auth
from database import connect, query, init

st.set_page_config(page_title="StreamVault", page_icon="🎬", layout="wide")

@st.cache_resource(show_spinner="Loading the catalogue. The first run can take several minutes.")
def setup():
    init()
    try:
        key = os.getenv("TMDB_API_KEY") or st.secrets.get("TMDB_API_KEY")
    except FileNotFoundError:
        key = None
    if key and query("SELECT COUNT(*) FROM titles WHERE poster!=''")[0][0] < 100:
        os.environ["TMDB_API_KEY"] = key
        try:
            import import_tmdb
            import_tmdb.run_import()
        except Exception as err:  # never show the message: it can contain the key
            logging.error("TMDB import failed: %s", type(err).__name__)
setup()
with open("style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
ss = st.session_state

def run(sql, args=()):
    with connect() as con:
        con.execute(sql, args)

def art(url, label):
    """CSS background layers: the fallback shows through if the remote image fails."""
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='300' height='450'><rect width='100%' height='100%' fill='#163a5c'/>"
           f"<text x='150' y='225' fill='white' font-size='20' text-anchor='middle'>{html.escape(label[:24])}</text></svg>")
    fallback = f"url(data:image/svg+xml,{quote(svg)})"
    if url and url.startswith("https://"):
        return f"url({quote(url, safe=':/?&=%.-_')}),{fallback}"
    return fallback

def card(t, row, rank=None):
    with st.container(key=f"card_{row}_{t['id']}"):
        st.markdown(f"<div class='wide' style=\"background-image:{art(t['backdrop'] or t['poster'], t['title'])}\">{f'<b>{rank}</b>' if rank else ''}</div>", unsafe_allow_html=True)
        if st.button(t["title"], key=f"b_{row}_{t['id']}"):
            ss.selected = t["id"]
            st.rerun()
        st.caption(f"{t['year']}, {t['kind']}")

def carousel(name, items, key, ranked=False):
    if items:
        st.subheader(name)
        with st.container(key=f"row_{key}", horizontal=True):
            for n, t in enumerate(items[:10 if ranked else 20], 1):
                card(t, key, n if ranked else None)

def login_page():
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        st.title("StreamVault")
        for tab, label in zip(st.tabs(["Sign in", "Create account"]), ["Sign in", "Create account"]):
            with tab, st.form(label):
                email = st.text_input("Email")
                pw = st.text_input("Password", type="password")
                if st.form_submit_button(label):
                    if label == "Create account" and (err := auth.register(email, pw)):
                        st.error(err)
                    elif token := auth.login(email, pw):
                        ss.token = token
                        st.rerun()
                    else:
                        st.error("Email or password is incorrect.")

def detail(t, pid):
    if st.button("Back"):
        del ss.selected
        st.rerun()
    st.markdown(f"<div class='hero' style=\"background-image:linear-gradient(90deg,#0b1724,transparent),{art(t['backdrop'], '')}\">"
                f"<h1>{html.escape(t['title'])}</h1></div>", unsafe_allow_html=True)
    left, right = st.columns([1, 3])
    left.markdown(f"<div class='poster' style=\"background-image:{art(t['poster'], t['title'])}\"></div>", unsafe_allow_html=True)
    with right:
        st.write(f"{t['year']}, {t['genre']}, {t['language']} {t['runtime']}")
        if t["rating"]:
            st.write(f"Rating: {t['rating']:.1f}/10")
        st.write(t["overview"] or "No description yet.")
        st.caption(t["people"])
        save = "INSERT INTO history VALUES(?,?,?,?) ON CONFLICT DO UPDATE SET watched=excluded.watched, updated=excluded.updated"
        saved = query("SELECT 1 FROM watchlist WHERE profile_id=? AND title_id=?", (pid, t["id"]))
        if st.button("Remove from watchlist" if saved else "Add to watchlist"):
            run("DELETE FROM watchlist WHERE profile_id=? AND title_id=?" if saved else "INSERT INTO watchlist VALUES(?,?)", (pid, t["id"]))
            st.rerun()
        if t["media_url"] and st.button("Watch now", type="primary"):
            run(save, (pid, t["id"], 0, time.time()))
            ss.playing = t["id"]
        if st.button("Mark as watched"):
            run(save, (pid, t["id"], 1, time.time()))
            st.success("Marked as watched")
    if t["media_url"] and ss.get("playing") == t["id"]:
        st.video(t["media_url"])
    elif not t["media_url"]:
        st.info("Full playback isn't available for this title.")
    if t["trailer"]:
        st.subheader("Trailer")
        st.video(t["trailer"])
    eps = query("SELECT * FROM episodes WHERE title_id=? ORDER BY season,number", (t["id"],))
    if eps:
        season = st.selectbox("Season", sorted({e["season"] for e in eps}))
        for e in eps:
            if e["season"] == season:
                with st.expander(f"{e['number']}. {e['name']} {e['runtime']}"):
                    st.write(e["overview"])
    genre = t["genre"].split(",")[0]
    carousel("Similar titles", query("SELECT * FROM titles WHERE available=1 AND id!=? AND genre LIKE ?", (t["id"], f"%{genre}%")), "similar")

def admin_page():
    st.header("Admin")
    st.write(f"{query('SELECT COUNT(*) FROM titles')[0][0]} titles, {query('SELECT COUNT(*) FROM users')[0][0]} users")
    rows = query("SELECT * FROM titles ORDER BY title")
    choice = st.selectbox("Title to edit", [None] + [r["id"] for r in rows],
                          format_func=lambda i: "New title" if i is None else next(r["title"] for r in rows if r["id"] == i))
    old = next((dict(r) for r in rows if r["id"] == choice), {})
    fields = ["title", "year", "genre", "category", "language", "overview", "poster", "backdrop", "trailer", "media_url"]
    with st.form(f"edit_{choice}"):
        vals = [st.text_input(f.replace("_", " ").capitalize(), str(old.get(f) or "")) for f in fields]
        kind = st.selectbox("Type", ["Movie", "TV Show"], index=int(old.get("kind") == "TV Show"))
        featured = st.checkbox("Featured banner", bool(old.get("featured")))
        available = st.checkbox("Available", bool(old.get("available", 1)))
        if st.form_submit_button("Save title"):
            if not vals[0].strip() or not vals[1].isdigit():
                st.error("Enter a title and a numeric year.")
            else:
                data = vals + [kind, int(featured), int(available)]
                cols = fields + ["kind", "featured", "available"]
                try:
                    if choice:
                        run(f"UPDATE titles SET {','.join(c + '=?' for c in cols)} WHERE id=?", data + [choice])
                    else:
                        run(f"INSERT INTO titles({','.join(cols)}) VALUES({','.join('?' * len(cols))})", data)
                    st.success("Title saved")
                except Exception:
                    st.error("A title with that name, year and type already exists.")
    if choice and st.checkbox("Confirm deletion") and st.button("Delete title"):
        run("DELETE FROM titles WHERE id=?", (choice,))
        st.rerun()

user = auth.current_user(ss.get("token"))
if not user:
    login_page()
    st.stop()

profiles = query("SELECT * FROM profiles WHERE user_id=?", (user["id"],))
with st.sidebar:
    st.title("StreamVault")
    names = {p["id"]: p["name"] for p in profiles}
    pid = st.selectbox("Profile", list(names), format_func=names.get, key="profile", on_change=lambda: ss.pop("selected", None))
    new = st.text_input("New profile name", max_chars=30)
    if st.button("Add profile") and new.strip():
        run("INSERT OR IGNORE INTO profiles(user_id,name) VALUES(?,?)", (user["id"], new.strip()))
        st.rerun()
    if st.button("Sign out"):
        auth.logout(ss.token)
        ss.clear()
        st.rerun()

pages = ["Home", "Movies", "TV Shows", "Categories", "Watchlist", "History", "Search"] + (["Admin"] if user["is_admin"] else [])
page = st.radio("Navigation", pages, horizontal=True, label_visibility="collapsed", key="page",
                on_change=lambda: ss.pop("selected", None))
titles = query("SELECT * FROM titles WHERE available=1 ORDER BY year DESC")
if "selected" in ss and (hit := query("SELECT * FROM titles WHERE id=? AND available=1", (ss.selected,))):
    detail(hit[0], pid)
elif page == "Admin" and user["is_admin"]:
    admin_page()
elif page in ("Watchlist", "History"):
    table = "watchlist" if page == "Watchlist" else "history"
    items = query(f"SELECT t.* FROM {table} x JOIN titles t ON t.id=x.title_id WHERE x.profile_id=? AND t.available=1", (pid,))
    carousel(page, items, table)
    if not items:
        st.info("Nothing here yet. Open a title from Home to add it.")
elif page == "Search":
    q = st.text_input("Search by title, genre or cast").lower()
    found = [t for t in titles if q in f"{t['title']} {t['genre']} {t['people']}".lower()]
    carousel("Results", found, "search")
    if not found:
        st.info("No matches. Try a shorter word.")
elif page == "Categories":
    options = sorted({g.strip() for t in titles for g in f"{t['genre']},{t['category']}".split(",") if g.strip()})
    pick = st.selectbox("Category", options)
    carousel(pick, [t for t in titles if pick in f"{t['genre']},{t['category']}"], "cat")
else:
    pool = [t for t in titles if page == "Home" or t["kind"] == {"Movies": "Movie", "TV Shows": "TV Show"}[page]]
    if pool:
        top = max(pool, key=lambda t: (t["featured"], bool(t["backdrop"]), t["rating"] or 0))
        st.markdown(f"<div class='hero' style=\"background-image:linear-gradient(90deg,#0b1724,transparent),{art(top['backdrop'], '')}\">"
                    f"<div><h1>{html.escape(top['title'])}</h1><p>{html.escape(top['overview'][:180])}</p></div></div>", unsafe_allow_html=True)
        if st.button("View details"):
            ss.selected = top["id"]
            st.rerun()
    cont = query("SELECT t.* FROM history h JOIN titles t ON t.id=h.title_id WHERE h.profile_id=? AND h.watched=0 AND t.available=1 ORDER BY h.updated DESC", (pid,))
    carousel("Continue watching", cont, "cont")
    seen = query("SELECT t.genre FROM history h JOIN titles t ON t.id=h.title_id WHERE h.profile_id=?", (pid,))
    liked = {g.strip() for r in seen for g in r["genre"].split(",")}
    carousel("Recommended for you", [t for t in pool if liked & {g.strip() for g in t["genre"].split(",")}], "rec")
    carousel("Top 10 by rating", sorted(pool, key=lambda t: t["rating"] or 0, reverse=True), "top", ranked=True)
    carousel("Latest releases", pool, "new")
    for i, g in enumerate(["Action", "Drama", "Romance", "Thriller", "Science Fiction", "Comedy", "War"]):
        carousel(g, [t for t in pool if g in t["genre"]], f"g{i}")
st.caption("This product uses the TMDB API but is not endorsed or certified by TMDB.")
