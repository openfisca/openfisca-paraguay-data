from pathlib import Path

# Package metadata
__version__ = "0.1.0"

# Define package source path
package_source_path = Path(__file__).parent

# Expose main functions
from openfisca_paraguay_data.builder import build_input_dataframes
from openfisca_paraguay_data.tools import (
    get_available_periods,
    get_ephc_data,
    get_latest_period,
)

__all__ = [
    "build_input_dataframes",
    "get_available_periods",
    "get_ephc_data",
    "get_latest_period",
    "package_source_path",
]
