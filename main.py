from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import config
import db
import routes_admin as admin
import routes_music as music


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="ZAD Music API",
    version="2.0.0",
    description="Song play / download / info API with API-key management.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

app.include_router(music.router)
app.include_router(admin.router)


@app.get("/", include_in_schema=False)
def root():
    return {
        "name": "ZAD Music API",
        "version": app.version,
        "endpoints": {
            "play": "/play?song=NAME&key=KEY",
            "download": "/download?song=NAME&key=KEY",
            "info": "/info?song=NAME&key=KEY",
            "usage": "/usage?key=KEY",
        },
        "docs": "/docs",
    }


@app.get("/health", include_in_schema=False)
def health():
    return {"success": True, "status": "ok"}


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"success": False, "error": "Missing or invalid parameters"})
