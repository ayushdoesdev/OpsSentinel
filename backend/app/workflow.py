from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import knowledge, reasoning, tools
from .config import settings
from .db import Document, Incident


class State(TypedDict, total=False):
    incident: Incident
    documents: list[Document]
    fixture: dict
    summary: str
    logs: list[dict]
    commits: list[dict]
    matches: list[dict]
    evidence: list[dict]
    hypotheses: list[dict]
    attempt: int
    plan: dict
    report: dict


def build_graph(emit):
    """Build one investigation with a run-scoped durable event sink."""
    graph = StateGraph(State)

    def step(name):
        def register(fn):
            async def node(state: State):
                await emit(name, "running", "Started")
                try:
                    changes, detail = await fn(state)
                except Exception as exc:
                    await emit(
                        name,
                        "failed",
                        f"{type(exc).__name__} · check provider configuration and input",
                    )
                    raise
                await emit(
                    name, "complete", detail, changes if name != "Postmortem" else {}
                )
                return changes

            graph.add_node(name, node)
            return fn

        return register

    @step("Supervisor")
    async def intake(s):
        i = s["incident"]
        return {
            "summary": f"{i.title} · {i.description}",
            "attempt": 0,
        }, "Dispatching three parallel checks"

    @step("Log analysis")
    async def logs(s):
        findings = await tools.analyze_logs.ainvoke({"logs": s["incident"].logs})
        return {
            "logs": findings
        }, f"Log parser · {len(findings)} distinct error or warning groups"

    @step("GitHub")
    async def commits(s):
        i = s["incident"]
        if settings.demo_mode:
            items = (
                [
                    dict(
                        kind="GitHub",
                        source=i.repository + " · " + s["fixture"]["sha"],
                        text=s["fixture"]["diff"],
                    )
                ]
                if s["fixture"]
                else []
            )
        else:
            items = await tools.changes(i.repository, i.created)
        return (
            {"commits": items},
            f"GitHub · {len(items)} change records"
            if i.repository
            else "No repository attached",
        )

    async def lookup(s, wide=False):
        query = (
            s["summary"]
            if not wide
            else " ".join(e["text"][:120] for e in s["logs"]) or s["summary"]
        )
        matches = await knowledge.retrieve(
            s["documents"], s["incident"].owner, query, wide
        )
        return {"matches": matches}, f"Document search · {len(matches)} passages"

    step("Knowledge")(lookup)

    @step("Expand search")
    async def expand(s):
        result, detail = await lookup(s, True)
        return {**result, "attempt": 1}, detail

    @step("Normalize")
    async def normalize(s):
        items = [
            dict(e, id=f"E{i}")
            for i, e in enumerate(s["logs"] + s["commits"] + s["matches"], 1)
        ]
        return {"evidence": items}, f"Indexed {len(items)} sources"

    @step("Root cause")
    async def rank(s):
        hypotheses = await reasoning.rank(s)
        return {"hypotheses": hypotheses}, f"Ranked {len(hypotheses)} hypotheses"

    @step("Verification")
    async def verify(s):
        checked = []
        for claim in s["hypotheses"]:
            review = await reasoning.check(claim, s["evidence"])
            checked.append(
                dict(
                    claim,
                    status="Supported" if review["supported"] else "Unresolved",
                    reason=review["reason"],
                )
            )
        return {
            "hypotheses": checked
        }, f"{sum(c['status'] == 'Supported' for c in checked)} supported by evidence"

    @step("Remediation")
    async def plan(s):
        return {"plan": await reasoning.recommend(s)}, "Prepared operator guidance"

    @step("Postmortem")
    async def report(s):
        i = s["incident"]
        timeline = [i.created.isoformat() + " · Incident detected"] + [
            e["text"][:220]
            for e in sorted(
                s["logs"], key=lambda item: int(item["source"].rsplit("L", 1)[1])
            )[:5]
        ]
        result = dict(
            title=i.title,
            summary=i.description,
            services=i.services,
            timeline=timeline,
            evidence=s["evidence"],
            hypotheses=s["hypotheses"],
            demo=settings.demo_mode,
            **s["plan"],
        )
        return {"report": result}, "Report ready"

    graph.add_edge(START, "Supervisor")
    parallel = ["Log analysis", "GitHub", "Knowledge"]
    for agent in parallel:
        graph.add_edge("Supervisor", agent)
    graph.add_edge(parallel, "Normalize")
    graph.add_edge("Normalize", "Root cause")
    graph.add_edge("Root cause", "Verification")
    graph.add_conditional_edges("Verification", route, ["Expand search", "Remediation"])
    graph.add_edge("Expand search", "Normalize")
    graph.add_edge("Remediation", "Postmortem")
    graph.add_edge("Postmortem", END)
    return graph.compile()


def route(state):
    if not state["attempt"] and not any(
        h["status"] == "Supported" for h in state["hypotheses"]
    ):
        return "Expand search"
    return "Remediation"
