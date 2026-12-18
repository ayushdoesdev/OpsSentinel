import re
from datetime import UTC, timedelta

import httpx
from langchain_core.tools import tool

from .config import settings


@tool
def analyze_logs(logs: str) -> list[dict]:
    """Group repeated error signatures while retaining the first line as evidence."""
    groups = {}
    for i, line in enumerate(logs.splitlines(), 1):
        if not re.search(
            r"error|fail|panic|fatal|exception|warn|oom|timeout|5\d\d\b",
            line,
            re.IGNORECASE,
        ):
            continue
        signature = re.sub(
            r"\b(?:request_id|trace_id|pid)=\S+",
            "",
            re.sub(r"^\S*T\d\d:\S+\s+", "", line),
        ).strip()[:200]
        if signature in groups:
            groups[signature]["count"] += 1
        elif len(groups) < 500:
            groups[signature] = dict(
                kind="Log", source=f"application.log · L{i}", text=line[:800], count=1
            )
    return sorted(groups.values(), key=lambda e: e["count"], reverse=True)[:12]


async def changes(repo, when):
    if not repo:
        return []
    if repo not in settings.repositories or not re.fullmatch(
        r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+", repo
    ):
        raise ValueError("Repository is no longer allowed")
    headers = {"Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = "Bearer " + settings.github_token
    when = when.replace(tzinfo=when.tzinfo or UTC)
    async with httpx.AsyncClient(
        base_url=f"https://api.github.com/repos/{repo}/", headers=headers, timeout=12
    ) as client:

        async def get(path, **params):
            response = await client.get(path, params=params)
            response.raise_for_status()
            return response.json()

        commits = await get(
            "commits",
            until=when.isoformat(),
            since=(when - timedelta(hours=48)).isoformat(),
            per_page=5,
        )
        findings = []
        for entry in commits:
            sha = entry["sha"]
            commit = await get("commits/" + sha)
            meta = commit["commit"]
            files = "\n".join(
                f["filename"] + " " + f.get("patch", "")[:220]
                for f in commit["files"][:4]
            )
            findings.append(
                dict(
                    kind="GitHub",
                    source=f"{repo} · {sha[:8]}",
                    text=f"{meta['committer']['date']} {meta['message'][:140]}\n{files}",
                )
            )
        if len(commits) > 1:
            pair = commits[-1]["sha"] + "..." + commits[0]["sha"]
            diff = await get("compare/" + pair)
            findings.append(
                dict(
                    kind="GitHub",
                    source="Comparison · " + pair[:8] + "…" + pair[-40:-32],
                    text=", ".join(f["filename"] for f in diff.get("files", [])[:20])
                    or "No changed files",
                )
            )
        return findings
