import io
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.routes.datasets import get_repository
from app.main import create_app
from app.storage.repository import LocalDatasetRepository


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    app = create_app()
    repo = LocalDatasetRepository(tmp_path / "datasets")
    app.dependency_overrides[get_repository] = lambda: repo
    return TestClient(app)


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_upload_csv_list_get_and_paginate_preview(client: TestClient, tmp_path: Path) -> None:
    csv_bytes = (
        b"order_id,region,revenue,order_date,priority\n"
        b"101,North,250.50,2025-01-01,true\n"
        b"102,South,,2025-01-02,false\n"
        b"103,North,180.00,2025-01-03,true\n"
        b"104,West,420.75,2025-01-04,false\n"
    )

    upload_resp = client.post(
        "/api/v1/datasets/upload?preview_limit=2",
        files={"file": ("orders.csv", csv_bytes, "text/csv")},
    )
    assert upload_resp.status_code == 201
    payload = upload_resp.json()

    meta = payload["dataset"]
    assert meta["original_filename"] == "orders.csv"
    assert meta["file_format"] == "csv"
    assert meta["row_count"] == 4
    assert meta["column_count"] == 5

    # Verify original raw file was preserved byte-for-byte
    dataset_id = meta["dataset_id"]
    raw_file = tmp_path / "datasets" / dataset_id / "raw" / "orders.csv"
    assert raw_file.exists()
    assert raw_file.read_bytes() == csv_bytes

    # Initial preview slice
    preview = payload["preview"]
    assert len(preview["rows"]) == 2
    assert preview["rows"][1]["revenue"] is None

    # Paginated second slice
    page2 = client.get(f"/api/v1/datasets/{dataset_id}/preview?offset=2&limit=2")
    assert page2.status_code == 200
    assert len(page2.json()["rows"]) == 2
    assert page2.json()["rows"][0]["order_id"] == 103

    # List & metadata endpoints
    listed = client.get("/api/v1/datasets")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["dataset_id"] == dataset_id

    fetched = client.get(f"/api/v1/datasets/{dataset_id}")
    assert fetched.status_code == 200
    assert fetched.json()["row_count"] == 4


def test_upload_excel_and_switch_sheet(client: TestClient) -> None:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame({"sku": ["A1", "A2"], "qty": [10, 20]}).to_excel(
            writer, sheet_name="Inventory", index=False
        )
        pd.DataFrame({"country": ["IN", "US", "DE"], "users": [120, 340, 95]}).to_excel(
            writer, sheet_name="Users", index=False
        )

    upload_resp = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "workbook.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload_resp.status_code == 201
    data = upload_resp.json()
    dataset_id = data["dataset"]["dataset_id"]
    assert data["dataset"]["active_sheet"] == "Inventory"
    assert data["dataset"]["sheet_names"] == ["Inventory", "Users"]
    before = client.get(f"/api/v1/datasets/{dataset_id}/profile").json()
    assert before["active_sheet"] == "Inventory"
    assert before["row_count"] == 2

    switch_resp = client.post(
        f"/api/v1/datasets/{dataset_id}/sheet",
        json={"sheet_name": "Users"},
    )
    assert switch_resp.status_code == 200
    switched = switch_resp.json()
    assert switched["dataset"]["active_sheet"] == "Users"
    assert switched["dataset"]["row_count"] == 3
    assert [c["name"] for c in switched["dataset"]["columns"]] == ["country", "users"]
    after = client.get(f"/api/v1/datasets/{dataset_id}/profile").json()
    assert after["active_sheet"] == "Users"
    assert after["row_count"] == 3


def test_upload_rejects_bad_extension_and_empty_file(client: TestClient) -> None:
    bad_ext = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 415
    assert bad_ext.json()["error"]["code"] == "unsupported_file_type"

    empty_file = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_file.status_code == 400
    assert empty_file.json()["error"]["code"] == "empty_dataset"


def test_profile_uses_full_dataset_and_preserves_raw(client: TestClient, tmp_path: Path) -> None:
    raw = b"amount,region\n1,North\n1,North\n2, South \n,\n"
    result = client.post(
        "/api/v1/datasets/upload?preview_limit=1",
        files={"file": ("profile.csv", raw, "text/csv")},
    )
    assert result.status_code == 201
    dataset_id = result.json()["dataset"]["dataset_id"]
    response = client.get(f"/api/v1/datasets/{dataset_id}/profile")
    assert response.status_code == 200
    profile = response.json()
    assert profile["row_count"] == 4
    assert profile["missing_cells"] == 2
    assert profile["duplicate_rows"] == 1
    assert profile["whitespace_cells"] == 1
    assert profile["quality_score"] == 78.75
    assert (tmp_path / "datasets" / dataset_id / "raw" / "profile.csv").read_bytes() == raw
    assert client.get("/api/v1/datasets/not-found/profile").status_code == 404
