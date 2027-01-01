# OpenFisca Paraguay Data

This package processes Paraguay's EPHC (Encuesta Permanente de Hogares Continua) survey data and generates input files for OpenFisca Paraguay simulations.

## Overview

The package reads quarterly EPHC data from Excel files and creates parquet files compatible with `openfisca-data-manager`, mapping EPHC variables to OpenFisca Paraguay input variables.

## Installation

```bash
cd /home/benjello/projets/openfisca-paraguay-data
pip install -e .
```

## Configuration

The EPHC data file path is configured in `~/.config/openfisca-data-manager/raw_data.ini`:

```ini
[paraguay]
ehpc = /home/benjello/data/paraguay/ephc/3 EPHC_22-I to 25-III.xlsx
```

## Usage

### Command Line

Process the latest quarter:
```bash
python -m openfisca_paraguay_data.builder
```

Process a specific quarter:
```bash
python -m openfisca_paraguay_data.builder --period 2022-Q1
```

Process all available quarters:
```bash
python -m openfisca_paraguay_data.builder --period all
```

### Python API

```python
from openfisca_paraguay_data import (
    get_available_periods,
    get_latest_period,
    get_ephc_data,
    build_input_dataframes,
)

# List available periods
periods = get_available_periods()
print(f"Available periods: {periods}")

# Get latest period
latest = get_latest_period()
print(f"Latest period: {latest}")

# Load EPHC data for a specific period
df = get_ephc_data("2022-Q1")
print(f"Loaded {len(df)} records")

# Build and store input dataframes
input_dfs = build_input_dataframes(period="2022-Q1", store=True)
print(f"Created dataframes for entities: {list(input_dfs.keys())}")
```

## Variable Mappings

The package maps EPHC survey variables to OpenFisca Paraguay input variables:

| EPHC Variable | OpenFisca Variable | Entity | Description |
|---------------|-------------------|--------|-------------|
| P02 | edad | Persona | Age in years |
| P06 | sexo | Persona | Sex (1=Male, 6=Female) |
| B01REC | salario_bruto | Persona | Primary job income (monthly) |
| COD_HOGAR | hogar_id | Hogar | Household identifier |
| P03 | hogar_role | Persona | Relationship to household head |
| FEX | peso | Persona | Population weight |

See `openfisca_paraguay_data/correspondances.py` for the complete mapping.

## Output

The package generates parquet files stored in the openfisca-data-manager data directory (typically `~/.local/share/openfisca-data-manager/ (or the directory set in config.ini)`):

- Collection: `openfisca_paraguay`
- Survey name: `openfisca_paraguay_{period}` (e.g., `openfisca_paraguay_2022-Q1`)
- Entities: `persona`, `hogar`, `familia`

### Lab production (outside `~/data`)

```bash
python -m openfisca_paraguay_data.produire --period 2025-Q3
```

Builds one quarter without touching the data-manager collection and writes, under
`$PUBLIC_POLICY_LABS_DATA` (default `~/.local/share/public-policy-labs`):

    ephc/paraguay-<period>/<YYYYMMDD-HHMM>_<commit>/
        persona_<year>.parquet  hogar_<year>.parquet  familia_<year>.parquet
        fiche.json       # source path, size and SHA256, sheet, package versions and commit, output SHA256, counts
        PROVENANCE.md    # same, in prose, with the limits and the distribution rule

A root under `~/data` is refused (read-only microdata). The source spreadsheet is a transmitted, reworked copy, not an
INE release: the production is for the protected lab (Keycloak) only. The lab adapter
(public-policy-labs/paraguay) reads the latest production of `2025-Q3`.

## Data Structure

### Entities

- **Persona**: Individual-level data (age, sex, income, etc.)
- **Hogar**: Household-level data
- **Familia**: Family-level data (currently same as Hogar)

### Period Format

Periods are identified as `YYYY-QN` where QN is the quarter (Q1-Q4):
- `2022-Q1`: Q1 2022 (January-March)
- `2022-Q2`: Q2 2022 (April-June)
- `2022-Q3`: Q3 2022 (July-September)
- `2022-Q4`: Q4 2022 (October-December)

## Files

- `tools.py`: Functions to load EPHC data from Excel
- `correspondances.py`: Variable mappings between EPHC and OpenFisca Paraguay
- `builder.py`: Main script to process data and generate parquet files
- `__init__.py`: Package initialization and public API

## Next Steps

To use the generated data with OpenFisca Paraguay:

1. Install openfisca-data-manager, openfisca-policy and openfisca-paraguay
2. Run the builder to generate parquet files
3. Use openfisca-policy's scenarios to run simulations

Example:
```python
from openfisca_paraguay_data.survey_scenario import EHPCSurveyScenario

scenario = EHPCSurveyScenario(period=2025)  # built on openfisca_policy's ReformScenario
simulation = scenario.simulation
# Run calculations...
```

## Income columns, weights and limits (EPHC extract `3 EPHC_22-I to 25-III.xlsx`)

* **Weight**: column `FEX.2022` (case varies across sheets, names are upper-cased on load) →
  `peso_persona`; `peso_hogar`/`peso_familia` = household factor (constant within a household).
  The model has no weight variable: they are declared on the tax-benefit-system instance in
  `survey_scenario.py` (`weight_variable_by_entity`), the model is untouched.
* **`B01REC` is an occupation code, not an income.** Wages come from `B16T` (main) and `C11T`
  (secondary): *net* monthly pay of **employees only** (`B12`/`C09` = 1 public, 2 private, 6 domestic).
  Gross-up: ÷(1−9 %) for declared IPS contributors (`B10=1, B11=1`; rate read from the model),
  ÷(1−16 %) for the caja fiscal (`B11=2`; Ley 2345/2003, **to be verified**), none otherwise.
  `salario_imponible_ips` is supplied so that only IPS contributors are assessed.
  Aguinaldo/overtime (`B18*`, `C13*`) and employees abroad (`B12=7`) are left out.
* **Absent from the extract** (module E01…, not in the workbook): income of employers and
  own-account workers (`ingreso_laboral_independiente` is not built), pensions received
  (`tiene_jubilacion`), Tekoporá received, disability, pregnancy, indigenous status, rents/dividends.
* **Interest (decision Q320 a, 29-12-2026)**: when the income module brings household interest, it goes to
  `ingreso_intereses_depositos_exonerados` (Ley 6380/2019, art. 56 num. 12: deposits in banks, finance
  companies, cooperatives and mutuals; exempt, outside the IRP-RGC base; model ≥ 0.8.6), not to
  `ingreso_intereses` (taxed). Limit: the EPHC does not separate deposits from other investments, so interest
  from taxed placements is treated as exempt. Today the extract has no interest at all: the IRP-RGC aggregate
  is unchanged by this rule.
* No person line number in the extract: the person key is the row (`persona_id`).
* `python examples/agregados.py 2025-Q3` prints weighted aggregates of a stored quarter.
