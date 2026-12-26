"""Input data builder for Paraguay EPHC survey data.

This module provides functions to build input dataframes from EPHC survey data
for use with OpenFisca Paraguay. Unlike tax administration data, survey data
does not contain target outputs to compare against.
"""

import logging

import pandas as pd
from openfisca_paraguay import ParaguayTaxBenefitSystem
from openfisca_data_manager.core.input_data import set_table_in_survey

from openfisca_paraguay_data.builder import build_input_dataframes
from openfisca_paraguay_data.tools import get_latest_period, get_available_periods

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def build_survey_data(
    tbs: ParaguayTaxBenefitSystem | None = None,
    period: int | str | None = None,
    store: bool = True,
) -> dict[str, pd.DataFrame]:
    """Build input dataframes from EPHC survey data.

    Unlike tax administration data, survey data only provides inputs.
    There are no target outputs to compare against. All tax and benefit
    calculations will be performed by OpenFisca.

    Args:
        tbs: The Paraguay tax-benefit system instance (optional, for validation)
        period: The period (year-quarter) to process (e.g., '2024-Q3').
                If None, uses the latest available period.
                If int, assumes Q3 of that year.
        store: Whether to store the dataframes as parquet files

    Returns:
        Dictionary of input dataframes by entity (persona, hogar, familia)
    """
    # Convert period to string format if integer
    if period is None:
        period_str = get_latest_period()
        logger.info(f"No period specified, using latest: {period_str}")
    elif isinstance(period, int):
        # Assume Q3 for integer year
        period_str = f"{period}-Q3"
        logger.info(f"Converting year {period} to period {period_str}")
    else:
        period_str = str(period)

    logger.info(f"Building survey input dataframes for period {period_str}")

    # Build input dataframes using existing builder
    input_dataframe_by_entity = build_input_dataframes(period=period_str, store=store)

    # Log summary
    logger.info("Survey data loaded:")
    for entity, df in input_dataframe_by_entity.items():
        logger.info(f"  {entity}: {len(df)} records, {len(df.columns)} columns")

    # Validate variables against tax-benefit system if provided
    if tbs is not None:
        logger.info("\nValidating variables against tax-benefit system:")
        tbs_variables = set(tbs.variables.keys())

        for entity, df in input_dataframe_by_entity.items():
            # Get data columns (exclude IDs and role indices)
            data_cols = [
                c
                for c in df.columns
                if not (
                    c.endswith("_id") or c.endswith("_index") or c.endswith("_role")
                )
            ]

            # Check which variables are in TBS
            in_tbs = [c for c in data_cols if c in tbs_variables]
            not_in_tbs = [c for c in data_cols if c not in tbs_variables]

            logger.info(f"  {entity}:")
            logger.info(f"    Variables in TBS: {len(in_tbs)}")
            if not_in_tbs:
                logger.debug(f"    Not in TBS: {not_in_tbs}")

    return input_dataframe_by_entity


def build_annual_survey_data(
    tbs: ParaguayTaxBenefitSystem | None = None,
    year: int | None = None,
    store: bool = True,
) -> dict[str, pd.DataFrame]:
    """Build input dataframes from all quarters of a year.

    This function loads all 4 quarters (Q1-Q4) of a given year and combines them
    into annual dataframes. The quarterly data is kept as-is and will be dispatched
    to monthly periods during simulation if needed.

    Args:
        tbs: The Paraguay tax-benefit system instance (optional, for validation)
        year: The year to process (e.g., 2024). If None, uses latest year.
        store: Whether to store the dataframes as parquet files

    Returns:
        Dictionary of input dataframes by entity with all quarters combined
    """
    # Determine year
    if year is None:
        latest_period = get_latest_period()
        year = int(latest_period.split("-")[0])
        logger.info(f"No year specified, using latest: {year}")

    logger.info(f"Building annual survey data for year {year}")

    # Get all available periods for this year
    all_periods = get_available_periods()
    year_periods = [p for p in all_periods if p.startswith(f"{year}-Q")]

    if not year_periods:
        raise ValueError(f"No data found for year {year}")

    logger.info(f"Found {len(year_periods)} quarters: {year_periods}")

    # Load each quarter
    quarterly_data = {}
    for period in year_periods:
        logger.info(f"\nLoading {period}...")
        quarter_data = build_input_dataframes(period=period, store=False)
        quarterly_data[period] = quarter_data

    # Combine quarters for each entity
    combined_data = {}

    for entity in ["persona", "hogar", "familia"]:
        entity_dfs = []

        for period in year_periods:
            df = quarterly_data[period][entity].copy()
            # Add quarter information
            quarter_num = period.split("-Q")[1]
            df["quarter"] = int(quarter_num)
            df["period"] = period
            entity_dfs.append(df)

        # Concatenate all quarters
        combined_df = pd.concat(entity_dfs, ignore_index=True)

        # Reassign IDs to ensure uniqueness across quarters
        if entity == "persona":
            combined_df["persona_id"] = range(len(combined_df))
        elif entity == "hogar":
            # Create unique hogar_id across quarters
            combined_df["hogar_id"] = combined_df.groupby(
                ["hogar_id", "quarter"]
            ).ngroup()
        elif entity == "familia":
            # Create unique familia_id across quarters
            combined_df["familia_id"] = combined_df.groupby(
                ["familia_id", "quarter"]
            ).ngroup()

        combined_data[entity] = combined_df
        logger.info(
            f"{entity}: {len(combined_df)} total records from {len(year_periods)} quarters"
        )

    # Store if requested
    if store:
        logger.info(f"\nStoring annual data for year {year}")

        openfisca_period = str(year)  # Annual period

        for entity, df in combined_data.items():
            set_table_in_survey(
                input_dataframe=df,
                entity=entity,
                period=openfisca_period,
                collection="openfisca_paraguay",
                survey_name=f"openfisca_paraguay_{year}",
                source_format="parquet",
            )
            logger.info(f"  Stored {entity} table")

    # Validate if TBS provided
    if tbs is not None:
        logger.info("\nValidating variables against tax-benefit system:")
        tbs_variables = set(tbs.variables.keys())

        for entity, df in combined_data.items():
            data_cols = [
                c
                for c in df.columns
                if not (
                    c.endswith("_id")
                    or c.endswith("_index")
                    or c.endswith("_role")
                    or c in ["quarter", "period"]
                )
            ]
            in_tbs = [c for c in data_cols if c in tbs_variables]
            logger.info(f"  {entity}: {len(in_tbs)} variables in TBS")

    return combined_data


# Alias for compatibility with examples
def build_input_output_dataframes(
    tbs: ParaguayTaxBenefitSystem,
    period: int | str | None = None,
    store: bool = True,
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Build input dataframes from EPHC survey data.

    Note: This function returns the same dataframes for both input and output
    for compatibility with code expecting the (input, output) tuple pattern.
    However, for survey data, there are no pre-calculated outputs - all
    calculations will be done by OpenFisca during simulation.

    Args:
        tbs: The Paraguay tax-benefit system instance
        period: The period to process
        store: Whether to store the dataframes

    Returns:
        Tuple of (input_dataframes, empty_output_dataframes)
        The output dataframes only contain entity IDs for reference.
    """
    logger.info(
        "Note: Survey data has no target outputs. All calculations will be done by OpenFisca."
    )

    input_df = build_survey_data(tbs=tbs, period=period, store=store)

    # Create minimal output dataframes with just IDs for compatibility
    output_df = {}
    for entity, df in input_df.items():
        if entity == "persona":
            output_df[entity] = df[["persona_id", "hogar_id", "familia_id"]].copy()
        elif entity == "hogar":
            output_df[entity] = df[["hogar_id"]].copy()
        elif entity == "familia":
            output_df[entity] = df[["familia_id"]].copy()

    return input_df, output_df
