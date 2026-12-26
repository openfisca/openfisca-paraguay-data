"""Tests of the EPHC loader on a small synthetic quarter (no survey file needed)."""

import pandas as pd
import pytest

import openfisca_paraguay_data
from openfisca_paraguay_data import builder, tools
from openfisca_paraguay_data.correspondances import (
    get_input_variables_by_entity,
    map_hogar_role,
)


def fake_ephc(period):
    # Two households: the first has a head and a child, the second a lone head.
    return pd.DataFrame(
        {
            "COD_HOGAR": ["A", "A", "B"],
            "P02": [45, 12, 70],
            "P03": [1, 3, 1],
            "P06": [1, 6, 6],
            "B01REC": [3_000_000.0, 0.0, 1_500_000.0],
            "FEX": [100.0, 100.0, 250.0],
        }
    )


def test_public_api():
    for name in [
        "build_input_dataframes",
        "get_ephc_data",
        "get_available_periods",
        "get_latest_period",
    ]:
        assert callable(getattr(openfisca_paraguay_data, name))


def test_correspondances():
    assert map_hogar_role(1) == "jefe"
    assert map_hogar_role(3) == "miembro"
    assert ("P02", "edad") in get_input_variables_by_entity()["persona"]


@pytest.mark.parametrize(
    ("period", "sheet"),
    [("2024-Q3", "24-III"), ("24-1", "24-I"), ("2022-Q4", "22-IV")],
)
def test_period_to_sheet_name(period, sheet):
    assert tools.period_to_sheet_name(period) == sheet


def test_period_to_openfisca():
    assert tools.period_to_openfisca("2024-Q3") == "2024"


def test_build_input_dataframes(monkeypatch):
    monkeypatch.setattr(builder, "get_ephc_data", fake_ephc)
    dataframes = builder.build_input_dataframes(period="2024-Q3", store=False)
    persona = dataframes["persona"]
    assert len(persona) == 3
    assert persona["edad"].tolist() == [45, 12, 70]
    assert persona["salario_bruto"].tolist() == [3_000_000.0, 0.0, 1_500_000.0]
    assert persona["hogar_id"].tolist() == [0, 0, 1]
    assert persona["hogar_role"].tolist() == ["jefe", "miembro", "jefe"]
    assert len(dataframes["hogar"]) == 2
    assert dataframes["hogar"]["cod_hogar"].tolist() == ["A", "B"]


def test_hogar_ids_match_persona(monkeypatch):
    # The household table must keep the numeric ids the persons point to.
    monkeypatch.setattr(builder, "get_ephc_data", fake_ephc)
    dataframes = builder.build_input_dataframes(period="2024-Q3", store=False)
    assert sorted(dataframes["hogar"]["hogar_id"]) == sorted(
        set(dataframes["persona"]["hogar_id"])
    )
