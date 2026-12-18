import asyncio
import json
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Form,
    Header,
    HTTPException,
    Response,
    UploadFile,
)
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from sqlalchemy import select

from .auth import DB, Account
from .config import settings
from .db import Document, Event, Incident, Run, Session, now, owned, records
from .knowledge import extract, read_upload, save_document
from .reports import pdf, reference_text
from .runner import execute

router = APIRouter()


class Intake(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=4, max_length=160)
    ]
    severity: Literal["Critical", "High", "Medium", "Low"]
    services: list[
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
        ]
    ] = Field(min_length=1, max_length=10)
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=5000)
    ]
    repository: str = ""
    created: AwareDatetime = Field(default_factory=now)


@router.post("/incidents", status_code=201)
async def create(
    user: Account, db: DB, data: str = Form(), file: UploadFile | None = None
):
    try:
        item = Intake.model_validate_json(data)
        logs = (await read_upload(file)).decode("utf-8-sig") if file else ""
        if (
            "\x00" in data + logs
            or "\\u0000" in data
            or item.created > now()
            or (item.repository and item.repository not in settings.repositories)
        ):
            raise ValueError()
    except ValueError:
        raise HTTPException(
            422, "Check incident fields, occurrence time, repository and UTF-8 logs"
        )
    row = Incident(owner=user.id, logs=logs, **item.model_dump())
    db.add(row)
    await db.commit()
    return {"id": row.id}


@router.get("/incidents")
async def incidents(user: Account, db: DB):
    return [
        jsonable_encoder(row, exclude={"logs", "owner"})
        for row in await records(db, Incident, user.id, Incident.logs)
    ]


@router.get("/incidents/{id}")
async def detail(id: str, user: Account, db: DB):
    return await owned(db, Incident, user.id, id)


@router.post("/incidents/{id}/resolve")
async def resolve(id: str, user: Account, db: DB):
    row = await owned(db, Incident, user.id, id)
    row.resolved = row.resolved or now()
    await db.commit()
    return {"id": id}


@router.post("/incidents/{id}/runs", status_code=202)
async def start(id: str, user: Account, db: DB, tasks: BackgroundTasks):
    await owned(db, Incident, user.id, id)
    run = Run(owner=user.id, incident=id)
    db.add(run)
    await db.commit()
    tasks.add_task(execute, run.id)
    return {"id": run.id}


@router.get("/runs")
async def runs(user: Account, db: DB):
    return [
        jsonable_encoder(r, exclude={"result", "owner"})
        for r in await records(db, Run, user.id, Run.result)
    ]


@router.get("/runs/{id}")
async def result(id: str, user: Account, db: DB):
    return await owned(db, Run, user.id, id)


@router.post("/runs/{id}/reference")
async def reference(id: str, user: Account, db: DB):
    run = await owned(db, Run, user.id, id)
    if not run.result:
        raise HTTPException(409, "Report unavailable")
    if await db.scalar(select(Document.id).filter_by(id=id, owner=user.id)):
        return {"id": id}
    text = reference_text(run.result)
    doc = Document(
        id=id,
        owner=user.id,
        name=f"{run.result['title']} · {id[:8]}",
        kind="Postmortem",
        chunks=extract(text.encode(), ".txt"),
    )
    return await save_document(db, doc)


@router.get("/runs/{id}/pdf")
async def export(id: str, user: Account, db: DB):
    run = await owned(db, Run, user.id, id)
    if not run.result:
        raise HTTPException(409, "Report unavailable")
    return Response(
        await asyncio.to_thread(pdf, run.result),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="postmortem-{id}.pdf"'},
    )


async def stream(id, owner, sent=0):
    while True:
        async with Session() as db:
            run = await owned(db, Run, owner, id)
            rows = (
                await db.scalars(
                    select(Event)
                    .filter_by(run=id)
                    .order_by(Event.created, Event.id)
                    .offset(sent)
                )
            ).all()
        for row in rows:
            sent += 1
            yield f"id: {sent}\ndata: {json.dumps(jsonable_encoder(row))}\n\n"
        if run.status != "running":
            yield f"event: done\ndata: {run.status}\n\n"
            break
        await asyncio.sleep(0.4)


@router.get("/runs/{id}/events")
async def events(
    id: str, user: Account, db: DB, last_event_id: int = Header(0, ge=0, le=10000)
):
    await owned(db, Run, user.id, id)
    await db.commit()
    return StreamingResponse(
        stream(id, user.id, last_event_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
