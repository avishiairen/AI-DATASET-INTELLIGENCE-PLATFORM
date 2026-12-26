import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.routes.datasets import get_repository
from app.core.exceptions import DatasetPlatformError
from app.main import create_app
from app.schemas.cleaning import FitConfig, Operation
from app.services.cleaning import split_training, transform
from app.storage.repository import LocalDatasetRepository


@pytest.fixture()
def client(tmp_path):
    app = create_app()
    repo = LocalDatasetRepository(tmp_path / "datasets")
    app.dependency_overrides[get_repository] = lambda: repo
    return TestClient(app)

ANALYSIS = FitConfig()


def step(frame, method, column=None, value=None, config=ANALYSIS, training=None):
    return transform(
        frame, Operation(method=method, column=column, value=value), config,
        frame.index if training is None else training,
    )


def test_missing_and_duplicates():
    frame = pd.DataFrame({"x": [1.0, 3.0, np.nan, 3.0], "label": ["N/A", "Unknown", " ", "Unknown"]})
    filled, change = step(frame, "fill_mean", "x")
    assert filled.x.tolist() == pytest.approx([1, 3, 7 / 3, 3])
    assert change.affected_rows == 1
    filled, _ = step(filled, "fill_constant", "label", "Other")
    assert filled.label.tolist() == ["N/A", "Unknown", "Other", "Unknown"]
    deduped, change = step(filled, "drop_duplicates")
    assert len(deduped) == 3 and change.rows_removed == 1
    assert frame.x.isna().sum() == 1
    assert frame.label.iloc[2] == " "
    dropped, _ = step(frame, "drop_missing", "label")
    assert list(dropped.index) == [0, 1, 3]


def test_text_types_and_invalid_values():
    frame = pd.DataFrame({"odd name": [" A ", None, "B"], "num": ["1", "bad", "inf"],
                          "date": ["2024-01-01", "no", "2024-03-01"]})
    trimmed, _ = step(frame, "trim", "odd name")
    lower, _ = step(trimmed, "lowercase", "odd name")
    assert lower["odd name"].iloc[0] == "a" and pd.isna(lower["odd name"].iloc[1])
    converted, change = step(frame, "to_number", "num")
    assert converted.num.iloc[0] == 1 and converted.num.isna().sum() == 2
    assert "2 non-missing" in change.details
    dates, _ = step(frame, "to_datetime", "date", "%Y-%m-%d")
    assert dates.date.isna().sum() == 1 and dates.date.iloc[0].year == 2024
    text, _ = step(converted, "to_text", "num")
    assert isinstance(text.num.iloc[0], str) and pd.isna(text.num.iloc[1])


def test_iqr_outlier_treatment():
    frame = pd.DataFrame({"x": [1, 2, 3, 4, 100]})
    capped, change = step(frame, "cap_outliers", "x")
    assert capped.x.tolist() == [1, 2, 3, 4, 7]
    assert change.affected_rows == 1
    removed, _ = step(frame, "remove_outliers", "x")
    assert removed.x.tolist() == [1, 2, 3, 4]
    with pytest.raises(DatasetPlatformError):
        step(pd.DataFrame({"x": [1, 1, 1, 1]}), "cap_outliers", "x")


def test_ml_fit_train_only_and_unknown_category():
    frame = pd.DataFrame({"x": [1.0, 3.0, np.nan, 100.0], "category": ["a", "b", "new", None],
                          "target": [0, 1, 0, 1]})
    config = FitConfig(mode="ml", target="target")
    train = pd.Index([0, 1])
    filled, _ = step(frame, "fill_mean", "x", config=config, training=train)
    assert filled.x.tolist() == [1, 3, 2, 100]
    scaled, _ = step(filled, "standard_scale", "x", config=config, training=train)
    assert scaled.x.tolist() == [-1, 1, 0, 98]
    scaled, _ = step(filled, "minmax_scale", "x", config=config, training=train)
    assert scaled.x.tolist() == [0, 1, 0.5, 49.5]
    encoded, _ = step(frame, "one_hot", "category", config=config, training=train)
    assert list(encoded.columns) == ["x", "target", "category__a", "category__b", "category__missing"]
    assert encoded.iloc[2, 2:].tolist() == [0, 0, 0]
    assert encoded.iloc[3, 2:].tolist() == [0, 0, 1]
    with pytest.raises(DatasetPlatformError):
        step(frame, "fill_mode", "target", config=config, training=train)
    with pytest.raises(DatasetPlatformError):
        step(frame, "drop_duplicates", config=config, training=train)


def test_mode_median_and_validation():
    frame = pd.DataFrame({"x": [1.0, 2, 11, np.nan], "cat": ["a", "b", "b", None]})
    median, _ = step(frame, "fill_median", "x")
    assert median.x.iloc[3] == 2
    mode, _ = step(frame, "fill_mode", "cat")
    assert mode.cat.iloc[3] == "b"
    for method, col, data in [
        ("fill_mean", "x", pd.DataFrame({"x": [np.nan]})),
        ("standard_scale", "x", pd.DataFrame({"x": [1, 1]})),
        ("drop_missing", "x", pd.DataFrame({"x": [None]})),
        ("one_hot", "x", pd.DataFrame({"x": [str(i) for i in range(51)]})),
        ("one_hot", "cat", pd.DataFrame({"cat": ["a", "b"], "cat__a": [1, 2]})),
        ("cap_outliers", "x", pd.DataFrame({"x": [1, 2, np.inf, 4]})),
    ]:
        with pytest.raises(DatasetPlatformError):
            step(data, method, col)


def test_split_groups_are_stable_and_target_independent():
    frame = pd.DataFrame({"x": [1, 1, 2, 3, 4, 5], "target": [1, 0, 0, 1, 1, 0]})
    config = FitConfig(mode="ml", target="target")
    train = split_training(frame, config)
    assert len(train) and len(train) < len(frame)
    assert (0 in train) == (1 in train)
    assert train.equals(split_training(frame.assign(target=99), config))


def upload(client: TestClient, raw: bytes, name="test.csv"):
    response = client.post("/api/v1/datasets/upload", files={"file": (name, raw)})
    assert response.status_code == 201, response.text
    return response.json()["dataset"]["dataset_id"]


def request(state, method, column=None, config=None, value=None):
    return {
        "revision": state["recipe"]["revision"],
        "config": config or {"mode": "analysis"},
        "operation": {"method": method, "column": column, "value": value},
    }


def approve(client: TestClient, path, payload):
    preview = client.post(path + "/preview", json=payload)
    assert preview.status_code == 200, preview.text
    response = client.post(path + "/apply", json={**payload, "token": preview.json()["token"], "approved": True})
    assert response.status_code == 200, response.text
    return preview.json(), response.json()


def test_api_preview_apply_stale_reset_and_raw_preservation(client: TestClient, tmp_path):
    raw = b"x,category\n1,A\n3,B\n,A\n3,B\n"
    dataset_id = upload(client, raw)
    base = f"/api/v1/datasets/{dataset_id}"
    path = base + "/cleaning"
    state = client.get(path).json()
    payload = request(state, "fill_median", "x")
    preview = client.post(path + "/preview", json=payload)
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data["before"]["missing_cells"] == 1
    assert data["after"]["missing_cells"] == 0
    assert client.get(path).json()["recipe"]["history"] == []
    assert client.post(path + "/apply", json={**payload, "token": data["token"]}).status_code == 422
    assert client.post(path + "/apply", json={**payload, "token": "forged", "approved": True}).status_code == 409
    applied = client.post(path + "/apply", json={**payload, "token": data["token"], "approved": True})
    assert applied.status_code == 200, applied.text
    state = applied.json()
    assert client.get(path).json() == state
    assert client.post(path + "/apply", json={**payload, "token": data["token"], "approved": True}).status_code == 409
    _, cleaned = approve(client, path, request(state, "drop_duplicates"))
    assert cleaned["current"]["row_count"] == 3
    assert len(cleaned["recipe"]["history"]) == 2
    exported = client.get(path + "/export")
    assert exported.status_code == 200 and "attachment" in exported.headers["content-disposition"]
    assert len(pd.read_csv(io.StringIO(exported.text))) == 3
    assert client.get(base + "/profile").json()["missing_cells"] == 1
    assert (tmp_path / "datasets" / dataset_id / "raw" / "test.csv").read_bytes() == raw
    reset = client.post(path + "/reset", json={"revision": cleaned["recipe"]["revision"], "approved": True})
    assert reset.status_code == 200
    assert reset.json()["current"]["missing_cells"] == 1
    assert reset.json()["recipe"]["history"] == []


def test_ml_api_separate_exports(client: TestClient):
    raw = b"x,cat,target\n1,a,0\n2,a,1\n3,b,0\n4,b,1\n5,c,0\n6,c,1\n"
    dataset_id = upload(client, raw)
    path = f"/api/v1/datasets/{dataset_id}/cleaning"
    state = client.get(path).json()
    config = {"mode": "ml", "target": "target", "train_percent": 70}
    _, state = approve(client, path, request(state, "standard_scale", "x", config))
    assert state["current"]["row_count"] == state["train_rows"]
    assert state["train_rows"] + state["holdout_rows"] == 6
    _, state = approve(client, path, request(state, "one_hot", "cat", config))
    assert client.get(path + "/export").status_code == 400
    train = pd.read_csv(io.StringIO(client.get(path + "/export?partition=train").text))
    holdout = pd.read_csv(io.StringIO(client.get(path + "/export?partition=holdout").text))
    assert train.columns.tolist() == holdout.columns.tolist()
    assert len(train) + len(holdout) == 6
    assert train.x.mean() == pytest.approx(0, abs=1e-12)
    assert train.x.std(ddof=0) == pytest.approx(1)
    assert sorted([*train.target, *holdout.target]) == [0, 0, 0, 1, 1, 1]
    changed = request(state, "minmax_scale", "x", {"mode": "analysis"})
    assert client.post(path + "/preview", json=changed).status_code == 400


def test_excel_sheet_recipes_are_independent(client: TestClient):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"x": [1, 3, None], "label": ["a", "b", "c"]}).to_excel(writer, sheet_name="First", index=False)
        pd.DataFrame({"x": [10, 20]}).to_excel(writer, sheet_name="Second", index=False)
    dataset_id = upload(client, buffer.getvalue(), "book.xlsx")
    path = f"/api/v1/datasets/{dataset_id}/cleaning"
    state = client.get(path + "?sheet_name=First").json()
    payload = request(state, "fill_mean", "x")
    preview = client.post(path + "/preview?sheet_name=First", json=payload).json()
    assert client.post(path + "/apply?sheet_name=Second", json={**payload, "token": preview["token"], "approved": True}).status_code == 409
    applied = client.post(path + "/apply?sheet_name=First", json={**payload, "token": preview["token"], "approved": True})
    assert applied.status_code == 200, applied.text
    assert client.get(path + "?sheet_name=Second").json()["recipe"]["history"] == []
    assert client.get(path + "?sheet_name=First").json()["current"]["missing_cells"] == 0
