import configparser
import logging
from pathlib import Path

import pandas as pd
from openfisca_data_manager.config.paths import default_config_files_directory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_ephc_file_path():
    """Get the path to the EPHC Excel file from raw_data.ini.

    Returns:
        Path: Path to the EPHC Excel file
    """
    config_parser = configparser.ConfigParser()
    config_file = Path(default_config_files_directory) / "raw_data.ini"

    if not config_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_file}")

    config_parser.read(config_file)

    if not config_parser.has_section("paraguay"):
        raise ValueError("Section 'paraguay' missing in raw_data.ini")

    if not config_parser.has_option("paraguay", "ehpc"):
        raise ValueError("Option 'ehpc' missing in 'paraguay' section of raw_data.ini")

    file_path = Path(config_parser.get("paraguay", "ehpc"))

    if not file_path.exists():
        raise FileNotFoundError(f"EPHC file not found: {file_path}")

    return file_path


def get_available_periods():
    """Get list of available quarters from the EPHC Excel file.

    Returns:
        list[str]: List of period identifiers (e.g., ['2022-Q1', '2022-Q2', ...])
    """
    try:
        file_path = get_ephc_file_path()
        excel_file = pd.ExcelFile(file_path)
        sheet_names = excel_file.sheet_names

        periods = []
        for sheet in sheet_names:
            # Parse sheet names like "22-I", "23-II", etc.
            # Convert to format "2022-Q1", "2023-Q2"
            try:
                parts = sheet.split("-")
                if len(parts) == 2:
                    year_short = parts[0].strip()
                    quarter_roman = parts[1].strip()

                    # Convert Roman numerals to numbers
                    roman_to_int = {"I": "1", "II": "2", "III": "3", "IV": "4"}
                    if quarter_roman in roman_to_int:
                        quarter = roman_to_int[quarter_roman]
                        # Convert 2-digit year to 4-digit (assume 20xx)
                        year = f"20{year_short}"
                        period = f"{year}-Q{quarter}"
                        periods.append(period)
            except Exception as e:
                logger.warning(f"Could not parse sheet name '{sheet}': {e}")
                continue

        return sorted(periods)

    except Exception as e:
        logger.exception("Error reading available periods")
        return []


def get_latest_period():
    """Get the most recent available period.

    Returns:
        str: Latest period identifier (e.g., '2025-Q3')
    """
    periods = get_available_periods()
    return periods[-1] if periods else None


def period_to_openfisca(period):
    """Convert period format to OpenFisca period format.

    Args:
        period (str): Period in format 'YYYY-QN' (e.g., '2024-Q3')

    Returns:
        str: OpenFisca period format (e.g., 'quarter:2024-07' for Q3)
    """
    try:
        # Extract year from period (OpenFisca works with years for annual data)
        if "-" in period:
            year = period.split("-")[0]
            return year
        return period
    except Exception as e:
        logger.exception(f"Error converting period '{period}' to OpenFisca format")
        return period


def period_to_sheet_name(period):
    """Convert period format to Excel sheet name.

    Args:
        period (str): Period in format 'YYYY-QN' (e.g., '2024-Q3') or 'YY-N' (e.g., '24-3')

    Returns:
        str: Sheet name in format 'YY-ROMAN' (e.g., '24-III')
    """
    try:
        # Handle both formats: '2024-Q3' and '24-3'
        if "Q" in period:
            # Format: '2024-Q3'
            year, quarter = period.split("-Q")
            year = year[-2:]  # Take last 2 digits
        else:
            # Format: '24-3'
            year, quarter = period.split("-")

        q_to_roman = {"1": "I", "2": "II", "3": "III", "4": "IV"}
        quarter_roman = q_to_roman.get(quarter, quarter)
        return f"{year}-{quarter_roman}"
    except Exception as e:
        logger.exception(f"Error converting period '{period}' to sheet name")
        return period


def get_ephc_data(period):
    """Load EPHC data for a specific period.

    Args:
        period (str): Period identifier (e.g., '2024-Q3')

    Returns:
        pd.DataFrame: EPHC survey data for the specified period
    """
    file_path = get_ephc_file_path()
    sheet_name = period_to_sheet_name(period)

    logger.info(f"Loading EPHC data for period {period} from sheet '{sheet_name}'")

    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name)
        logger.info(f"Loaded {len(df)} records with {len(df.columns)} columns")
        return df

    except Exception as e:
        logger.exception(f"Error loading data for period {period}")
        raise
