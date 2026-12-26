"""Input data builder for Paraguay EPHC survey data.

This module provides functions to build input and output dataframes
from EPHC survey data for use with OpenFisca Paraguay.
"""

import logging
from pathlib import Path

import pandas as pd
from openfisca_paraguay import ParaguayTaxBenefitSystem
from openfisca_data_manager.core.input_data import set_table_in_survey

from openfisca_paraguay_data.builder import build_input_dataframes
from openfisca_paraguay_data.tools import get_available_periods, get_latest_period

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def build_input_output_dataframes(
    tbs: ParaguayTaxBenefitSystem,
    period: int | None = None,
    store: bool = True,
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Build input and output dataframes for each entity from EPHC survey data.

    This function creates two sets of dataframes:
    - Input dataframes: contain variables that are inputs to the tax-benefit system
    - Output dataframes: contain variables that are calculated by the tax-benefit system

    Args:
        tbs: The Paraguay tax-benefit system instance
        period: The period (year-quarter) to process (e.g., '2025-3').
                If None, uses the latest available period.
        store: Whether to store the dataframes as parquet files

    Returns:
        A tuple containing:
        - input_dataframe_by_entity: Dictionary of input dataframes by entity
        - output_dataframe_by_entity: Dictionary of output dataframes by entity
    """
    # Convert period to string format if integer
    if period is None:
        period_str = get_latest_period()
        logger.info(f"No period specified, using latest: {period_str}")
    elif isinstance(period, int):
        # Assume Q3 for integer year
        period_str = f"{period}-3"
        logger.info(f"Converting year {period} to period {period_str}")
    else:
        period_str = period

    logger.info(f"Building input/output dataframes for period {period_str}")

    # Build input dataframes using existing builder
    input_dataframe_by_entity = build_input_dataframes(period=period_str, store=False)

    # Separate into input and output variables
    output_dataframe_by_entity = {}

    for entity, df in input_dataframe_by_entity.items():
        # Create output dataframe with entity IDs and role indices
        if entity == "persona":
            output_df = df[
                [
                    "persona_id",
                    "hogar_id",
                    "familia_id",
                    "hogar_role_index",
                    "familia_role_index",
                ]
            ].copy()
        elif entity == "hogar":
            output_df = df[["hogar_id"]].copy()
        elif entity == "familia":
            output_df = df[["familia_id"]].copy()
        else:
            output_df = pd.DataFrame()

        # Identify output variables (those with formulas in the tax-benefit system)
        output_variables = []
        input_variables_to_keep = []

        for col in df.columns:
            # Skip ID and role columns
            if col.endswith("_id") or col.endswith("_index") or col.endswith("_role"):
                continue

            # Check if variable exists in tax-benefit system
            if col in tbs.variables:
                variable = tbs.variables[col]
                # If variable has formulas, it's an output variable
                if variable.formulas:
                    output_variables.append(col)
                    # Copy to output dataframe
                    if col in df.columns:
                        output_df[col] = df[col]
                else:
                    input_variables_to_keep.append(col)
            else:
                # Keep in input if not in tax-benefit system
                input_variables_to_keep.append(col)

        # Update input dataframe to only keep input variables
        id_cols = [
            c
            for c in df.columns
            if c.endswith("_id") or c.endswith("_index") or c.endswith("_role")
        ]
        input_dataframe_by_entity[entity] = df[id_cols + input_variables_to_keep].copy()
        output_dataframe_by_entity[entity] = output_df

        logger.info(
            f"{entity}: {len(input_variables_to_keep)} input vars, {len(output_variables)} output vars"
        )

    # Store dataframes if requested
    if store:
        logger.info(f"Storing dataframes for period {period_str}")

        # Store input dataframes
        for entity, input_df in input_dataframe_by_entity.items():
            set_table_in_survey(
                input_dataframe=input_df,
                entity=entity,
                period=period_str,
                collection="openfisca_paraguay",
                survey_name=f"openfisca_paraguay_{period_str}",
                source_format="parquet",
            )
            logger.info(f"  Stored input {entity} table")

        # Store output dataframes
        for entity, output_df in output_dataframe_by_entity.items():
            set_table_in_survey(
                input_dataframe=output_df,
                entity=entity,
                period=period_str,
                collection="openfisca_paraguay_output_variables",
                survey_name=f"openfisca_paraguay_output_variables_{period_str}",
                source_format="parquet",
            )
            logger.info(f"  Stored output {entity} table")

    return input_dataframe_by_entity, output_dataframe_by_entity
