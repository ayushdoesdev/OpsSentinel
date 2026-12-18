from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app import knowledge, reasoning, tools
from app.config import settings
from app.db import Document, Incident, now
from app.workflow import build_graph


def incident():
    return Incident(
        title="Time out",
        description="Cannot sign in",
        services=["auth"],
        created=now(),
        logs="INFO hello",
        repository="",
        owner="me",
    )


async def test_retry_join_and_missing_evidence():
    events = []

    async def emit(name, phase, *args):
        if phase == "complete":
            events.append(name)

    state = await build_graph(emit).ainvoke(
        dict(incident=incident(), documents=[], fixture={})
    )
    assert events.count("Expand search") == 1
    assert events.count("Verification") == 2
    assert set(events[1:4]) == {"GitHub", "Knowledge", "Log analysis"}
    assert not state["report"]["hypotheses"]
    assert events[-1] == "Postmortem"


async def test_correlation_is_not_proof():
    for ids in [["E1"], ["E2"], ["E2", "bad"]]:
        review = await reasoning.check(
            {"citations": ids},
            [{"id": "E1", "kind": "GitHub"}, {"id": "E2", "kind": "Log"}],
        )
        assert not review["supported"]


async def test_log_groups():
    rows = await tools.analyze_logs.ainvoke(
        {"logs": "ERROR timeout request_id=19\nERROR timeout request_id=20\nINFO start"}
    )
    assert len(rows) == 1 and rows[0]["count"] == 2


async def test_vector_isolation(monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", False)
    store = Mock()
    store.query.return_value.matches = [
        SimpleNamespace(metadata=metadata)
        for metadata in (
            {"document": "me", "part": 0.0},
            {"document": "other", "part": 0},
            {"document": "me", "part": 9},
            {"document": "me", "part": -1},
            {"document": "me", "part": 0.5},
            {"document": "me"},
            None,
            {"document": "me", "part": 0},
        )
    ]
    encoder = AsyncMock()
    encoder.aembed_query.return_value = [0.4]
    encoder.aembed_documents.return_value = [[0.4]]
    monkeypatch.setattr(knowledge, "index", lambda: store)
    monkeypatch.setattr(knowledge, "embeddings", lambda: encoder)
    docs = [
        Document(owner=id, id=id, kind="Runbook", name="ops.md", chunks=[id])
        for id in ("me", "other")
    ]
    await knowledge.ingest(docs[0])
    assert store.upsert.call_args.kwargs["namespace"] == "me"
    result = await knowledge.retrieve(docs, "me", "outage", False)
    assert [r["text"] for r in result] == ["me"]
    assert store.query.call_args.kwargs["filter"] == {
        "kind": {"$in": ["Runbook"]},
        "document": {"$in": ["me"]},
    }


async def test_tool_failure(monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", False)
    monkeypatch.setattr(tools, "changes", AsyncMock(side_effect=TimeoutError))
    emit = AsyncMock()
    with pytest.raises(TimeoutError):
        await build_graph(emit).ainvoke(
            dict(incident=incident(), documents=[], fixture={})
        )
    assert any(call.args[:2] == ("GitHub", "failed") for call in emit.await_args_list)


async def test_azure_clients_use_deployments(monkeypatch):
    import base64
    import json
    import struct

    import httpx

    monkeypatch.setattr(settings, "azure_openai_endpoint", "https://example.invalid/")
    monkeypatch.setattr(settings, "azure_openai_api_key", "test")
    monkeypatch.setattr(settings, "azure_chat_deployment", "chat")
    monkeypatch.setattr(settings, "azure_embedding_deployment", "embed")

    async def respond(self, request, **kwargs):
        assert request.url.params["api-version"] == settings.openai_api_version
        if request.url.path == "/openai/deployments/embed/embeddings":
            vector = base64.b64encode(struct.pack("ff", 0.5, 0.25)).decode()
            body = {
                "data": [{"object": "embedding", "index": 0, "embedding": vector}],
                "model": "embed",
                "object": "list",
                "usage": {"prompt_tokens": 2, "total_tokens": 2},
            }
        else:
            assert request.url.path == "/openai/deployments/chat/chat/completions"
            assert (
                json.loads(request.content)["tools"][0]["function"]["name"] == "Review"
            )
            call = {
                "id": "call_1",
                "type": "function",
                "function": {
                    "name": "Review",
                    "arguments": json.dumps(
                        {"supported": False, "reason": "No signal"}
                    ),
                },
            }
            body = {
                "id": "test",
                "model": "chat",
                "object": "chat.completion",
                "created": 1,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [call],
                        },
                    }
                ],
            }
        return httpx.Response(200, json=body, request=request)

    transport = httpx.MockTransport(lambda request: respond(None, request))
    client = httpx.AsyncClient(transport=transport, trust_env=False)
    from functools import partial

    monkeypatch.setattr(
        knowledge,
        "AzureOpenAIEmbeddings",
        partial(knowledge.AzureOpenAIEmbeddings, http_async_client=client),
    )
    monkeypatch.setattr(
        reasoning,
        "AzureChatOpenAI",
        partial(reasoning.AzureChatOpenAI, http_async_client=client),
    )
    assert await knowledge.embeddings().aembed_query("example") == [0.5, 0.25]
    assert not (await reasoning.ask(reasoning.Review, "verify", {}))["supported"]


async def test_github_time_window_and_comparison(monkeypatch):
    import httpx

    async def respond(self, request, **kwargs):
        assert request.method == "GET"
        if request.url.path.endswith("/commits"):
            assert "until" in request.url.params and "since" in request.url.params
            body = [{"sha": c * 40} for c in "ba"]
        elif "/compare/" in request.url.path:
            assert request.url.path.endswith("a" * 40 + "..." + "b" * 40)
            body = {"files": [{"filename": "worker.py"}]}
        else:
            body = {
                "commit": {
                    "committer": {"date": "2026-01-01"},
                    "message": "Fix worker",
                },
                "files": [{"filename": "worker.py", "patch": "+ cache = {}"}],
            }
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", respond)
    monkeypatch.setattr(settings, "demo_mode", False)
    monkeypatch.setattr(settings, "github_repos", "example/service")
    with pytest.raises(ValueError):
        await tools.changes("revoked/service", now())
    rows = await tools.changes("example/service", now())
    assert rows[-1]["text"] == "worker.py" and "cache" in rows[0]["text"]


async def test_demo_search_filters_weak_matches():
    docs = [
        Document(owner="me", id=str(i), name=str(i), chunks=[text])
        for i, text in enumerate(
            ["database connection checkout exhausted", "checkout service"]
        )
    ]
    for wide, expected in [(False, 1), (True, 2)]:
        result = await knowledge.retrieve(
            docs, "me", "database connection checkout exhausted", wide
        )
        assert len(result) == expected
