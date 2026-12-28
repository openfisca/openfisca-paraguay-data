"""Labour-income columns derived from the EPHC (quarterly, INE) — documented imputations.

What the EPHC file ``3 EPHC_22-I to 25-III.xlsx`` really contains (dictionary
``definicion de variables de la EPHC.docx`` + questionnaire 3Q 2025):

* ``B01REC`` / ``C01REC`` are the **occupation codes** (main / secondary), not incomes.
* ``B16G/U/D/T`` : last **net** payment of the main occupation (net of the IPS or
  fiscal-fund contribution), unit of time, days, **monthly total** (``B16T``).
  Asked to **employees only** (``B12`` = 1 public, 2 private, 6 domestic, 7 abroad).
* ``C11G/U/D/T`` : same for the secondary occupation (``C09`` = status).
* ``B10`` (contributes to a retirement fund?), ``B11`` (which fund: 1 IPS, 2 caja
  fiscal, 3 bank, 4 municipal, 5 private, 6 other); ``C07``/``C08`` same for the
  secondary job.
* Employers (``B12`` = 3) and own-account workers (``B12`` = 4) have **no income in
  this file**: their income is in the household/individual income module (E01…),
  which is NOT in the workbook. ``ingreso_laboral_independiente`` is therefore not
  built. Likewise pensions/retirement received (``tiene_jubilacion``), Tekoporá
  received, disability, pregnancy and indigenous status are absent.
* ``99999999999`` is the "not declared" sentinel of the monetary columns.
"""

import numpy as np
import pandas as pd

# Statuses B12 / C09 that are paid employment in Paraguay (7 = employee abroad: excluded)
ASALARIADO_CODES = (1, 2, 6)
SENTINEL_AMOUNT = 1e10  # amounts >= this are the 99999999999 "not declared" code

# Employee contribution rate to the caja fiscal (public employees, B11 == 2).
# Source: Ley 2345/2003 (employee 16 %) — NOT read in the model repo; to be verified.
# The IPS employee rate is taken from the model parameter (0.09, Ley 98/1992).
TASA_EMPLEADO_CAJA_FISCAL = 0.16
TASA_EMPLEADO_IPS = 0.09  # fallback; the model parameter is authoritative


def _amount(series: pd.Series) -> pd.Series:
    """Monetary column → float, sentinel / missing → NaN."""
    values = pd.to_numeric(series, errors="coerce")
    return values.where(values < SENTINEL_AMOUNT)


def _col(df: pd.DataFrame, name: str) -> pd.Series:
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce")
    return pd.Series(np.nan, index=df.index)


def _job(df, status, amount, contributes, fund, tasa_ips):
    """Net monthly pay, IPS/caja flags and gross-up for one occupation."""
    status = _col(df, status)
    employee = status.isin(ASALARIADO_CODES)
    net = (
        _amount(df[amount])
        if amount in df.columns
        else pd.Series(np.nan, index=df.index)
    )
    declared = employee & net.notna()
    net = net.where(declared, 0.0).fillna(0.0)
    cot = _col(df, contributes) == 1
    fondo = _col(df, fund)
    ips = employee & cot & (fondo == 1)
    caja = employee & cot & (fondo == 2)
    divisor = 1.0 - np.where(
        ips, tasa_ips, np.where(caja, TASA_EMPLEADO_CAJA_FISCAL, 0.0)
    )
    gross = net / divisor
    return {
        "employee": employee,
        "net": net,
        "gross": gross,
        "ips": ips,
        "caja": caja,
        "undeclared": employee & ~declared,
        "abroad": status == 7,
    }


def labour_income_columns(
    df: pd.DataFrame, tasa_ips: float = TASA_EMPLEADO_IPS
) -> dict:
    """Persona-level labour columns from raw EPHC columns (see module docstring).

    ``salario_bruto`` = main + secondary employee pay, net pay grossed up by the
    employee contribution when the worker declares contributing (IPS 9 %, caja fiscal
    16 %); otherwise net = gross. ``salario_imponible_ips`` (a model variable with a
    formula = salario_bruto) is overridden so that only declared IPS contributors are
    assessed — otherwise informal wages would be charged IPS by the model.
    Overtime/commissions (``B18AG``) and aguinaldo (``B18BG``) are not included.
    """
    main = _job(df, "B12", "B16T", "B10", "B11", tasa_ips)
    sec = _job(df, "C09", "C11T", "C07", "C08", tasa_ips)
    gross_main_ips = main["gross"].where(main["ips"], 0.0)
    gross_sec_ips = sec["gross"].where(sec["ips"], 0.0)
    ocupado = _col(df, "PEAA") == 1
    return {
        "ocupado": ocupado.to_numpy(),
        "asalariado": (main["employee"] | sec["employee"]).to_numpy(),
        "asalariado_principal": main["employee"].to_numpy(),
        "cotiza_ips": (main["ips"] | sec["ips"]).to_numpy(),
        "cotiza_caja_fiscal": (main["caja"] | sec["caja"]).to_numpy(),
        "salario_neto_principal": main["net"].to_numpy(),
        "salario_neto_secundario": sec["net"].to_numpy(),
        "salario_bruto": (main["gross"] + sec["gross"]).to_numpy(),
        "salario_imponible_ips": (gross_main_ips + gross_sec_ips).to_numpy(),
        "salario_no_declarado": (main["undeclared"] | sec["undeclared"]).to_numpy(),
        "trabajo_independiente_sin_ingreso": _col(df, "B12").isin((3, 4)).to_numpy(),
    }
