import json
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Response

from .auth import DB, issue
from .db import Document, Incident, Run, User, now, uid
from .runner import execute

router = APIRouter()
scenarios = json.loads(
    (Path(__file__).resolve().parents[2] / "demo" / "scenarios.json").read_text()
)


@router.post("/demo")
async def demo(db: DB, response: Response):
    user = User(email=f"demo-{uid()}@example.invalid", password="disabled")
    db.add(user)
    await db.flush()
    base = now().replace(microsecond=0)
    runs = []
    for offset, (key, data) in enumerate(scenarios.items()):
        created = base - timedelta(minutes=[14, 52, 134][offset])
        logs = "\n".join(
            (created + timedelta(seconds=j * 12)).isoformat() + " " + line
            for j, line in enumerate(data["logs"])
        )
        item = Incident(
            owner=user.id,
            title=data["title"],
            description=data["description"],
            created=created,
            services=[data["service"]],
            repository="demo/platform" if offset == 2 else "demo/storefront",
            scenario=key,
            severity=data["severity"],
            logs=logs,
            resolved=created + timedelta(minutes=46) if offset == 2 else None,
        )
        db.add_all(
            [
                item,
                Document(
                    owner=user.id,
                    kind="Runbook",
                    name=data["service"] + ".md",
                    chunks=[data["title"] + ". " + data["plan"]["action"]],
                ),
            ]
        )
        await db.flush()
        run = Run(
            owner=user.id, incident=item.id, created=created + timedelta(minutes=2)
        )
        runs.append(run)
        db.add(run)
    history = [
        ("Elevated gateway latency", "api-gateway"),
        ("Delayed email delivery", "notifications"),
        ("Cache eviction surge", "redis"),
        ("Slow catalog lookup", "catalog-api"),
        ("Retry queue backlog", "media-worker"),
        ("Token refresh timeouts", "auth-service"),
    ]
    for days, count in enumerate([0, 1, 4, 2, 3, 5, 2, 1, 3, 2, 4, 1, 2, 1]):
        for j in range(count):
            title, service = history[(days + j) % len(history)]
            created = base.replace(
                hour=23 if j == 1 else 12 + j, minute=45 if j == 1 else 15
            ) - timedelta(days=days)
            severity = ["Medium", "Low", "High", "Medium", "Critical", "Low"][
                (days + 2 * j) % 6
            ]
            db.add(
                Incident(
                    owner=user.id,
                    title=title,
                    description=f"{service} alert cleared after traffic stabilized.",
                    severity=severity,
                    services=[service],
                    logs="",
                    repository="",
                    created=created,
                    resolved=created + timedelta(minutes=12 + days * 3 + j * 7),
                )
            )
    await db.commit()
    for run in runs:
        await execute(run.id, seed=True)
    return issue(user, response)
