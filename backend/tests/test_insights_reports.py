import io
import json
from zipfile import ZipFile

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.routes.datasets import get_repository
from app.core.config import settings
from app.main import create_app
from app.services import insights
from app.storage.repository import LocalDatasetRepository
from tests.test_cleaning import approve, request, upload


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", None)
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    app = create_app()
    repo = LocalDatasetRepository(tmp_path / "datasets")
    app.dependency_overrides[get_repository] = lambda: repo
    return TestClient(app)


def test_verified_findings_and_source(client):
    raw = b"x,y,cat\n" + b"".join(
        f"{i},{i * 2},{'A' if i % 2 else 'B'}\n".encode() for i in range(1, 16)
    ) + b",32,A\n"
    dataset_id = upload(client, raw)
    base = f"/api/v1/datasets/{dataset_id}"
    original = client.get(base + "/insights").json()
    assert original["missing_cells"] == 1
    assert original["ranking"] == "local" and not original["ai_available"]
    assert original["correlation_columns_analyzed"] == 2
    quality = next(f for f in original["findings"] if f["category"] == "Completeness")
    assert quality["affected_records"] == 1
    relation = next(f for f in original["findings"] if f["category"] == "Association")
    assert relation["coefficient"] == pytest.approx(1) and relation["complete_pairs"] == 15
    cleaning = client.get(base + "/cleaning").json()
    _, cleaned = approve(client, base + "/cleaning", request(cleaning, "fill_median", "x"))
    after = client.get(base + "/insights", params={"source": "cleaned"}).json()
    assert after["missing_cells"] == 0 and after["revision"] == cleaned["recipe"]["revision"]
    assert client.get(base + "/insights").json()["missing_cells"] == 1


def test_ai_consent_and_privacy(client, monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("test-only"))
    dataset_id = upload(client, b"PRIVATE_COLUMN,city\n1,PRIVATE_VALUE\n,OTHER_SECRET\n3,PRIVATE_VALUE\n")
    base = f"/api/v1/datasets/{dataset_id}/insights"
    report = client.get(base).json()
    assert report["ai_available"]
    calls = []

    def rank(candidates):
        calls.append(candidates)
        assert "PRIVATE_COLUMN" not in json.dumps(candidates)
        assert "PRIVATE_VALUE" not in json.dumps(candidates)
        assert "OTHER_SECRET" not in json.dumps(candidates)
        assert "test-only" not in json.dumps(candidates)
        return [item["id"] for item in reversed(candidates)]

    monkeypatch.setattr(insights, "gemini_rank", rank)
    assert client.post(base + "/prioritize", json={"revision": report["revision"]}).status_code == 422
    assert client.post(base + "/prioritize", json={
        "revision": report["revision"], "approved": False,
    }).status_code == 422
    assert client.post(base + "/prioritize", json={
        "revision": "stale", "approved": True,
    }).status_code == 409
    assert not calls
    response = client.post(base + "/prioritize", json={"revision": report["revision"], "approved": True})
    assert response.status_code == 200, response.text
    ranked = response.json()
    assert ranked["ranking"] == "gemini" and ranked["model"] == settings.llm_model
    assert ranked["findings"] == list(reversed(report["findings"]))
    assert len(calls) == 1


def test_invalid_provider_and_no_key_are_safe(client, monkeypatch):
    dataset_id = upload(client, b"x,y\n1,a\n,a\n3,b\n")
    path = f"/api/v1/datasets/{dataset_id}/insights"
    report = client.get(path).json()

    def forbidden(_):
        pytest.fail("Provider must never be reached without a key.")

    monkeypatch.setattr(insights, "gemini_rank", forbidden)
    payload = {"revision": report["revision"], "approved": True}
    assert client.post(path + "/prioritize", json=payload).json()["ranking"] == "local"
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("secret"))

    def malformed(_):
        return ["invented", "invented"]

    monkeypatch.setattr(insights, "gemini_rank", malformed)
    result = client.post(path + "/prioritize", json=payload).json()
    assert result["ranking"] == "local" and result["warning"]
    assert result["findings"] == report["findings"]

    def failure(_):
        raise OSError("secret provider error")

    monkeypatch.setattr(insights, "gemini_rank", failure)
    result = client.post(path + "/prioritize", json=payload).json()
    assert "secret" not in json.dumps(result)
    assert result["findings"] == report["findings"]


def test_gemini_transport_contract(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_model", "gemini-test")
    candidates = [{"id": "Q1", "affected_records": 2}]
    calls = []

    class FakeResponse:
        status = 200

        def read(self, limit):
            assert limit == 65_537
            content = {"candidates": [{"content": {"parts": [
                {"text": json.dumps({"ordered_ids": ["Q1"]})}
            ]}}]}
            return json.dumps(content).encode()

    class FakeConnection:
        def __init__(self, host, timeout):
            assert host == "generativelanguage.googleapis.com" and timeout == 20

        def request(self, method, path, body, headers):
            calls.append((method, path, json.loads(body), headers))
            assert headers["x-goog-api-key"] == "test-key"

        def getresponse(self):
            return FakeResponse()

        def close(self):
            pass

    monkeypatch.setattr(insights.http.client, "HTTPSConnection", FakeConnection)
    assert insights.gemini_rank(candidates) == ["Q1"]
    assert calls[0][0:2] == ("POST", "/v1beta/models/gemini-test:generateContent")
    assert "Q1" in calls[0][2]["contents"][0]["parts"][0]["text"]
    assert "test-key" not in json.dumps(calls[0][2])


def test_reports_zip_consistent_cleaned_and_original(client, tmp_path):
    raw = b"x,cat\n1,A\n3,B\n,A\n"
    dataset_id = upload(client, raw)
    base = f"/api/v1/datasets/{dataset_id}"
    report = client.get(base + "/insights").json()
    cleaning = client.get(base + "/cleaning").json()
    _, state = approve(client, base + "/cleaning", request(cleaning, "fill_mean", "x"))
    assert client.get(base + "/reports", params={"revision": report["revision"]}).status_code == 409
    params = {"source": "cleaned", "revision": state["recipe"]["revision"]}
    response = client.get(base + "/reports", params={**params, "format": "zip"})
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip"
    assert "attachment" in response.headers["content-disposition"]
    with ZipFile(io.BytesIO(response.content)) as archive:
        assert set(archive.namelist()) == {
            "manifest.json", "data.csv", "report.html", "profile.json", "insights.json", "recipe.json",
        }
        manifest = json.loads(archive.read("manifest.json"))
        profile = json.loads(archive.read("profile.json"))
        evidence = json.loads(archive.read("insights.json"))
        recipe = json.loads(archive.read("recipe.json"))
        frame = pd.read_csv(archive.open("data.csv"))
        assert frame.x.tolist() == [1, 3, 2]
        assert profile["profile"]["missing_cells"] == 0
        assert manifest["revision"] == recipe["revision"] == evidence["revision"] == params["revision"]
        assert manifest["rows"] == 3 and not manifest["training_only"]
        assert b"Dataset intelligence report" in archive.read("report.html")
    original = client.get(base + "/reports", params={"format": "csv"})
    assert pd.read_csv(io.StringIO(original.text)).x.isna().sum() == 1
    assert (tmp_path / "datasets" / dataset_id / "raw" / "test.csv").read_bytes() == raw


def test_html_escapes_untrusted_column_and_filename(client):
    dataset_id = upload(client, b"<script>alert(1)</script>,x\nA,1\nB,2\n", "<img>.csv")
    response = client.get(f"/api/v1/datasets/{dataset_id}/reports")
    assert response.status_code == 200
    assert "<script>alert(1)</script>" not in response.text and "<img>" not in response.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
    assert "Content-Security-Policy" in response.text
    assert response.headers["cache-control"] == "no-store"


def test_training_only_insights_and_reports(client):
    dataset_id = upload(client, b"x,y,target\n1,2,0\n2,4,1\n3,6,0\n4,8,1\n5,10,0\n6,12,1\n")
    base = f"/api/v1/datasets/{dataset_id}"
    current = client.get(base + "/cleaning").json()
    _, state = approve(client, base + "/cleaning", request(
        current, "standard_scale", "x", {"mode": "ml", "target": "target", "train_percent": 70},
    ))
    train = pd.read_csv(io.StringIO(client.get(base + "/cleaning/export?partition=train").text))
    for source in ("original", "cleaned"):
        report = client.get(base + "/insights", params={"source": source}).json()
        assert report["training_only"] and report["row_count"] == state["train_rows"]
        response = client.get(base + "/reports", params={"source": source, "format": "csv"})
        assert response.status_code == 200 and "-train.csv" in response.headers["content-disposition"]
        actual = pd.read_csv(io.StringIO(response.text))
        assert sorted(actual.y.tolist()) == sorted(train.y.tolist())
        zip_response = client.get(base + "/reports", params={"source": source, "format": "zip"})
        with ZipFile(io.BytesIO(zip_response.content)) as archive:
            assert json.loads(archive.read("manifest.json"))["training_only"]
            assert len(pd.read_csv(archive.open("data.csv"))) == len(train)


def test_excel_reports_use_requested_sheet(client):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"first": [1, 2]}).to_excel(writer, sheet_name="One", index=False)
        pd.DataFrame({"second": [3, 4, 5]}).to_excel(writer, sheet_name="Two", index=False)
    dataset_id = upload(client, buffer.getvalue(), "book.xlsx")
    base = f"/api/v1/datasets/{dataset_id}"
    assert client.get(base + "/insights", params={"sheet_name": "Two"}).json()["row_count"] == 3
    result = client.get(base + "/reports", params={"sheet_name": "Two", "format": "csv"})
    assert pd.read_csv(io.StringIO(result.text)).second.tolist() == [3, 4, 5]
    assert client.get(base + "/reports", params={"sheet_name": "Wrong"}).status_code == 400
