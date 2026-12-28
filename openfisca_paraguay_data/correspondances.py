"""Variable mappings between EPHC survey data and OpenFisca Paraguay variables."""

# Mapping from EPHC variable names to OpenFisca Paraguay variable names
# Format: {ephc_variable: (openfisca_variable, entity, transformation_function)}

EPHC_TO_OPENFISCA = {
    # Demographics
    "P02": ("edad", "persona", None),  # Age
    "P06": ("sexo", "persona", lambda x: x),  # Sex (1=Male, 6=Female)
    # Labour income: B01REC is an OCCUPATION CODE, not an income. Income columns
    # (salario_bruto, salario_imponible_ips, ...) are derived in imputations.py from
    # B16T/C11T (net monthly pay of employees) — see that module.
    # Identifiers and structure
    "COD_HOGAR": (
        "cod_hogar",
        "hogar",
        None,
    ),  # Survey household code (numeric hogar_id is built from it)
    "P03": ("hogar_role_code", "persona", None),  # Relationship to household head
    # Survey metadata
    # Expansion factor (column "FEX.2022"; name normalised to upper case on load).
    # The model has no weight variable: peso_persona / peso_hogar / peso_familia are
    # declared in survey_scenario.py (weight_variable_by_entity), not in the model.
    "FEX.2022": ("peso_persona", "persona", None),
    "TRIMESTRE": ("trimestre", "metadata", None),  # Quarter
    "ANIO": ("anio", "metadata", None),  # Year
}


def get_openfisca_variable(ephc_variable):
    """Get OpenFisca variable name for an EPHC variable.

    Args:
        ephc_variable (str): EPHC variable name

    Returns:
        tuple: (openfisca_variable, entity, transformation_function) or None
    """
    return EPHC_TO_OPENFISCA.get(ephc_variable)


def get_input_variables_by_entity():
    """Get input variables grouped by entity.

    Returns:
        dict: Dictionary mapping entity names to lists of (ephc_var, openfisca_var) tuples
    """
    by_entity = {}

    for ephc_var, (openfisca_var, entity, _) in EPHC_TO_OPENFISCA.items():
        if entity not in by_entity:
            by_entity[entity] = []
        by_entity[entity].append((ephc_var, openfisca_var))

    return by_entity


def map_hogar_role(p03_value):
    """Map EPHC P03 (relationship to head) to OpenFisca hogar role.

    Args:
        p03_value (int): P03 value from EPHC

    Returns:
        str: OpenFisca role ('jefe' or 'miembro')
    """
    # P03 = 1 typically means household head
    return "jefe" if p03_value == 1 else "miembro"


# Additional variables that might be needed for OpenFisca Paraguay
# but are not directly available in EPHC (will need to be computed or set to defaults)
COMPUTED_VARIABLES = [
    "ingreso_dividendos",  # Dividend income (may need to be extracted from other income variables)
    "ingreso_independiente",  # Self-employment income
]


if __name__ == "__main__":
    print("EPHC to OpenFisca variable mappings:")
    for ephc, (openfisca, entity, _) in EPHC_TO_OPENFISCA.items():
        print(f"  {ephc:15} -> {openfisca:25} ({entity})")

    print("\nVariables by entity:")
    for entity, variables in get_input_variables_by_entity().items():
        print(f"\n{entity}:")
        for ephc, openfisca in variables:
            print(f"  {ephc} -> {openfisca}")
