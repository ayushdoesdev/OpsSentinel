import json
from io import BytesIO

from pypdf import PdfReader

from app import runner
from app.db import uid


def register(client):
    data = {"email": uid() + "@example.com", "password": uid()}
    assert client.post("/api/register", json=data).status_code == 201
    return data


def test_authentication(client):
    assert client.get("/api/me").status_code == 401
    data = register(client)
    cookie = client.cookies["session"]
    assert client.post("/api/register", json=data).status_code == 409
    client.post("/api/logout")
    client.cookies.set("session", cookie)
    assert client.get("/api/me").status_code == 401
    client.cookies.clear()
    assert (
        client.post("/api/login", json={**data, "password": uid()}).status_code == 401
    )
    assert client.post("/api/login", json=data).json()["email"] == data["email"]


def test_incident_lifecycle(client):
    register(client)
    assert client.post("/api/incidents", data={"data": "{}"}).status_code == 422
    data = dict(
        title="Request timeouts",
        severity="High",
        description="Database failure",
        services=["api"],
    )
    result = client.post(
        "/api/incidents",
        data={"data": json.dumps(data)},
        files={"file": ("api.log", b"ERROR timeout")},
    )
    assert result.status_code == 201
    path = "/api/incidents/" + result.json()["id"]
    assert client.get(path).json()["logs"] == "ERROR timeout"
    client.post(path + "/resolve")
    assert client.get(path).json()["resolved"]
    assert (
        client.post(
            "/api/documents",
            data={"kind": "Runbook"},
            files={"file": ("a.md", b"Pool timeout")},
        ).status_code
        == 201
    )
    register(client)
    assert client.get("/api/documents").json() == []
    assert client.get(path).status_code == 404
    assert client.post(path + "/runs").status_code == 404


def test_demo_reports_and_privacy(client):
    client.post("/api/demo")
    runs = client.get("/api/runs").json()
    assert len(runs) == 3
    for run in runs:
        assert run["status"] == "complete"
        path = "/api/runs/" + run["id"]
        report = client.get(path).json()["result"]
        assert report["demo"] and report["hypotheses"][0]["status"] == "Supported"
        assert client.get(path + "/events").text.endswith("data: complete\n\n")
        pdf = PdfReader(BytesIO(client.get(path + "/pdf").content))
        assert "DEMO" in pdf.pages[0].extract_text()
        assert "[E1]" in "".join(p.extract_text() for p in pdf.pages)
    register(client)
    for suffix in ("", "/events", "/pdf"):
        assert client.get(path + suffix).status_code == 404


def test_failure_is_durable(client, monkeypatch):
    client.post("/api/demo")
    incident = client.get("/api/incidents").json()[0]["id"]

    def fail(*args):
        raise TimeoutError()

    monkeypatch.setattr(runner, "build_graph", fail)
    run = client.post(f"/api/incidents/{incident}/runs").json()
    assert client.get("/api/runs/" + run["id"]).json()["status"] == "failed"


def test_connected_registration_requires_code(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "demo_mode", False)
    data = {"email": uid() + "@example.com", "password": uid()}
    monkeypatch.setattr(settings, "registration_code", "")
    assert client.post("/api/register", json=data).status_code == 403
    monkeypatch.setattr(settings, "registration_code", uid())
    assert client.post("/api/register", json=data).status_code == 403
    response = client.post(
        "/api/register", json={**data, "invitation": settings.registration_code}
    )
    assert response.status_code == 201
    assert settings.registration_code not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_event_resume_and_postmortem_reuse(client):
    client.post("/api/demo")
    run = client.get("/api/runs").json()[0]
    path = "/api/runs/" + run["id"]
    complete = client.get(path + "/events").text
    resumed = client.get(path + "/events", headers={"Last-Event-ID": "3"}).text
    assert resumed.startswith("id: 4\n")
    assert complete.endswith(resumed)
    for _ in range(2):
        assert client.post(path + "/reference").status_code == 200
    docs = client.get("/api/documents").json()
    assert len([doc for doc in docs if doc["kind"] == "Postmortem"]) == 1
    register(client)
    assert client.post(path + "/reference").status_code == 404
    assert client.get("/api/documents").json() == []
