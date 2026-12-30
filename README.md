# StreamVault
Independent educational streaming project. Not affiliated with Amazon.

## Run locally
    pip install -r requirements.txt
    streamlit run app.py
Make yourself admin after signing up: `python database.py admin you@example.com`

## Load 100+ titles with posters, trailers and episodes
Get a free TMDB API key, then:
    TMDB_API_KEY=yourkey python import_tmdb.py
(PowerShell: `$env:TMDB_API_KEY="yourkey"; python import_tmdb.py`)
This product uses the TMDB API but is not endorsed or certified by TMDB.
Without it you get 16 sample titles with placeholder posters.

## Deploy on Streamlit Community Cloud
Push these files to GitHub, then create an app with `app.py` as the entry file.
Local files are not guaranteed to persist there: accounts and imported titles can be lost on restart.
`*.db` is git-ignored, so a new deployment starts with the samples. Use hosted PostgreSQL for lasting data
(needs code changes).

## Not included yet
- HttpOnly/SameSite cookies and FastAPI. Sessions are server-side, but a browser refresh signs you out.
- Live TV, Sports, Store, image uploads, user and category management, theme settings.
- Resume position in videos.
- Migration of an existing database. This app uses its own `streamvault.db`.

Only add media URLs for video you own or are licensed to stream.

## Automatic posters
Put `TMDB_API_KEY = "yourkey"` in `.streamlit/secrets.toml` (or the Cloud app's Secrets box).
The first start then imports the catalogue.
