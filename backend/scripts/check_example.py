"""Run the bundled sample requests end to end and check the promises made to the user.

Exit code 1 if any promise is broken. Uses fixture mode: no key, no network.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.llm.fixture import SAMPLES


def check(client: TestClient, sample) -> list[str]:
    analysis = client.post("/api/v1/analyses", json={"brief": sample.brief}).json()
    url = f"/api/v1/analyses/{analysis['analysis_id']}"
    items = analysis["items"]
    text = sample.brief.encode("utf-16-le")
    confirmed = [i for i in items if i["classification"] == "CONFIRMED"]
    before = client.get(f"{url}/brief").json()
    for item in confirmed:
        body = {"review_status": "APPROVED", "revision": item["revision"]}
        client.post(f"{url}/items/{item['id']}/review", json=body).raise_for_status()
    after = client.get(f"{url}/brief").json()
    agreed = {entry["item_id"] for entry in after["confirmed"] + after["excluded"]}

    print(f"\n{sample.title}: {analysis['readiness']['summary']}")
    for item in items:
        rules = ", ".join(finding["rule_id"] for finding in item["findings"])
        print(f"  {item['classification']:<10} {item['title']:<42} {rules}")
    print(f"  First question: {analysis['questions'][0]['text']}")

    promises = {
        "project type is recognised": analysis["project_type"]["value"] == sample.project_type,
        "evidence offsets match the original text": all(
            text[e["start"] * 2 : e["end"] * 2].decode("utf-16-le") == e["quote"]
            for i in items
            for e in i["evidence"]
        ),
        "every unclear item says why": all(
            i["findings"] for i in items if i["classification"] == "UNCLEAR"
        ),
        "nothing is agreed before review": not before["confirmed"] and not before["excluded"],
        "only approved, confirmed items are agreed": agreed == {i["id"] for i in confirmed},
    }
    return [name for name, kept in promises.items() if not kept]


def main() -> int:
    client = TestClient(create_app(Settings(_env_file=None, environment="test")))
    broken = {sample.id: check(client, sample) for sample in SAMPLES}
    for sample_id, names in broken.items():
        for name in names:
            print(f"BROKEN {sample_id}: {name}")
    print("\nAll promises kept." if not any(broken.values()) else "\nFailed.")
    return int(any(broken.values()))


if __name__ == "__main__":
    sys.exit(main())
