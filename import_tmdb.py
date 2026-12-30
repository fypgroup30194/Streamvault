"""Fill the catalogue with real TMDB data. Run: TMDB_API_KEY=... python import_tmdb.py
Adds new titles and fills empty artwork/details on existing ones. Backs up first."""
import os, requests
from database import connect, query, init, backup

IMG = "https://image.tmdb.org/t/p/"

def get(path, **params):
    r = requests.get(f"https://api.themoviedb.org/3/{path}", params={"api_key": os.environ["TMDB_API_KEY"], **params}, timeout=20)
    r.raise_for_status()
    return r.json()

def save(kind, tmdb_id, category):
    api = "movie" if kind == "Movie" else "tv"
    d = get(f"{api}/{tmdb_id}", append_to_response="videos,credits")
    date = d.get("release_date") or d.get("first_air_date")
    if not date:
        return
    name, year = d.get("title") or d["name"], int(date[:4])
    trailer = next((f"https://www.youtube.com/watch?v={v['key']}" for v in d["videos"]["results"]
                    if v["site"] == "YouTube" and v["type"] == "Trailer"), "")
    cast = ", ".join(c["name"] for c in d["credits"]["cast"][:5])
    crew = ", ".join(c["name"] for c in d["credits"]["crew"] if c["job"] == "Director")
    people = f"Cast: {cast}" + (f". Director: {crew}" if crew else "")
    runtime = f"{d['runtime']} min" if d.get("runtime") else f"{d.get('number_of_seasons', '')} season(s)" if api == "tv" else ""
    info = dict(genre=", ".join(g["name"] for g in d["genres"]), rating=d["vote_average"], overview=d["overview"],
                poster=IMG + "w500" + d["poster_path"] if d.get("poster_path") else "",
                backdrop=IMG + "w1280" + d["backdrop_path"] if d.get("backdrop_path") else "",
                trailer=trailer, people=people, runtime=runtime)
    with connect() as con:
        con.execute("INSERT OR IGNORE INTO titles(title,year,kind,category,language) VALUES(?,?,?,?,?)",
                    (name, year, kind, category, d["original_language"]))
        tid = con.execute("SELECT id FROM titles WHERE title=? AND year=? AND kind=?", (name, year, kind)).fetchone()[0]
        con.execute(f"UPDATE titles SET {','.join(f'{k}=COALESCE(NULLIF({k},{chr(39)*2}),?)' for k in info)} WHERE id=?",
                    [*info.values(), tid])
    if api == "tv":
        for s in range(1, min(d.get("number_of_seasons", 0), 3) + 1):
            for e in get(f"tv/{tmdb_id}/season/{s}").get("episodes", []):
                with connect() as con:
                    con.execute("INSERT OR IGNORE INTO episodes(title_id,season,number,name,overview,runtime) VALUES(?,?,?,?,?,?)",
                                (tid, s, e["episode_number"], e["name"], e["overview"],
                                 f"{e['runtime']} min" if e.get("runtime") else ""))
    print("Saved", name)

def run_import():
    init()
    backup()
    sources = [("Movie", "movie/popular", "Popular", {}), ("Movie", "movie/top_rated", "Top rated", {}),
               ("TV Show", "tv/popular", "Popular", {}),
               ("Movie", "discover/movie", "Bollywood", {"with_original_language": "hi"}),
               ("TV Show", "discover/tv", "Korean Dramas", {"with_original_language": "ko", "with_genres": 18}),
               ("TV Show", "discover/tv", "Turkish Series", {"with_original_language": "tr"})]
    for kind, path, category, params in sources:
        for page in (1, 2, 3):
            for item in get(path, page=page, **params)["results"]:
                try:
                    save(kind, item["id"], category)
                except requests.RequestException as err:
                    print("Skipped", item["id"], type(err).__name__)
    for t in query("SELECT title,year,kind,category FROM titles WHERE poster=''"):
        api = "movie" if t["kind"] == "Movie" else "tv"
        hits = get(f"search/{api}", query=t["title"])["results"]
        hit = next((h for h in hits if (h.get("release_date") or h.get("first_air_date") or "").startswith(str(t["year"]))), None)
        if hit:
            save(t["kind"], hit["id"], t["category"])

if __name__ == "__main__":
    run_import()
