import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.routes.datasets import get_repository
from app.core.exceptions import DatasetPlatformError
from app.main import create_app
from app.services import eda
from app.storage.repository import LocalDatasetRepository
from tests.test_cleaning import approve, request, upload


@pytest.fixture()
def client(tmp_path):
    app = create_app()
    repo = LocalDatasetRepository(tmp_path / "datasets")
    app.dependency_overrides[get_repository] = lambda: repo
    return TestClient(app)


def test_distribution_and_exclusions():
    df = pd.DataFrame({"x": [1, 2, 3, 4, np.nan, np.inf], "cat": ["N/A", "Unknown", "N/A", " ", "", None]})
    numeric = eda.distribution(df, "x", 5)
    assert numeric.valid_count == 4 and numeric.excluded_count == 2
    assert sum(b.count for b in numeric.histogram) == 4
    assert numeric.box.median == 2.5
    categorical = eda.distribution(df, "cat", 5)
    assert categorical.valid_count == 3 and categorical.excluded_count == 3
    assert {c.label: c.count for c in categorical.categories} == {"N/A": 2, "Unknown": 1}
    constant = eda.distribution(pd.DataFrame({"x": [4, 4, 4]}), "x", 5)
    assert constant.histogram[0].count == 3 and constant.histogram[0].lower == 4
    empty = eda.distribution(pd.DataFrame({"x": [np.nan]}), "x", 5)
    assert empty.valid_count == 0 and empty.box is None


def test_extreme_histogram():
    data = eda.distribution(pd.DataFrame({"x": [-1e308, 0, 1e308]}), "x", 10)
    assert sum(b.count for b in data.histogram) == 3
    assert all(np.isfinite([b.lower, b.upper]).all() for b in data.histogram)


def test_pairwise_correlation_and_rank_ties():
    df = pd.DataFrame({"x": [1, 2, 3, 4, np.nan], "y": [2, 4, 6, 8, 100], "constant": [5] * 5})
    matrix = eda.correlations(df, ["x", "y", "constant"], "pearson")
    assert matrix.values[0][1] == pytest.approx(1)
    assert matrix.counts[0][1] == 4
    assert matrix.values[0][2] is None
    ranks = eda.correlations(pd.DataFrame({"a": [1, 2, 2, 3], "b": [4, 3, 3, 1]}), None, "spearman")
    assert ranks.values[0][1] == pytest.approx(-1)
    nonlinear = eda.correlations(pd.DataFrame({"a": [1, 2, 3, 4], "b": [1, 2, 4, 100]}), None, "spearman")
    assert nonlinear.values[0][1] == pytest.approx(1)


def test_vif_independent_and_collinear():
    df = pd.DataFrame({"x": [-1, -1, 1, 1], "y": [-1, 1, -1, 1]})
    result = eda.vif(df, None)
    assert all(v.value == pytest.approx(1) for v in result.values)
    result = eda.vif(df.assign(z=df.x * 2), None)
    assert result.values[0].status == "collinear"
    assert result.values[2].status == "collinear"
    assert result.values[1].value == pytest.approx(1)
    assert eda.vif(df.iloc[:2], None).values[0].status == "insufficient_rows"
    assert eda.vif(pd.DataFrame({"a": [1, 2, 3, 4], "b": [1] * 4}), None).values[1].status == "constant"


def test_numeric_relation_reproducible_significance():
    df = pd.DataFrame({"x": np.arange(12), "y": np.arange(12) * 2})
    result = eda.relationship(df, "x", "y", "pearson")
    assert result.effect == pytest.approx(1)
    assert result.test.p_value <= 0.01 and result.test.permutations == 999
    assert result.test == eda.relationship(df, "x", "y", "pearson").test
    assert len(result.points) == 12
    constant = eda.relationship(df.assign(y=1), "x", "y", "pearson")
    assert constant.effect is None and constant.test.p_value is None


def test_grouped_welch_and_anova():
    df = pd.DataFrame({"value": [1, 2, 3, 4, 10, 11, 12, 13], "group": ["A"] * 4 + ["B"] * 4})
    result = eda.relationship(df, "value", "group", "pearson")
    assert result.test.name == "Welch t statistic"
    assert result.test.statistic == pytest.approx(-9 / np.sqrt(5 / 6))
    assert result.effect > 0.9 and result.test.p_value < 0.05
    assert [g.mean for g in result.groups] == pytest.approx([2.5, 11.5])
    df = pd.DataFrame({"v": [1, 2, 3, 4, 10, 11, 12, 13, 20, 21, 22, 23], "g": ["A"] * 4 + ["B"] * 4 + ["C"] * 4})
    result = eda.relationship(df, "g", "v", "pearson")
    assert result.test.name == "One-way ANOVA F statistic"
    assert result.test.p_value < 0.05 and len(result.groups) == 3
    assert result.numeric_column == "v"


def test_contingency_and_cramers_v():
    df = pd.DataFrame({"x": ["A"] * 10 + ["B"] * 10, "y": ["c"] * 10 + ["d"] * 10})
    result = eda.relationship(df, "x", "y", "pearson")
    assert result.contingency == [[10, 0], [0, 10]]
    assert result.effect == pytest.approx(1)
    assert result.test.statistic == pytest.approx(20)
    assert result.test.p_value <= 0.01
    empty = eda.relationship(pd.DataFrame({"x": ["a"], "y": [None]}), "x", "y", "pearson")
    assert empty.valid_count == 0 and empty.test.p_value is None


def test_bounded_results_and_validation():
    df = pd.DataFrame({"x": np.arange(10_001), "y": np.arange(10_001)})
    result = eda.relationship(df, "x", "y", "pearson")
    assert len(result.points) == 500 and result.valid_count == 10_001
    assert result.test.p_value is None and result.effect == pytest.approx(1)
    with pytest.raises(DatasetPlatformError):
        eda.relationship(df, "x", "x", "pearson")
    with pytest.raises(DatasetPlatformError):
        eda.relationship(pd.DataFrame({"x": np.arange(21), "y": [str(i) for i in range(21)]}), "x", "y", "pearson")
    with pytest.raises(DatasetPlatformError):
        eda.correlations(df, ["x", "x"], "pearson")


def test_api_original_cleaned_revision_and_validation(client):
    dataset_id = upload(client, b"x,y,cat\n1,2,A\n3,6,B\n,4,A\n5,10,B\n")
    base = f"/api/v1/datasets/{dataset_id}"
    path = base + "/eda"
    original = client.get(path).json()
    assert original["row_count"] == 4
    assert client.get(path + "/distribution", params={"column": "x"}).json()["valid_count"] == 3
    clean = client.get(base + "/cleaning").json()
    _, state = approve(client, base + "/cleaning", request(clean, "fill_mean", "x"))
    cleaned = client.get(path, params={"source": "cleaned"}).json()
    assert cleaned["revision"] == state["recipe"]["revision"]
    assert client.get(path + "/distribution", params={"source": "cleaned", "column": "x"}).json()["valid_count"] == 4
    assert client.get(path + "/distribution", params={"column": "x", "revision": original["revision"]}).status_code == 409
    assert client.get(path + "/distribution", params={"column": "bad"}).status_code == 400
    assert client.get(path + "/distribution", params={"column": "x", "bins": 100}).status_code == 422
    assert client.get(path + "/correlations", params=[("columns", "x"), ("columns", "y")]).status_code == 200
    assert client.get(path + "/vif", params=[("columns", "x"), ("columns", "y")]).status_code == 200
    assert client.get(path + "/relationship", params={"x": "x", "y": "y"}).status_code == 200


def test_ml_eda_training_only_for_both_sources(client):
    dataset_id = upload(client, b"x,y,target\n1,2,0\n2,4,1\n3,6,0\n4,8,1\n5,10,0\n6,12,1\n")
    base = f"/api/v1/datasets/{dataset_id}"
    clean = client.get(base + "/cleaning").json()
    _, state = approve(client, base + "/cleaning", request(clean, "standard_scale", "x", {"mode": "ml", "target": "target", "train_percent": 70}))
    train = pd.read_csv(io.StringIO(client.get(base + "/cleaning/export?partition=train").text))
    for source in ("original", "cleaned"):
        overview = client.get(base + "/eda", params={"source": source}).json()
        assert overview["training_only"] and overview["row_count"] == state["train_rows"]
        response = client.get(base + "/eda/relationship", params={"source": source, "x": "x", "y": "y"})
        assert response.status_code == 200, response.text
        assert sorted(p[1] for p in response.json()["points"]) == sorted(train.y.tolist())
        assert response.json()["valid_count"] == len(train)


def test_excel_eda_sheet_isolation(client):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"x": [1, 2]}).to_excel(writer, sheet_name="One", index=False)
        pd.DataFrame({"y": [3, 4, 5]}).to_excel(writer, sheet_name="Two", index=False)
    dataset_id = upload(client, buffer.getvalue(), "book.xlsx")
    path = f"/api/v1/datasets/{dataset_id}/eda"
    assert client.get(path, params={"sheet_name": "One"}).json()["row_count"] == 2
    assert client.get(path, params={"sheet_name": "Two"}).json()["columns"][0]["name"] == "y"
    assert client.get(path, params={"sheet_name": "Wrong"}).status_code == 400
