# ZAD Music API

FastAPI based music API with API-key system (expiry, daily limits, admin panel).

## Endpoints
| Endpoint | Example |
|---|---|
| Play | `/play?song=Lofar&key=MAFIA` |
| Download | `/download?song=Lofar&key=MAFIA` |
| Info | `/info?song=Lofar&key=MAFIA` |
| Usage | `/usage?key=MAFIA` |

`/play` streams the audio (with seek/Range support), `/download` sends it as a file,
`/info` returns JSON (title, artists, album, duration, image, stream_url, play_url, download_url).

## Song sources
Set `PROVIDERS` (default `catalog,youtube`). `catalog` serves your own / licensed files:
put files in `catalog/` and list them in `catalog/songs.json`:
```
[{"title":"Lofar","artists":["Artist"],"album":"Album","duration":"2:09","image":"https://...","file":"lofar.mp3"}]
```

## Admin (header: `X-Admin-Key: <ADMIN_KEY>`)
| Method | Path | Purpose |
|---|---|---|
| GET | `/admin/stats` | Overall stats |
| GET | `/admin/keys` | List all keys |
| POST | `/admin/keys` | Create key (JSON: owner, plan, daily_limit, days) |
| GET | `/admin/keys/{key}` | Key details |
| POST | `/admin/keys/{key}/revoke` | Disable key |
| POST | `/admin/keys/{key}/activate` | Enable key |
| POST | `/admin/keys/{key}/extend?days=30` | Extend expiry |
| POST | `/admin/keys/{key}/limit?daily_limit=500` | Change limit |
| DELETE | `/admin/keys/{key}` | Delete key |

Create key example:
```
curl -X POST https://YOUR-APP.onrender.com/admin/keys \
  -H "X-Admin-Key: YOUR_ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"owner":"Rahul","plan":"pro","daily_limit":5000,"days":30}'
```

## Run locally
```
pip install -r requirements.txt
cp .env.example .env   # then export the variables
uvicorn main:app --reload
```
Docs: http://localhost:8000/docs

## Deploy on Render
1. Push this folder to GitHub.
2. Render > New > Web Service > select repo (render.yaml is auto-detected, or set manually):
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
3. Set env vars from `.env.example` (ADMIN_KEY is required).
4. IMPORTANT: Render free disk is ephemeral, so keys reset on redeploy.
   Attach a Render Disk (paid) mounted at `/var/data` and set `DB_PATH=/var/data/keys.db`.
