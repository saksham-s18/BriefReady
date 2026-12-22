"""Tests for the transparent checklist and firewall rules endpoints."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _client() -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, environment="test")))


def test_list_rules_returns_all_project_types_and_firewall_rules() -> None:
    client = _client()
    response = client.get("/api/v1/rules")
    assert response.status_code == 200
    body = response.json()
    types = {entry["project_type"] for entry in body["project_types"]}
    assert types == {"website", "branding", "web_app"}
    for entry in body["project_types"]:
        assert entry["rule_count"] == len(entry["rules"])
        assert entry["rule_count"] >= 10
    rule_ids = {rule["id"] for rule in body["firewall_rules"]}
    assert {"EV-01", "EV-02", "SEM-03", "QTY-01", "CON-01", "CON-02"} <= rule_ids


def test_get_project_rules_returns_specific_checklist() -> None:
    client = _client()
    response = client.get("/api/v1/rules/website")
    assert response.status_code == 200
    body = response.json()
    assert body["project_type"] == "website"
    assert body["rule_count"] == len(body["rules"])
    assert any(rule["id"] == "WEB-PAGES" for rule in body["rules"])


def test_get_project_rules_unknown_type_returns_404() -> None:
    client = _client()
    response = client.get("/api/v1/rules/mobile_game")
    assert response.status_code == 404
    assert response.json()["code"] == "project_type_not_found"
