# OpenFisca Paraguay Data - Examples

This directory contains example scripts demonstrating how to use the Paraguay EPHC survey data with OpenFisca.

## Key Difference from Tax Administration Data

**Important**: Unlike tax administration data, the EPHC survey data only provides **input variables**. There are no pre-calculated tax/benefit outputs to compare against. All fiscal calculations are performed by OpenFisca during simulation.

## Prerequisites

Before running the examples, ensure you have:

1. **Configured the data path** in `~/.config/openfisca-data-manager/raw_data.ini`:

```ini
[paraguay]
ehpc = /home/benjello/projets/openfisca-paraguay/drive-download-20260117T220600Z-3-001/3 EPHC_22-I to 25-III.xlsx
```

2. **Installed the package**:

```bash
cd /home/benjello/projets/openfisca-paraguay-data
pip install -e .
```

3. **Built the input dataframes**:

```bash
python -m openfisca_paraguay_data.builder --period all --store
```

## Examples

### 1. Run Survey Scenario (`run_scenario.py`)

This script demonstrates the complete workflow for survey data:
- Loading EPHC survey data (inputs only)
- Creating a survey scenario
- Running OpenFisca simulations to calculate tax and benefit variables
- Analyzing the calculated results

**Usage:**

```bash
# Run with latest available period
python examples/run_scenario.py

# Run with specific year (will use Q3 by default)
python examples/run_scenario.py 2025
```

**What it does:**
1. Loads EPHC survey data for the specified period
2. Creates an `EHPCSurveyScenario` instance
3. Uses OpenFisca to calculate tax and benefit variables
4. Produces descriptive statistics on inputs and calculated outputs

### 2. Using the Survey Scenario in Your Code

You can create your own analysis scripts:

```python
from openfisca_paraguay import ParaguayTaxBenefitSystem
from openfisca_paraguay_data.input_data_builder.builder import build_survey_data
from openfisca_paraguay_data.survey_scenario import EHPCSurveyScenario

# Load survey data (inputs only)
tbs = ParaguayTaxBenefitSystem()
input_df = build_survey_data(tbs=tbs, period=2025)

# Create scenario
scenario = EHPCSurveyScenario(period=2025)

# Access the simulation
simulation = scenario.simulation

# Calculate tax/benefit variables
impuesto_renta = simulation.calculate('impuesto_renta', '2025-3')
subsidio_familiar = simulation.calculate('subsidio_familiar', '2025-3')

# Analyze results...
```

## Data Structure

The EPHC data is organized by quarter:
- **2022**: Q1-Q4 (~15,000-17,400 records per quarter)
- **2023**: Q1-Q4 (~13,400-16,800 records per quarter)
- **2024**: Q1-Q4 (~13,400-16,400 records per quarter)
- **2025**: Q1-Q3 (~13,200-13,600 records per quarter)

## Entities

The Paraguay tax-benefit system uses three entities:
- **persona** (individual): Each person in the survey
- **hogar** (household): Household-level variables
- **familia** (family): Family-level variables (currently same as hogar)

## Available Variables

See `EPHC_survey_analysis.md` in the project root for a complete list of survey variables and their types.

### Survey Input Variables (examples):
- **Demographics**: `edad` (age), `sexo` (sex), `estado_civil` (marital status)
- **Employment**: Labor status, occupation, industry, hours worked
- **Income**: Wages, self-employment income, transfers
- **Household**: Household composition, dwelling characteristics

### Calculated Variables (examples):
These are calculated by OpenFisca based on the survey inputs:
- **Taxes**: `impuesto_renta` (income tax), `iva_pagado` (VAT paid)
- **Benefits**: `subsidio_familiar` (family allowance), etc.

## Workflow

```
EPHC Survey Data (Excel)
         ↓
   [builder.py]
         ↓
Input DataFrames (persona, hogar, familia)
         ↓
   [survey_scenario.py]
         ↓
OpenFisca Simulation
         ↓
Calculated Tax/Benefit Variables
```

## Troubleshooting

### FileNotFoundError: Configuration file not found

Create the configuration file:
```bash
mkdir -p ~/.config/openfisca-data-manager
cat > ~/.config/openfisca-data-manager/raw_data.ini << EOF
[paraguay]
ehpc = /path/to/your/EPHC_data.xlsx
EOF
```

### ModuleNotFoundError: No module named 'openfisca_paraguay'

Install OpenFisca Paraguay:
```bash
pip install openfisca-paraguay
```

### Variable not found in tax-benefit system

Check available variables:
```python
from openfisca_paraguay import ParaguayTaxBenefitSystem
tbs = ParaguayTaxBenefitSystem()
print(list(tbs.variables.keys()))
```

### ImportError: cannot import name 'build_survey_data'

Make sure you've installed the package in development mode:
```bash
cd /home/benjello/projets/openfisca-paraguay-data
pip install -e .
```

## Further Reading

- [OpenFisca Data Manager](https://github.com/openfisca/openfisca-data-manager)
- [OpenFisca Core Documentation](https://openfisca.org/doc/)
- [Paraguay Tax-Benefit System](https://github.com/openfisca/openfisca-paraguay)
