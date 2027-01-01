"""Production d'une vague pour le lab (LAB-23) : fiche, empreintes, refus de ~/data. Sans données réelles."""

import datetime as dt
import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from openfisca_paraguay_data import produire as module


def test_feuille_de():
    assert module.feuille_de("2025-Q3") == "25-III"
    assert module.feuille_de("2022-Q1") == "22-I"
    assert module.feuille_de("2024-Q4") == "24-IV"


def test_racine_sous_data_refusee():
    with pytest.raises(ValueError, match="lecture seule"):
        module.racine_des_sorties(Path.home() / "data" / "x")


def test_produire(tmp_path, monkeypatch):
    source = tmp_path / "ephc.xlsx"
    source.write_bytes(b"tableur")
    tables = {
        "persona": pd.DataFrame({"persona_id": [0, 1], "peso_persona": [100.0, 250.0]}),
        "hogar": pd.DataFrame({"hogar_id": [0], "peso_hogar": [100.0]}),
        "familia": pd.DataFrame({"familia_id": [0], "peso_familia": [100.0]}),
    }
    monkeypatch.setattr(module, "build_input_dataframes", lambda **_: tables)
    monkeypatch.setattr(module, "get_ephc_file_path", lambda: source)
    monkeypatch.setattr(module, "commit_du_paquet", lambda: "abc1234")

    dossier = module.produire(
        "2025-Q3", tmp_path / "sorties", dt.datetime(2027, 1, 1, 12, 0, tzinfo=dt.UTC)
    )

    assert dossier == tmp_path / "sorties/ephc/paraguay-2025-Q3/20270101-1200_abc1234"
    fiche = json.loads((dossier / "fiche.json").read_text())
    assert set(fiche["sorties"]) == {
        "persona_2025.parquet",
        "hogar_2025.parquet",
        "familia_2025.parquet",
    }
    for nom, empreinte in fiche["sorties"].items():
        assert hashlib.sha256((dossier / nom).read_bytes()).hexdigest() == empreinte
    assert fiche["source"]["sha256"] == hashlib.sha256(b"tableur").hexdigest()
    assert fiche["source"]["feuille"] == "25-III"
    assert fiche["effectifs"] == {"persona": 2, "hogar": 1, "familia": 1}
    assert fiche["population_ponderee_persona"] == 350
    assert "lab PROTÉGÉ" in (dossier / "PROVENANCE.md").read_text()
    with pytest.raises(FileExistsError):
        module.produire(
            "2025-Q3",
            tmp_path / "sorties",
            dt.datetime(2027, 1, 1, 12, 0, tzinfo=dt.UTC),
        )
