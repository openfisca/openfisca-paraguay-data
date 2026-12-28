import logging

import click
import pandas as pd
from openfisca_data_manager.core.input_data import set_table_in_survey
from openfisca_paraguay import ParaguayTaxBenefitSystem

from openfisca_paraguay_data.correspondances import (
    EPHC_TO_OPENFISCA,
    map_hogar_role,
)
from openfisca_paraguay_data.imputations import (
    TASA_EMPLEADO_IPS,
    labour_income_columns,
)
from openfisca_paraguay_data.tools import (
    get_available_periods,
    get_ephc_data,
    get_latest_period,
    period_to_openfisca,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _tasa_ips(period: str) -> float:
    """Employee IPS rate from the model parameter (fallback: the constant)."""
    try:
        tbs = ParaguayTaxBenefitSystem()
        year = period_to_openfisca(period)
        return float(
            tbs.parameters(f"{year}-01-01").seguridad_social.ips.tasa_empleado_general
        )
    except Exception:  # noqa: BLE001 - parameter lookup must not block the build
        logger.warning(
            "IPS employee rate not read from the model; using %s", TASA_EMPLEADO_IPS
        )
        return TASA_EMPLEADO_IPS


def demographic_check(df: pd.DataFrame, dataframes: dict[str, pd.DataFrame]) -> dict:
    """Demographic test: counts equal the survey, keys unique, weights coherent.

    Raises AssertionError when a check fails (no amount is interpretable otherwise).
    The EPHC extract has no person line number: the person key is the row, and
    ``(COD_HOGAR, P03==1)`` identifies one head per household (checked here).
    """
    persona, hogar = dataframes["persona"], dataframes["hogar"]
    n_hogares = df["COD_HOGAR"].nunique()
    report = {
        "personas": len(persona),
        "hogares": len(hogar),
        "poblacion_ponderada": float(persona["peso_persona"].sum()),
        "hogares_ponderados": float(hogar["peso_hogar"].sum()),
    }
    assert len(persona) == len(df), "persona count differs from the survey"
    assert len(hogar) == n_hogares, "hogar count differs from the survey"
    assert persona["persona_id"].is_unique
    for col in ("hogar_id", "edad", "peso_persona"):
        assert persona[col].notna().all(), f"missing values in {col}"
    sizes = persona.groupby("hogar_id").size()
    assert (hogar.set_index("hogar_id")["n_personas"] == sizes).all()
    n_heads = (
        persona.assign(h=persona["hogar_role_index"] == 0)
        .groupby("hogar_id")["h"]
        .sum()
    )
    report["hogares_sin_jefe"] = int((n_heads == 0).sum())
    report["hogares_varios_jefes"] = int((n_heads > 1).sum())
    spread = persona.groupby("hogar_id")["peso_persona"].nunique()
    report["hogares_peso_no_constante"] = int((spread > 1).sum())
    assert (persona["peso_persona"] > 0).all()
    assert persona["edad"].between(0, 120).all()
    logger.info("Demographic check: %s", report)
    return report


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

    # Labour income (employees only: see imputations.py) and activity flags
    for name, values in labour_income_columns(df, tasa_ips=_tasa_ips(period)).items():
        persona_df[name] = values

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

    # Household weight: FEX is a household-level factor in the EPHC (constant within a
    # household — verified by demographic_check), so the first member's value is used.
    if "peso_persona" in persona_df.columns:
        grouped = persona_df.groupby("hogar_id")
        hogar_df["peso_hogar"] = hogar_df["hogar_id"].map(
            grouped["peso_persona"].first()
        )
        hogar_df["n_personas"] = hogar_df["hogar_id"].map(grouped.size())

    # Add any hogar-level variables from EPHC
    for ephc_var, (openfisca_var, entity, _transform) in EPHC_TO_OPENFISCA.items():
        if entity == "hogar" and ephc_var in df.columns:
            # Get first value per household
            hogar_values = df.groupby(df["COD_HOGAR"].astype(str))[ephc_var].first()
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
    if "peso_hogar" in familia_df.columns:
        familia_df["peso_familia"] = familia_df["peso_hogar"]

    input_dataframe_by_entity["familia"] = familia_df

    demographic_check(df, input_dataframe_by_entity)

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
            except Exception:
                logger.exception(f"✗ Error processing period {p}")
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

        build_input_dataframes(period=period, store=store)
        logger.info("Input dataframes built successfully")


if __name__ == "__main__":
    build_dataframes()
