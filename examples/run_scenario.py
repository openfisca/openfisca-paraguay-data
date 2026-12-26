"""Example script to run a survey scenario with Paraguay EPHC data.

This script demonstrates how to:
1. Load EPHC survey data (inputs only - no target outputs)
2. Create a survey scenario
3. Run OpenFisca simulations to calculate tax and benefit variables
4. Extract and analyze results
"""

import logging
import sys

import pandas as pd
from openfisca_paraguay import ParaguayTaxBenefitSystem

from openfisca_paraguay_data.input_data_builder.builder import build_annual_survey_data
from openfisca_paraguay_data.survey_scenario import EHPCSurveyScenario

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_survey_scenario(period: int = 2025):
    """Run a survey scenario with Paraguay EPHC data.

    Note: Unlike tax administration data, survey data only provides inputs.
    All tax and benefit calculations are performed by OpenFisca.

    Args:
        period: Year to simulate (e.g., 2025)
    """
    logger.info(f"Running EPHC Survey Scenario for period {period}")

    # Step 1: Build input dataframes from survey

    logger.info("\nStep 1: Loading EPHC survey data")
    logger.info("Note: Survey data provides only inputs, not target outputs.")
    logger.info("All tax/benefit calculations will be done by OpenFisca.")

    tbs = ParaguayTaxBenefitSystem()

    # Use annual survey data (all quarters combined)
    # Don't store to avoid config issues, inject directly
    input_df = build_annual_survey_data(tbs=tbs, year=period, store=False)

    # Display summary
    logger.info("\nSurvey input data:")
    for entity, df in input_df.items():
        logger.info(f"  {entity}: {len(df)} records, {len(df.columns)} columns")
        logger.info(f"    Sample variables: {df.columns.tolist()[:10]}")

    # Step 2: Create scenario
    logger.info("\nStep 2: Creating EPHC survey scenario")

    # Pass input dataframes directly to scenario
    # Use '2024-01' as simulation period for all stacked quarters (to satisfy monthly variables)
    simulation_period = f"{period}-01"
    scenario = EHPCSurveyScenario(period=simulation_period, input_dataframes=input_df)
    logger.info(f"Scenario created for simulation period {simulation_period}")

    # Step 3: Access simulation and calculate variables
    logger.info("\nStep 3: Running OpenFisca calculations")

    simulation = scenario.create_simulation()
    logger.info(f"Simulation ready with {simulation.persons.count} persons")

    # Get available variables
    available_vars = list(tbs.variables.keys())
    logger.info(f"\nTax-benefit system has {len(available_vars)} variables")

    # Try to calculate some common variables
    period_str = simulation_period
    results = {}

    # Example variables to calculate (adjust based on actual Paraguay model)
    vars_to_calculate = [
        "edad",  # age
        "sexo",  # sex
        "salario_bruto",  # gross salary
        # Add more Paraguay-specific variables here
    ]

    logger.info(f"\nCalculating variables for period {period_str}:")
    for var_name in vars_to_calculate:
        if var_name in tbs.variables:
            try:
                values = simulation.calculate(var_name, period_str)
                results[var_name] = values
                logger.info(f"  ✓ {var_name}: calculated {len(values)} values")
            except Exception as e:  # noqa: BLE001 — report and continue with the other variables
                logger.warning(f"  ✗ {var_name}: {e}")
        else:
            logger.debug(f"  - {var_name}: not in tax-benefit system")

    # Step 4: Analyze results
    logger.info("\nStep 4: Analyzing calculated results")

    for var_name, values in results.items():
        non_null = values[values != 0]  # Exclude default values
        if len(non_null) > 0:
            logger.info(f"\n{var_name}:")
            logger.info(f"  Non-zero count: {len(non_null):,}")
            logger.info(f"  Mean: {non_null.mean():.2f}")
            logger.info(f"  Median: {pd.Series(non_null).median():.2f}")
            logger.info(f"  Min: {non_null.min()}")
            logger.info(f"  Max: {non_null.max()}")

    return scenario, input_df, results


def compute_aggregate_statistics(input_df: dict[str, pd.DataFrame]):
    """Compute aggregate statistics on survey input data.

    Args:
        input_df: Dictionary of input dataframes by entity
    """
    logger.info("\n%s", "=" * 60)
    logger.info("Survey Data Statistics")
    logger.info("-" * 60)

    if "persona" in input_df:
        persona_df = input_df["persona"]

        logger.info(f"\nTotal individuals: {len(persona_df):,}")
        logger.info(f"Total households: {persona_df['hogar_id'].nunique():,}")

        # Analyze numeric variables
        numeric_cols = persona_df.select_dtypes(include="number").columns
        logger.info(f"\nNumeric variables: {len(numeric_cols)}")

        for col in numeric_cols[:10]:  # First 10 numeric variables
            values = persona_df[col].dropna()
            if len(values) > 0 and values.std() > 0:  # Skip constants
                logger.info(f"\n  {col}:")
                logger.info(f"    Count: {len(values):,}")
                logger.info(f"    Mean: {values.mean():.2f}")
                logger.info(f"    Std: {values.std():.2f}")


if __name__ == "__main__":
    # Get period from command line if provided
    period = int(sys.argv[1]) if len(sys.argv) > 1 else 2025

    # Run survey scenario
    try:
        scenario, input_df, results = run_survey_scenario(period=period)
        logger.info("\n✓ Scenario completed successfully")
    except Exception:
        logger.exception("Error running scenario")
        raise

    # Compute aggregate statistics
    try:
        compute_aggregate_statistics(input_df)
        logger.info("\n✓ Statistics computed successfully")
    except Exception:
        logger.exception("\n✗ Error computing statistics")
        raise

    logger.info("\nAll operations completed successfully.")
