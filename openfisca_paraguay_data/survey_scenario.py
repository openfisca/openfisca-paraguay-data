import logging

from openfisca_core.model_api import MONTH, Variable
from openfisca_core.reforms import Reform
from openfisca_core.taxbenefitsystems import TaxBenefitSystem
from openfisca_core.simulations import Simulation
from openfisca_core.populations import Population
from openfisca_data_manager.config.paths import default_config_files_directory
from openfisca_policy.scenarios.reform_scenario import ReformScenario
from openfisca_data_manager.core.dataset import SurveyCollection

from openfisca_paraguay import ParaguayTaxBenefitSystem

WEIGHT_VARIABLE_BY_ENTITY = {
    "persona": "peso_persona",
    "hogar": "peso_hogar",
    "familia": "peso_familia",
}


def add_weight_variables(tax_benefit_system: TaxBenefitSystem) -> TaxBenefitSystem:
    """Declare the survey weights on a tax-benefit system instance (model untouched).

    openfisca-paraguay has no weight variable; following openfisca-policy practice
    (``weight_variable_by_entity``) they are input variables added to the instance
    here, in the data package. Idempotent.
    """
    for entity_key, name in WEIGHT_VARIABLE_BY_ENTITY.items():
        if name in tax_benefit_system.variables:
            continue
        variable = type(
            name,
            (Variable,),
            {
                "value_type": float,
                "entity": next(
                    e for e in tax_benefit_system.entities if e.key == entity_key
                ),
                "label": f"Survey expansion factor ({entity_key})",
                "definition_period": MONTH,
            },
        )
        tax_benefit_system.add_variable(variable)
    return tax_benefit_system


paraguay_tax_benefit_system = add_weight_variables(ParaguayTaxBenefitSystem())

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EHPCSurveyScenario(ReformScenario):
    """A scenario for the EPHC (Encuesta Permanente de Hogares Continua) survey in Paraguay."""

    weight_variable_by_entity = WEIGHT_VARIABLE_BY_ENTITY

    def __init__(
        self,
        period: int = 2025,
        tax_benefit_system: TaxBenefitSystem | None = None,
        baseline_tax_benefit_system: TaxBenefitSystem | None = None,
        used_as_input_variables=None,
        input_dataframes: dict | None = None,
        reform: Reform | None = None,
        survey_name: str | None = None,
    ):
        super().__init__()
        assert period is not None
        self.period = period

        if tax_benefit_system is None:
            if reform is not None:
                if baseline_tax_benefit_system is None:
                    baseline_tax_benefit_system = paraguay_tax_benefit_system
                tax_benefit_system = reform(baseline_tax_benefit_system)
            else:
                tax_benefit_system = paraguay_tax_benefit_system

        if baseline_tax_benefit_system is not None:
            assert tax_benefit_system is not None
            self.set_tax_benefit_systems(
                tax_benefit_systems={
                    "reform": tax_benefit_system,
                    "baseline": baseline_tax_benefit_system,
                },
            )
        else:
            self.set_tax_benefit_systems(
                tax_benefit_systems={"baseline": tax_benefit_system},
            )

        self.collection = collection = "openfisca_paraguay"

        if input_dataframes is not None:
            # Use dataframes directly without storage
            self._injected_dataframes = input_dataframes
            data = self._build_init_data(period, input_dataframes)

            # Identify input variables if not provided
            if used_as_input_variables is None:
                all_columns = []
                for df in input_dataframes.values():
                    all_columns.extend(df.columns.tolist())

                variables_in_tax_benefit_system = list(
                    paraguay_tax_benefit_system.variables.keys()
                )
                self.used_as_input_variables = list(
                    set(variables_in_tax_benefit_system) & set(all_columns)
                )
            else:
                self.used_as_input_variables = used_as_input_variables

            self.init_from_data(data=data)
            return

        # Stored surveys are named per quarter (e.g. openfisca_paraguay_2025-Q3)
        survey_name = survey_name or f"{collection}_{period}"

        survey_collection = SurveyCollection.load(
            collection=collection, config_files_directory=default_config_files_directory
        )
        survey = survey_collection.get_survey(survey_name)

        data = {"input_data_table_by_entity_by_period": {}, "survey": survey_name}

        data["config_files_directory"] = default_config_files_directory

        if used_as_input_variables is None:
            input_variables = []

        entities = ["persona", "hogar", "familia"]
        input_data_table_by_entity = {}
        for entity in entities:
            for table_name, table in survey.tables.items():
                if entity not in table_name:
                    continue
                input_data_table_by_entity[entity] = table_name
                if used_as_input_variables is None:
                    input_variables += table["variables"]
                    logger.debug(
                        f"input variables after entity {entity=}: {input_variables=}"
                    )

        data["input_data_table_by_entity_by_period"][period] = (
            input_data_table_by_entity
        )

        if used_as_input_variables is None:
            variables_in_tax_benefit_system = list(
                paraguay_tax_benefit_system.variables.keys()
            )
            variables_kept = list(
                set(variables_in_tax_benefit_system) & set(input_variables)
            )
            self.used_as_input_variables = variables_kept
            logger.debug(f"{self.used_as_input_variables=}")
        else:
            self.used_as_input_variables = used_as_input_variables

        self.init_from_data(
            data=data,
        )

    def _build_init_data(self, period, input_dataframes):
        """Build data dictionary for init_from_data using input dataframes.

        Args:
            period: The period string (e.g. '2024')
            input_dataframes: Dictionary of dataframes by entity

        Returns:
            Dictionary structure expected by SurveyManager
        """
        return {
            "input_data_frame_by_entity_by_period": {period: input_dataframes},
            "survey": f"openfisca_paraguay_{period}_manual",
        }

    def create_simulation(self, period=None):
        """Create a simulation manually from the injected dataframes.

        This bypasses the standard SurveyManager loading which expects stored data.

        Args:
            period: Optional period to use for setting inputs (default: scenario.period)

        Returns:
            Simulation: A new OpenFisca simulation object
        """
        # Use baseline tax benefit system
        tbs = self.tax_benefit_systems["baseline"]

        # Create populations manually
        populations = {}
        for entity in tbs.entities:
            populations[entity.key] = Population(entity)

        simulation = Simulation(tax_benefit_system=tbs, populations=populations)

        # Retrieve the dataframes
        target_period = period or self.period

        # Check for explicitly injected dataframes first
        if hasattr(self, "_injected_dataframes"):
            input_dataframes = self._injected_dataframes
        elif (
            hasattr(self, "input_data_frame_by_entity_by_period")
            and target_period in self.input_data_frame_by_entity_by_period
        ):
            input_dataframes = self.input_data_frame_by_entity_by_period[target_period]
        else:
            logger.warning(
                "No input dataframes found in scenario. Using standard new_simulation."
            )
            return self.new_simulation(simulation_name="baseline")

        # Set entity counts
        for entity_name, df in input_dataframes.items():
            if entity_name in simulation.tax_benefit_system.entities:
                count = len(df)
                simulation.set_entity_count(entity_name, count)

                # Set variables
                for col in df.columns:
                    if col in simulation.tax_benefit_system.variables:
                        try:
                            # Use casting to avoid int/float mismatch if needed, but usually safe
                            simulation.set_input(col, target_period, df[col].values)
                        except (ValueError, TypeError) as e:
                            logger.warning(f"Could not set {col}: {e}")

        return simulation
