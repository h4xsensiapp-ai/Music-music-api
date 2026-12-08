import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import config
import db
from auth import verify_admin

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(verify_admin)])


class NewKey(BaseModel):
    owner: str = Field(..., min_length=1, max_length=80)
    plan: str = "basic"
    daily_limit: int = Field(default=config.DEFAULT_DAILY_LIMIT, ge=0, description="0 = unlimited")
    days: Optional[int] = Field(default=30, ge=1, description="None = never expires")
    custom_key: Optional[str] = Field(default=None, min_length=4, max_length=64)


def _pub(k: dict) -> dict:
    k = dict(k)
    k["expired"] = bool(k["expires_at"] and k["expires_at"] < time.time())
    return k


@router.get("/stats")
def stats():
    return {"success": True, **db.stats()}


@router.get("/keys")
def list_keys():
    return {"success": True, "keys": [_pub(k) for k in db.list_keys()]}


@router.post("/keys")
def create_key(body: NewKey):
    if body.custom_key and db.get_key(body.custom_key):
        raise HTTPException(409, "Key already exists")
    k = db.create_key(body.owner, body.plan, body.daily_limit, body.days, body.custom_key)
    return {"success": True, "key": _pub(k)}


@router.get("/keys/{key}")
def get_key(key: str):
    k = db.get_key(key)
    if not k:
        raise HTTPException(404, "Key not found")
    return {"success": True, "key": _pub(k)}


@router.post("/keys/{key}/revoke")
def revoke(key: str):
    if not db.set_active(key, False):
        raise HTTPException(404, "Key not found")
    return {"success": True, "message": "Key disabled"}


@router.post("/keys/{key}/activate")
def activate(key: str):
    if not db.set_active(key, True):
        raise HTTPException(404, "Key not found")
    return {"success": True, "message": "Key enabled"}


@router.post("/keys/{key}/extend")
def extend(key: str, days: int):
    if days < 1 or not db.extend_key(key, days):
        raise HTTPException(404, "Key not found or invalid days")
    return {"success": True, "key": _pub(db.get_key(key))}


@router.post("/keys/{key}/limit")
def limit(key: str, daily_limit: int):
    if daily_limit < 0 or not db.update_limit(key, daily_limit):
        raise HTTPException(404, "Key not found or invalid limit")
    return {"success": True, "key": _pub(db.get_key(key))}


@router.delete("/keys/{key}")
def delete(key: str):
    if not db.delete_key(key):
        raise HTTPException(404, "Key not found")
    return {"success": True, "message": "Key deleted"}
