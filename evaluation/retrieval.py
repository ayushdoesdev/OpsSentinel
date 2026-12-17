"""Score retrieved runbook IDs in a fresh demo workspace against fixture labels."""

import asyncio
import json
import sys
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, Request, build_opener
from ragas import SingleTurnSample
from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall


async def main(url):
    client = build_opener(HTTPCookieProcessor(CookieJar()))

    def read(path, data=None):
        with client.open(
            Request(url + "/api/" + path, data=data, headers={"X-Ops": "1"}), timeout=60
        ) as response:
            return json.load(response)

    if not read("config")["demo"]:
        raise ValueError("Only demo endpoints are supported")
    read("demo", b"")
    fixtures = json.loads(
        (Path(__file__).parents[1] / "demo/scenarios.json").read_text()
    )
    expected = {item["title"]: item["service"] + ".md" for item in fixtures.values()}
    for run in read("runs"):
        report = read("runs/" + run["id"])["result"]
        sample = SingleTurnSample(
            reference_context_ids=[expected[report["title"]]],
            retrieved_context_ids=[
                e["source"].split(" · ")[0]
                for e in report["evidence"]
                if e["kind"] == "Knowledge"
            ],
        )
        for metric in [IDBasedContextPrecision(), IDBasedContextRecall()]:
            print(report["title"], metric.name, await metric.single_turn_ascore(sample))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
