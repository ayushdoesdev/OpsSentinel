from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import update

from . import auth, incidents, knowledge
from .config import settings
from .db import Run, Session, engine, now


@asynccontextmanager
async def lifespan(app):
    async with Session() as db:
        await db.execute(
            update(Run)
            .where(Run.status == "running")
            .values(status="failed", finished=now())
        )
        await db.commit()
    yield
    await engine.dispose()


app = FastAPI(title="OpsSentinel", lifespan=lifespan)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST" and request.headers.get("x-ops") != "1":
        return JSONResponse({"detail": "Missing request header"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/config")
def config():
    return {"demo": settings.demo_mode}


for module in (auth, incidents, knowledge):
    app.include_router(module.router, prefix="/api")
if settings.demo_mode:
    from .demo import router

    app.include_router(router, prefix="/api")
