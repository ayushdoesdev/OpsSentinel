import asyncio
import json
import logging

from .config import settings
from .db import Document, Event, Incident, Run, Session, now, records
from .workflow import build_graph

logger = logging.getLogger("uvicorn.error")


async def execute(id: str, seed=False):
    """Run outside the request transaction so clients can replay partial results."""
    lock = asyncio.Lock()

    async def emit(agent, phase, detail, payload=None):
        if settings.demo_mode and not seed:
            await asyncio.sleep(0.65)
        async with lock, Session() as db:
            db.add(
                Event(
                    run=id,
                    agent=agent,
                    phase=phase,
                    detail=detail,
                    payload=payload or {},
                )
            )
            await db.commit()
        logger.info(json.dumps(dict(run=id, agent=agent, phase=phase)))

    async with Session() as db:
        run = await db.get(Run, id)
        incident = await db.get(Incident, run.incident)
        docs = await records(db, Document, run.owner)
        await db.commit()
        try:
            fixture = {}
            if settings.demo_mode and incident.scenario:
                from .demo import scenarios

                fixture = scenarios[incident.scenario]
            async with asyncio.timeout(300):
                state = await build_graph(emit).ainvoke(
                    dict(incident=incident, documents=docs, fixture=fixture)
                )
            run.result = state["report"]
            run.status = "complete"
        except Exception as error:
            logger.error(json.dumps(dict(run=id, error=type(error).__name__)))
            run.status = "failed"
        run.finished = now()
        await db.commit()
