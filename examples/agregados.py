"""Weighted aggregates of a stored EPHC quarter run through openfisca-paraguay.

Usage: uv run python examples/agregados.py 2025-Q3
Reads the stored tables (written by ``python -m openfisca_paraguay_data.builder``),
never writes. Assumption: the quarter's monthly pay is repeated over the 12 months
of the year (needed by the annual IRP variables); no aguinaldo.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from openfisca_paraguay_data.survey_scenario import EHPCSurveyScenario

MONTHS_INPUT = ("salario_bruto", "salario_imponible_ips", "edad")


def aggregates(quarter: str) -> dict:
    """Run the stored quarter through the model and return weighted aggregates."""
    year = int(quarter.split("-", maxsplit=1)[0])
    month = f"{year}-07"
    scenario = EHPCSurveyScenario(
        period=month, survey_name=f"openfisca_paraguay_{quarter}"
    )
    sim = scenario.simulations["baseline"]
    arrays = {v: sim.calculate(v, month) for v in MONTHS_INPUT}
    for m in range(1, 13):
        for name, values in arrays.items():
            if f"{year}-{m:02d}" != month:
                sim.set_input(name, f"{year}-{m:02d}", values)

    w = sim.calculate("peso_persona", month)
    wh = sim.calculate("peso_hogar", month)
    flags = pd.read_parquet(
        _persona_path(quarter),
        columns=[
            "ocupado",
            "asalariado",
            "cotiza_ips",
            "cotiza_caja_fiscal",
            "salario_neto_principal",
            "salario_neto_secundario",
            "salario_no_declarado",
            "trabajo_independiente_sin_ingreso",
            "edad",
        ],
    )

    def total(x):
        return float((np.asarray(x, dtype=float) * w).sum())

    out = {
        "poblacion": float(w.sum()),
        "hogares": float(wh.sum()),
        "poblacion 15+": total(flags["edad"] >= 15),
        "ocupados (PEAA=1, 10+)": total(flags["ocupado"]),
        "ocupados 15+": total(flags["ocupado"] & (flags["edad"] >= 15)),
        "asalariados (B12 1/2/6)": total(flags["asalariado"]),
        "independientes sin ingreso en el archivo": total(
            flags["trabajo_independiente_sin_ingreso"]
        ),
        "asalariados cotizantes IPS (B10=1,B11=1)": total(flags["cotiza_ips"]),
        "asalariados caja fiscal (B11=2)": total(flags["cotiza_caja_fiscal"]),
        "salario no declarado (centinela)": total(flags["salario_no_declarado"]),
        "masa salarial neta mensual (G)": total(
            flags["salario_neto_principal"] + flags["salario_neto_secundario"]
        ),
        "masa salarial bruta mensual (G)": total(arrays["salario_bruto"]),
        "masa imponible IPS mensual (G)": total(arrays["salario_imponible_ips"]),
        "IPS aporte empleado anual (G)": total(
            sim.calculate("ips_aporte_empleado", month)
        )
        * 12,
        "IPS aporte empleador anual (G)": total(
            sim.calculate("ips_aporte_empleador", month)
        )
        * 12,
    }
    irp = sim.calculate("irp_servicios_monto", str(year))
    out["IRP servicios redevables"] = float(w[irp > 0].sum())
    out["IRP servicios monto anual (G)"] = total(irp)
    paam = sim.calculate("paam_monto", month)
    out["PAAM beneficiarios (sin tiene_jubilacion: sobreestimado)"] = float(
        w[paam > 0].sum()
    )
    out["PAAM monto anual (G)"] = total(paam) * 12
    try:
        tk = sim.calculate("tekopora_elegible", month)
        out["Tekopora familias elegibles"] = float(wh[np.asarray(tk, dtype=bool)].sum())
    except Exception as exc:  # noqa: BLE001
        out["Tekopora familias elegibles"] = f"no calculable: {exc}"
    return out


def _persona_path(quarter: str) -> str:
    year = quarter.split("-", 1)[0]
    return str(
        Path.home()
        / "data/openfisca/data_collections/output"
        / f"openfisca_paraguay_{quarter}"
        / f"persona_{year}.parquet"
    )


if __name__ == "__main__":
    print(
        json.dumps(aggregates(sys.argv[1]), indent=1, ensure_ascii=False, default=str)
    )
