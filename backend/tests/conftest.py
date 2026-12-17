import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

directory = tempfile.TemporaryDirectory()
os.environ.update(
    DEMO_MODE="true",
    DATABASE_URL=f"sqlite+aiosqlite:///{directory.name}/tests.db",
    SECURE_COOKIE="false",
    LANGSMITH_TRACING="false",
)


@pytest.fixture(scope="session")
def migrated():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(Path("alembic.ini"))), "head")


@pytest.fixture
def client(migrated):
    from app.main import app

    with TestClient(app, headers={"X-Ops": "1"}) as client:
        yield client
