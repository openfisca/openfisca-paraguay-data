import logging

import click
import pandas as pd
from openfisca_data_manager.core.input_data import set_table_in_survey

from openfisca_paraguay_data.correspondances import (
    EPHC_TO_OPENFISCA,
    map_hogar_role,
)
from openfisca_paraguay_data.tools import (
    get_available_periods,
    get_ephc_data,
    get_latest_period,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def build_input_dataframes(period: str, store: bool = True) -> dict[str, pd.DataFrame]:
    """Build input dataframes for OpenFisca Paraguay from EPHC survey data.

    Args:
        period (str): Period identifier (e.g., '2022-1')
        store (bool): Whether to store the dataframes as parquet files

    Returns:
        dict[str, pd.DataFrame]: Dictionary of dataframes by entity
    """
    logger.info(f"Building input dataframes for period {period}")

    # Load EPHC data
    df = get_ephc_data(period)

    # Create entity dataframes
    input_dataframe_by_entity = {}

    # ========== PERSONA (individual) entity ==========
    persona_columns = {}

    # Map EPHC variables to OpenFisca variables for persona entity
    for ephc_var, (openfisca_var, entity, transform) in EPHC_TO_OPENFISCA.items():
        if entity == "persona" and ephc_var in df.columns:
            if transform is not None:
                persona_columns[openfisca_var] = df[ephc_var].apply(transform)
            else:
                persona_columns[openfisca_var] = df[ephc_var]

    # Create persona dataframe
    persona_df = pd.DataFrame(persona_columns)

    # Add persona_id (unique identifier for each individual)
    persona_df["persona_id"] = range(len(persona_df))

    # Add hogar_id from COD_HOGAR
    if "COD_HOGAR" in df.columns:
        # Create numeric hogar_id from COD_HOGAR
        hogar_codes = df["COD_HOGAR"].astype(str)
        hogar_id_map = {code: idx for idx, code in enumerate(hogar_codes.unique())}
        persona_df["hogar_id"] = hogar_codes.map(hogar_id_map)
    else:
        logger.warning("COD_HOGAR not found in data, using sequential hogar_id")
        persona_df["hogar_id"] = 0

    # Add hogar_role from P03
    if "P03" in df.columns:
        persona_df["hogar_role"] = df["P03"].apply(map_hogar_role)
        persona_df["hogar_role_index"] = df["P03"].apply(
            lambda x: 0 if x == 1 else 1  # 0 for head, 1+ for others
        )
    else:
        persona_df["hogar_role"] = "miembro"
        persona_df["hogar_role_index"] = 0

    # Add familia_id (for now, same as hogar_id)
    # In future, may need more sophisticated logic to identify nuclear families
    persona_df["familia_id"] = persona_df["hogar_id"]
    persona_df["familia_role"] = persona_df["hogar_role"]
    persona_df["familia_role_index"] = persona_df["hogar_role_index"]

    input_dataframe_by_entity["persona"] = persona_df

    # ========== HOGAR (household) entity ==========
    # Create hogar-level dataframe
    hogar_df = persona_df[["hogar_id"]].drop_duplicates().reset_index(drop=True)

    # Add any hogar-level variables from EPHC
    for ephc_var, (openfisca_var, entity, transform) in EPHC_TO_OPENFISCA.items():
        if entity == "hogar" and ephc_var in df.columns:
            # Get first value per household
            hogar_values = df.groupby("COD_HOGAR")[ephc_var].first()
            hogar_codes = hogar_df["hogar_id"].map(
                {v: k for k, v in hogar_id_map.items()}
            )
            hogar_df[openfisca_var] = hogar_codes.map(hogar_values)

    input_dataframe_by_entity["hogar"] = hogar_df

    # ========== FAMILIA (family) entity ==========
    # For now, familia is same as hogar
    # In future, may need logic to identify nuclear families within households
    familia_df = hogar_df.copy()
    familia_df = familia_df.rename(columns={"hogar_id": "familia_id"})

    input_dataframe_by_entity["familia"] = familia_df

    # Log summary
    logger.info("Created dataframes:")
    for entity, entity_df in input_dataframe_by_entity.items():
        logger.info(
            f"  {entity}: {len(entity_df)} records, {len(entity_df.columns)} columns"
        )

    # Store as parquet files
    if store:
        logger.info(f"Storing dataframes as parquet files for period {period}")

        # Convert to OpenFisca period format for storage
        from openfisca_paraguay_data.tools import period_to_openfisca

        openfisca_period = period_to_openfisca(period)

        for entity, entity_df in input_dataframe_by_entity.items():
            set_table_in_survey(
                input_dataframe=entity_df,
                entity=entity,
                period=openfisca_period,
                collection="openfisca_paraguay",
                survey_name=f"openfisca_paraguay_{period}",
                source_format="parquet",
            )
            logger.info(f"  Stored {entity} table")

    return input_dataframe_by_entity


@click.command()
@click.option(
    "-p",
    "--period",
    default=None,
    help="Period to process. Use 'all' to process all available periods, or specify a period (e.g., '2022-Q1'). Defaults to the latest available period.",
)
@click.option(
    "-s",
    "--store",
    is_flag=True,
    default=True,
    help="Store results as parquet files",
    show_default=True,
)
def build_dataframes(period, store=True):
    """Build OpenFisca Paraguay input dataframes from EPHC survey data."""
    # Detect default period if not specified
    if period is None:
        period = get_latest_period()
        logger.info(f"No period specified, using latest available period: {period}")

    # Process all periods if "all" is specified
    if str(period).lower() == "all":
        periods = get_available_periods()
        logger.info(f"Processing all available periods: {periods}")

        for p in periods:
            logger.info(f"\nProcessing period {p}...")
            try:
                build_input_dataframes(period=p, store=store)
                logger.info(f"✓ Period {p} processed")
            except Exception as e:
                logger.error(f"✗ Error processing period {p}: {e}")
                raise

        logger.info("\nAll periods processed successfully.")
    else:
        # Process single period
        available_periods = get_available_periods()
        if period not in available_periods:
            logger.warning(
                f"Period {period} not found in available periods ({available_periods}). "
                f"Processing anyway..."
            )

        input_dataframe_by_entity = build_input_dataframes(period=period, store=store)
        logger.info("Input dataframes built successfully")


if __name__ == "__main__":
    build_dataframes()
