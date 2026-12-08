import json
import os
import time
from threading import Lock
from typing import Optional

import yt_dlp
from fastapi import HTTPException

import config

_cache: dict[str, tuple[float, dict]] = {}
_lock = Lock()


def fmt_duration(sec: Optional[int]) -> str:
    if not sec:
        return "0:00"
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# ---------- Provider: local catalog (your own / licensed files) ----------
def _catalog_search(query: str) -> Optional[dict]:
    path = os.path.join(config.CATALOG_DIR, "songs.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        songs = json.load(f)
    q = query.lower().strip()
    for s in songs:
        hay = (s.get("title", "") + " " + " ".join(s.get("artists", []))).lower()
        if q in hay:
            fp = os.path.join(config.CATALOG_DIR, s["file"])
            if not os.path.exists(fp):
                continue
            return {
                "title": s.get("title"),
                "artists": s.get("artists", []),
                "album": s.get("album") or s.get("title"),
                "duration": s.get("duration", "0:00"),
                "image": s.get("image"),
                "ext": os.path.splitext(fp)[1].lstrip(".") or "mp3",
                "local_path": fp,
                "remote_url": None,
            }
    return None


# ---------- Provider: YouTube via yt-dlp ----------
def _youtube_search(query: str) -> Optional[dict]:
    opts = {
        "format": "bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "socket_timeout": 15,
    }
    if config.COOKIES_FILE:
        opts["cookiefile"] = config.COOKIES_FILE
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            result = ydl.extract_info(f"ytsearch1:{query}", download=False)
    except Exception as e:
        raise HTTPException(502, f"Source error: {str(e)[:160]}")
    entries = (result or {}).get("entries") or []
    if not entries:
        return None
    v = entries[0]
    artist = v.get("artist") or v.get("uploader") or v.get("channel")
    return {
        "title": v.get("title"),
        "artists": [artist] if artist else [],
        "album": v.get("album") or v.get("title"),
        "duration": fmt_duration(v.get("duration")),
        "image": v.get("thumbnail"),
        "ext": v.get("ext", "m4a"),
        "local_path": None,
        "remote_url": v.get("url"),
    }


PROVIDER_FUNCS = {"catalog": _catalog_search, "youtube": _youtube_search}


def get_song(query: str) -> dict:
    ck = query.lower().strip()
    with _lock:
        hit = _cache.get(ck)
        if hit and time.time() - hit[0] < config.CACHE_TTL:
            return hit[1]

    data = None
    for name in config.PROVIDERS:
        fn = PROVIDER_FUNCS.get(name)
        if fn and (data := fn(query)):
            break
    if not data:
        raise HTTPException(404, "Song not found")

    with _lock:
        if len(_cache) > 500:
            _cache.clear()
        _cache[ck] = (time.time(), data)
    return data
