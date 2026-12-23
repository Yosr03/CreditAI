import copy
import inspect
import json
import math

from tools.common import response
from tools.document_tool import search_credit_documents
from tools.rate_tool import get_credit_rates
from tools.debt_tool import calculate_debt_capacity
from tools.simulation_tool import simulate_credit
from tools.savings_tool import get_savings_plans


TOOL_FUNCTIONS = {
    "search_credit_documents": search_credit_documents,
    "get_credit_rates": get_credit_rates,
    "calculate_debt_capacity": calculate_debt_capacity,
    "simulate_credit": simulate_credit,
    "get_savings_plans": get_savings_plans,
}


def field(kind, description, nullable=False, **constraints):

    schema = {
        "type": [kind, "null"] if nullable else kind,
        "description": description,
    }

    schema.update(constraints)

    return schema


def schema(name, description, properties, required):

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


TOOL_SCHEMAS = [

    schema(
        "search_credit_documents",
        (
            "Retrieve documented BH Bank housing credit conditions, "
            "eligibility, debt ratio, required documents, "
            "self-financing and exact references. "
            "Use documentary evidence before applying bank rules. "
            "Do not use for synthetic rates or repayment calculations."
        ),
        {
            "query": field(
                "string",
                "Documentary question or information to retrieve.",
                minLength=1,
            ),
            "exact_reference": field(
                "string",
                "Exact document title, identifier or section.",
                nullable=True,
                minLength=1,
            ),
        },
        ["query"],
    ),

    schema(
        "get_credit_rates",
        (
            "Retrieve synthetic academic HOME_DIRECT rate bands. "
            "If the amount is unknown, omit amount_tnd to retrieve "
            "all applicable candidate bands. "
            "These rates and boundaries are not official BH Bank "
            "rates or lending limits. "
            "Use get_savings_plans for housing savings credit rates."
        ),
        {
            "product_id": field(
                "string",
                "Direct housing credit identifier.",
                enum=["HOME_DIRECT"],
            ),
            "duration_months": field(
                "integer",
                "Repayment duration in months.",
                minimum=1,
            ),
            "amount_tnd": field(
                "number",
                "Requested principal in TND, if known.",
                nullable=True,
                exclusiveMinimum=0,
            ),
        },
        ["product_id", "duration_months"],
    ),

    schema(
        "calculate_debt_capacity",
        (
            "Calculate available monthly debt capacity using income, "
            "existing monthly debt and a supplied debt ratio. "
            "Retrieve the applicable ratio from documentary evidence "
            "when needed. Do not invent or hardcode a bank rule."
        ),
        {
            "monthly_income_tnd": field(
                "number",
                "Applicable monthly income in TND.",
                exclusiveMinimum=0,
            ),
            "existing_monthly_debt_tnd": field(
                "number",
                "Existing monthly debt payments in TND.",
                minimum=0,
            ),
            "max_debt_ratio": field(
                "number",
                "Debt ratio as a decimal, not a percentage.",
                exclusiveMinimum=0,
                maximum=1,
            ),
        },
        [
            "monthly_income_tnd",
            "existing_monthly_debt_tnd",
            "max_debt_ratio",
        ],
    ),

    schema(
        "simulate_credit",
        (
            "Calculate fixed-rate monthly repayment or maximum "
            "principal for a supplied target monthly payment. "
            "Provide exactly one of amount_tnd or "
            "target_monthly_payment_tnd. "
            "Use a known applicable annual nominal rate. "
            "Fees and insurance are excluded. "
            "This calculation does not establish credit approval."
        ),
        {
            "duration_months": field(
                "integer",
                "Repayment duration in months.",
                minimum=1,
            ),
            "annual_nominal_rate_pct": field(
                "number",
                "Annual nominal rate in percent, for example 9.5.",
                minimum=0,
            ),
            "amount_tnd": field(
                "number",
                "Principal for direct simulation.",
                nullable=True,
                exclusiveMinimum=0,
            ),
            "target_monthly_payment_tnd": field(
                "number",
                "Monthly payment ceiling for inverse simulation.",
                nullable=True,
                minimum=0,
            ),
        },
        ["duration_months", "annual_nominal_rate_pct"],
    ),

    schema(
        "get_savings_plans",
        (
            "Retrieve HOME_SAVINGS housing savings plans and "
            "published normal and complementary component rates. "
            "Combine supplied filters. Monthly savings is a budget "
            "ceiling. Savings duration differs from repayment "
            "duration. Listed amounts do not establish eligibility. "
            "Independent complementary credit availability is unknown."
        ),
        {
            "savings_duration_months": field(
                "integer",
                "Savings duration in months, not repayment duration.",
                nullable=True,
                minimum=1,
            ),
            "category": field(
                "string",
                "Savings plan category, if known.",
                nullable=True,
                minLength=1,
            ),
            "monthly_savings_tnd": field(
                "number",
                "Maximum monthly savings budget in TND.",
                nullable=True,
                minimum=0,
            ),
        },
        [],
    ),
]


def get_tool_schemas() -> list[dict]:
    """Return independent copies of the shared tool schemas."""

    return copy.deepcopy(TOOL_SCHEMAS)


def get_tool_names() -> list[str]:

    return list(TOOL_FUNCTIONS)


def get_tool_schema(tool_name: str) -> dict:

    for item in TOOL_SCHEMAS:

        if item["function"]["name"] == tool_name:

            return copy.deepcopy(item)

    raise KeyError(tool_name)


def _validate_value(name, value, specification):

    expected = specification["type"]

    allowed = expected if isinstance(expected, list) else [expected]

    if value is None:

        if "null" in allowed:
            return

        raise ValueError(f"{name}: null is not allowed.")

    if "string" in allowed:

        if not isinstance(value, str):
            raise ValueError(f"{name}: expected string.")

        if len(value.strip()) < specification.get("minLength", 0):
            raise ValueError(f"{name}: empty string.")

    elif "integer" in allowed:

        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name}: expected integer.")

    elif "number" in allowed:

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{name}: expected finite number.")

    else:

        raise ValueError(f"{name}: unsupported schema type.")

    if "enum" in specification:

        if value not in specification["enum"]:
            raise ValueError(f"{name}: unsupported value.")

    if isinstance(value, (int, float)):

        if (
            "minimum" in specification
            and value < specification["minimum"]
        ):
            raise ValueError(f"{name}: below minimum.")

        if (
            "exclusiveMinimum" in specification
            and value <= specification["exclusiveMinimum"]
        ):
            raise ValueError(f"{name}: below exclusive minimum.")

        if (
            "maximum" in specification
            and value > specification["maximum"]
        ):
            raise ValueError(f"{name}: above maximum.")


def validate_tool_arguments(
    tool_name: str,
    arguments: dict
) -> None:
    """Validate the registry schema and cross-field constraints."""

    if tool_name not in TOOL_FUNCTIONS:
        raise ValueError("Unknown tool.")

    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")

    parameters = get_tool_schema(tool_name)["function"]["parameters"]

    properties = parameters["properties"]

    missing = set(parameters["required"]) - set(arguments)

    if missing:
        raise ValueError(f"Missing arguments: {sorted(missing)}")

    unexpected = set(arguments) - set(properties)

    if unexpected:
        raise ValueError(f"Unexpected arguments: {sorted(unexpected)}")

    for name, value in arguments.items():

        _validate_value(name, value, properties[name])

    if tool_name == "simulate_credit":

        direct = arguments.get("amount_tnd") is not None
        inverse = arguments.get("target_monthly_payment_tnd") is not None

        if direct == inverse:

            raise ValueError(
                "Provide exactly one amount or target payment."
            )

    inspect.signature(TOOL_FUNCTIONS[tool_name]).bind(**arguments)


def execute_tool(tool_name: str, arguments: dict) -> dict:
    """Validate and execute a registered production tool."""

    try:

        validate_tool_arguments(tool_name, arguments)

    except (ValueError, TypeError, KeyError, OverflowError):

        return response(
            "invalid_input",
            message="Invalid tool name or arguments."
        )

    try:

        result = TOOL_FUNCTIONS[tool_name](**arguments)

        if not isinstance(result, dict):
            raise ValueError("Invalid tool response.")

        if not {"status", "data", "sources", "message"}.issubset(result):
            raise ValueError("Incomplete tool response.")

        json.dumps(result, allow_nan=False)

        return result

    except Exception:

        return response(
            "error",
            message="Tool execution failed."
        )
