import secrets
from datetime import timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .db import User, database, now

router = APIRouter()
DB = Annotated[AsyncSession, Depends(database)]
hasher = PasswordHasher()


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class Registration(Credentials):
    invitation: str = Field(default="", max_length=256)


async def authenticated(db: DB, session: str | None = Cookie(None)):
    try:
        claims = jwt.decode(session or "", settings.jwt_secret, algorithms=["HS256"])
        user = await db.get(User, claims["sub"])
        if user and user.version == claims["version"]:
            return user
    except (jwt.InvalidTokenError, KeyError):
        pass
    raise HTTPException(401, "Sign in to continue")


Account = Annotated[User, Depends(authenticated)]


@router.get("/me")
def profile(user: Account):
    return dict(
        email=user.email, demo=settings.demo_mode, repositories=settings.repositories
    )


def issue(user, response):
    token = jwt.encode(
        dict(sub=user.id, version=user.version, exp=now() + timedelta(hours=8)),
        settings.jwt_secret,
        algorithm="HS256",
    )
    response.set_cookie(
        "session",
        token,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="strict",
        max_age=28800,
    )
    return profile(user)


@router.post("/register", status_code=201)
async def register(data: Registration, response: Response, db: DB):
    if not settings.demo_mode:
        if len(settings.registration_code) < 16:
            raise HTTPException(
                403,
                "Registration disabled. Ask the operator to configure an invitation code.",
            )
        if not secrets.compare_digest(
            data.invitation.encode(), settings.registration_code.encode()
        ):
            raise HTTPException(403, "Invalid invitation code")
    user = User(
        email=data.email.lower(),
        password=await run_in_threadpool(hasher.hash, data.password),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return issue(user, response)


@router.post("/login")
async def login(data: Credentials, response: Response, db: DB):
    user = await db.scalar(select(User).filter_by(email=data.email.lower()))
    try:
        if user and await run_in_threadpool(
            hasher.verify, user.password, data.password
        ):
            return issue(user, response)
    except VerificationError:
        pass
    raise HTTPException(401, "Invalid email or password")


@router.post("/logout")
async def logout(user: Account, db: DB, response: Response):
    user.version += 1
    await db.commit()
    response.delete_cookie("session")
    return {"ok": True}
