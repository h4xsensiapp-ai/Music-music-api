import re
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse

from auth import verify_key
from music import get_song

router = APIRouter(tags=["Music"])


def _filename(d: dict) -> str:
    safe = re.sub(r"[^\w\- ]", "", d["title"] or "song").strip() or "song"
    return f"{safe}.{d['ext']}"


async def _proxy(request: Request, url: str, filename: str, attachment: bool):
    headers = {"User-Agent": "Mozilla/5.0"}
    if "range" in request.headers:
        headers["Range"] = request.headers["range"]
    client = httpx.AsyncClient(timeout=None, follow_redirects=True)
    try:
        upstream = await client.send(client.build_request("GET", url, headers=headers), stream=True)
    except Exception:
        await client.aclose()
        raise HTTPException(502, "Source unavailable")
    if upstream.status_code >= 400:
        await upstream.aclose()
        await client.aclose()
        raise HTTPException(502, "Source unavailable")

    out = {k: upstream.headers[k] for k in ("content-length", "content-range", "accept-ranges") if k in upstream.headers}
    out.setdefault("accept-ranges", "bytes")
    disp = "attachment" if attachment else "inline"
    out["content-disposition"] = f"{disp}; filename*=UTF-8''{quote(filename)}"

    async def body():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    return StreamingResponse(
        body(),
        status_code=upstream.status_code,
        headers=out,
        media_type=upstream.headers.get("content-type", "audio/mp4"),
    )


async def _serve(request: Request, song: str, attachment: bool):
    d = await run_in_threadpool(get_song, song)
    name = _filename(d)
    if d["local_path"]:
        return FileResponse(
            d["local_path"],
            filename=name,
            content_disposition_type="attachment" if attachment else "inline",
        )
    return await _proxy(request, d["remote_url"], name, attachment)


@router.get("/play", summary="Stream the song (audio)")
async def play(request: Request, song: str = Query(..., min_length=1), _=Depends(verify_key)):
    return await _serve(request, song, attachment=False)


@router.get("/download", summary="Download the song file")
async def download(request: Request, song: str = Query(..., min_length=1), _=Depends(verify_key)):
    return await _serve(request, song, attachment=True)


@router.get("/info", summary="Song info (JSON)")
async def info(request: Request, song: str = Query(..., min_length=1), rec=Depends(verify_key)):
    d = await run_in_threadpool(get_song, song)
    base = str(request.base_url).rstrip("/")
    key = request.query_params.get("key")
    q = f"song={quote(song)}&key={quote(key)}"
    play_url = f"{base}/play?{q}"
    download_url = f"{base}/download?{q}"
    return {
        "success": True,
        "song": {
            "title": d["title"],
            "artists": d["artists"],
            "album": d["album"],
            "duration": d["duration"],
            "image": d["image"],
            "download_url": d["remote_url"] or download_url,
        },
        "qualities": [],
        "stream_url": d["remote_url"] or play_url,
        "play_url": play_url,
        "download_url": download_url,
    }


@router.get("/usage", summary="Check your key usage")
async def usage(rec=Depends(verify_key)):
    return {
        "success": True,
        "owner": rec["owner"],
        "plan": rec["plan"],
        "daily_limit": rec["daily_limit"] or "unlimited",
        "used_today": rec["used_today"] + 1,
        "expires_at": rec["expires_at"],
    }
