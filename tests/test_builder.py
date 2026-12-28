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
            "B12": [2, None, 1],
            "B10": [1, None, 1],
            "B11": [1, None, 2],
            "B16T": [2_730_000.0, None, 1_260_000.0],
            "C09": [None, None, 4],
            "C11T": [None, None, 99999999999.0],
            "PEAA": [1, 3, 1],
            "FEX.2022": [100.0, 100.0, 250.0],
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
    # household 1: private employee contributing to IPS, net 2 730 000 -> gross 3 000 000
    # household 2: public employee on the caja fiscal (16 %), net 1 260 000 -> 1 500 000
    assert persona["salario_bruto"].round().tolist() == [3_000_000, 0, 1_500_000]
    assert persona["salario_imponible_ips"].round().tolist() == [3_000_000, 0, 0]
    assert persona["cotiza_ips"].tolist() == [True, False, False]
    assert persona["cotiza_caja_fiscal"].tolist() == [False, False, True]
    assert persona["peso_persona"].tolist() == [100.0, 100.0, 250.0]
    assert dataframes["hogar"]["peso_hogar"].tolist() == [100.0, 250.0]
    assert dataframes["hogar"]["n_personas"].tolist() == [2, 1]
    assert dataframes["familia"]["peso_familia"].tolist() == [100.0, 250.0]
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


def test_b01rec_is_not_an_income(monkeypatch):
    # B01REC is the occupation code: it must never feed salario_bruto.
    def with_code(period):
        df = fake_ephc(period)
        df["B01REC"] = [999_999, 1, 2]
        return df

    monkeypatch.setattr(builder, "get_ephc_data", with_code)
    persona = builder.build_input_dataframes(period="2024-Q3", store=False)["persona"]
    assert persona["salario_bruto"].round().tolist() == [3_000_000, 0, 1_500_000]


def test_undeclared_sentinel_is_not_a_wage(monkeypatch):
    def sentinel(period):
        df = fake_ephc(period)
        df.loc[0, "B16T"] = 99999999999.0
        return df

    monkeypatch.setattr(builder, "get_ephc_data", sentinel)
    persona = builder.build_input_dataframes(period="2024-Q3", store=False)["persona"]
    assert persona["salario_bruto"].iloc[0] == 0
    assert persona["salario_no_declarado"].tolist() == [True, False, False]


def test_column_names_are_case_normalised(monkeypatch):
    monkeypatch.setattr(tools, "get_ephc_file_path", lambda: "x.xlsx")
    monkeypatch.setattr(
        pd,
        "read_excel",
        lambda *_args, **_kwargs: pd.DataFrame({"fex.2022": [1.0], " P02": [3]}),
    )
    assert list(tools.get_ephc_data("2024-Q1").columns) == ["FEX.2022", "P02"]
