import inspect
import json
import unittest

from unittest.mock import patch

from tools.registry import (
    TOOL_FUNCTIONS,
    get_tool_names,
    get_tool_schemas,
    get_tool_schema,
    validate_tool_arguments,
    execute_tool,
)


class TestToolRegistry(unittest.TestCase):

    def test_five_registered_tools(self):

        self.assertEqual(len(get_tool_names()), 5)

    def test_unique_names(self):

        names = get_tool_names()

        self.assertEqual(len(names), len(set(names)))

    def test_schema_names_match_functions(self):

        names = {
            item["function"]["name"]
            for item in get_tool_schemas()
        }

        self.assertEqual(names, set(TOOL_FUNCTIONS))

    def test_schema_parameters_match_signatures(self):

        for name, function in TOOL_FUNCTIONS.items():

            with self.subTest(tool=name):

                signature = inspect.signature(function)

                parameters = get_tool_schema(name)["function"]["parameters"]

                self.assertEqual(
                    set(parameters["properties"]),
                    set(signature.parameters)
                )

    def test_required_fields_match_signatures(self):

        for name, function in TOOL_FUNCTIONS.items():

            with self.subTest(tool=name):

                required = {
                    key
                    for key, value in inspect.signature(
                        function
                    ).parameters.items()
                    if value.default is inspect.Parameter.empty
                }

                schema_required = set(
                    get_tool_schema(name)["function"]["parameters"]["required"]
                )

                self.assertEqual(required, schema_required)

    def test_schemas_json_serializable(self):

        json.dumps(get_tool_schemas(), allow_nan=False)

    def test_schema_copy_is_independent(self):

        schemas = get_tool_schemas()

        schemas[0]["function"]["name"] = "modified"

        self.assertNotEqual(
            get_tool_schemas()[0]["function"]["name"],
            "modified"
        )

    def test_unknown_tool(self):

        result = execute_tool("unknown", {})

        self.assertEqual(result["status"], "invalid_input")

    def test_non_object_arguments(self):

        result = execute_tool("get_credit_rates", [])

        self.assertEqual(result["status"], "invalid_input")

    def test_missing_required_argument(self):

        result = execute_tool(
            "get_credit_rates",
            {"product_id": "HOME_DIRECT"}
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_unexpected_argument(self):

        result = execute_tool(
            "get_savings_plans",
            {"unknown": 1}
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_invalid_product_id(self):

        result = execute_tool(
            "get_credit_rates",
            {
                "product_id": "habitat",
                "duration_months": 180,
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_valid_rate_arguments(self):

        validate_tool_arguments(
            "get_credit_rates",
            {
                "product_id": "HOME_DIRECT",
                "duration_months": 180,
                "amount_tnd": 80000,
            }
        )

    def test_rate_amount_optional(self):

        validate_tool_arguments(
            "get_credit_rates",
            {
                "product_id": "HOME_DIRECT",
                "duration_months": 180,
            }
        )

    def test_boolean_duration_rejected(self):

        result = execute_tool(
            "get_credit_rates",
            {
                "product_id": "HOME_DIRECT",
                "duration_months": True,
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_string_duration_rejected(self):

        result = execute_tool(
            "get_credit_rates",
            {
                "product_id": "HOME_DIRECT",
                "duration_months": "180",
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_nonfinite_amount_rejected(self):

        result = execute_tool(
            "get_credit_rates",
            {
                "product_id": "HOME_DIRECT",
                "duration_months": 180,
                "amount_tnd": float("nan"),
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_debt_execution(self):

        result = execute_tool(
            "calculate_debt_capacity",
            {
                "monthly_income_tnd": 2500,
                "existing_monthly_debt_tnd": 200,
                "max_debt_ratio": 0.4,
            }
        )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(
            result["data"]["max_monthly_payment_tnd"],
            800
        )

    def test_invalid_debt_ratio(self):

        result = execute_tool(
            "calculate_debt_capacity",
            {
                "monthly_income_tnd": 2500,
                "existing_monthly_debt_tnd": 200,
                "max_debt_ratio": 40,
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_direct_simulation(self):

        result = execute_tool(
            "simulate_credit",
            {
                "duration_months": 180,
                "annual_nominal_rate_pct": 9,
                "amount_tnd": 80000,
            }
        )

        self.assertEqual(result["status"], "ok")

        self.assertAlmostEqual(
            result["data"]["monthly_payment_tnd"],
            811.413,
            places=3
        )

    def test_inverse_simulation(self):

        result = execute_tool(
            "simulate_credit",
            {
                "duration_months": 180,
                "annual_nominal_rate_pct": 9,
                "target_monthly_payment_tnd": 800,
            }
        )

        self.assertEqual(result["status"], "ok")

    def test_simulation_both_modes_rejected(self):

        result = execute_tool(
            "simulate_credit",
            {
                "duration_months": 180,
                "annual_nominal_rate_pct": 9,
                "amount_tnd": 80000,
                "target_monthly_payment_tnd": 800,
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_simulation_missing_mode(self):

        result = execute_tool(
            "simulate_credit",
            {
                "duration_months": 180,
                "annual_nominal_rate_pct": 9,
            }
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_savings_optional_filters(self):

        validate_tool_arguments("get_savings_plans", {})

    def test_empty_document_query(self):

        result = execute_tool(
            "search_credit_documents",
            {"query": "   "}
        )

        self.assertEqual(result["status"], "invalid_input")

    def test_document_exact_reference(self):

        validate_tool_arguments(
            "search_credit_documents",
            {
                "query": "Find a section",
                "exact_reference": "Formalites de Garanties",
            }
        )

    def test_execution_error_handled(self):

        with patch.dict(
            TOOL_FUNCTIONS,
            {
                "get_savings_plans": lambda: (
                    _ for _ in ()
                ).throw(RuntimeError("Test error"))
            }
        ):

            result = execute_tool("get_savings_plans", {})

        self.assertEqual(result["status"], "error")

    def test_invalid_tool_result(self):

        with patch.dict(
            TOOL_FUNCTIONS,
            {"get_savings_plans": lambda: None}
        ):

            result = execute_tool("get_savings_plans", {})

        self.assertEqual(result["status"], "error")


if __name__ == "__main__":
    unittest.main(verbosity=2)
