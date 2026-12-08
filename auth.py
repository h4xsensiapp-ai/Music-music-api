import secrets
import time

from fastapi import Header, HTTPException, Query, Response

import config
import db


def verify_key(response: Response, key: str = Query(..., description="Your API key")) -> dict:
    rec = db.get_key(key)
    if not rec:
        raise HTTPException(401, "Invalid API key")
    if not rec["active"]:
        raise HTTPException(403, "API key is disabled")
    if rec["expires_at"] and rec["expires_at"] < time.time():
        raise HTTPException(403, "API key has expired")

    limit = rec["daily_limit"]
    if limit and rec["used_today"] >= limit:
        raise HTTPException(429, "Daily request limit reached")

    db.hit(key)
    used = rec["used_today"] + 1
    response.headers["X-RateLimit-Limit"] = str(limit if limit else "unlimited")
    response.headers["X-RateLimit-Remaining"] = str(max(limit - used, 0)) if limit else "unlimited"
    return rec


def verify_admin(x_admin_key: str = Header(default="")) -> None:
    if not config.ADMIN_KEY or not secrets.compare_digest(x_admin_key, config.ADMIN_KEY):
        raise HTTPException(401, "Invalid admin key")
