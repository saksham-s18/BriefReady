"""Hostile input must not tie up a worker. Limits are generous: before the fix, several of
these ran for minutes, so a slow machine will not cause false alarms."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.validation.quantities import parse_quantities

LIMIT = Settings.model_fields["max_brief_chars"].default


@pytest.mark.parametrize("unit", ["1", "1 ", "1,"])
def test_long_digit_runs_are_parsed_quickly(unit) -> None:
    started = time.perf_counter()
    parse_quantities((unit * 3000)[:3000])
    assert time.perf_counter() - started < 1


@pytest.mark.parametrize(
    "unit", ["1 ", "$5 and ", "by March 5 ", "- 5 pages\n", "budget is $5,000. ", "we will not "]
)
def test_largest_allowed_brief_is_analysed_quickly(clean_env, unit) -> None:
    client = TestClient(create_app(Settings(_env_file=None, environment="test")))
    started = time.perf_counter()
    response = client.post(
        "/api/v1/analyses",
        json={"brief": ("we need " + unit * LIMIT)[:LIMIT], "project_type": "web_app"},
    )
    assert response.status_code == 200
    assert time.perf_counter() - started < 8


def test_concurrent_requests_do_not_mix_up_sessions(clean_env) -> None:
    client = TestClient(
        create_app(Settings(_env_file=None, environment="test", max_concurrent_analyses=32))
    )

    def run(pages: int) -> tuple[int, dict]:
        body = {"brief": f"We need a website with {pages} pages."}
        return pages, client.post("/api/v1/analyses", json=body).json()

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(run, range(2, 18)))
    assert len({analysis["analysis_id"] for _, analysis in results}) == 16
    for pages, analysis in results:
        assert analysis["sources"][0]["text"] == f"We need a website with {pages} pages."
        assert analysis["items"][0]["title"].startswith(f"{pages} pages")
