from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import JSON, DateTime, ForeignKey, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, defer, mapped_column

from .config import settings

engine = create_async_engine(settings.database_url, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(UTC)


def uid():
    return uuid4().hex


async def database():
    async with Session() as session:
        yield session


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        list[str]: JSON,
        dict: JSON,
    }
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    created: Mapped[datetime] = mapped_column(default=now)


class User(Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    version: Mapped[int] = mapped_column(default=0)


class Owned(Base):
    __abstract__ = True
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)


class Incident(Owned):
    __tablename__ = "incidents"
    title: Mapped[str]
    description: Mapped[str]
    services: Mapped[list[str]]
    severity: Mapped[str]
    repository: Mapped[str]
    logs: Mapped[str]
    scenario: Mapped[str] = mapped_column(default="")
    resolved: Mapped[datetime | None]


class Run(Owned):
    __tablename__ = "runs"
    incident: Mapped[str] = mapped_column(ForeignKey("incidents.id"), index=True)
    status: Mapped[str] = mapped_column(default="running")
    result: Mapped[dict] = mapped_column(default=dict)
    finished: Mapped[datetime | None]


class Event(Base):
    __tablename__ = "events"
    run: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    agent: Mapped[str]
    detail: Mapped[str]
    phase: Mapped[str]
    payload: Mapped[dict] = mapped_column(default=dict)


class Document(Owned):
    __tablename__ = "documents"
    name: Mapped[str]
    kind: Mapped[str]
    chunks: Mapped[list[str]]


async def owned(db, model, owner, id):
    row = await db.scalar(select(model).filter_by(id=id, owner=owner))
    if not row:
        raise HTTPException(404, "Record not found")
    return row


async def records(db, model, owner, *skip):
    return (
        await db.scalars(
            select(model)
            .options(*(defer(field) for field in skip))
            .filter_by(owner=owner)
            .order_by(model.created.desc())
        )
    ).all()
