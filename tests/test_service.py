from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from service.server import parameters, run_model, telemetry_payload  # noqa: E402


class ServiceTests(unittest.TestCase):
    def test_query_parameters_are_safe(self) -> None:
        values = parameters(
            {
                "logsPerMinute": ["not-an-int"],
                "structuredPercent": ["-4"],
                "fieldsPerEvent": ["900"],
                "mode": ["drop-tables"],
            }
        )
        self.assertEqual(values["logsPerMinute"], 20_000)
        self.assertEqual(values["structuredPercent"], 0)
        self.assertEqual(values["fieldsPerEvent"], 100)
        self.assertEqual(values["mode"], "stringify")

    def test_telemetry_correlates_log_and_trace(self) -> None:
        model = run_model(parameters({}))
        payload = telemetry_payload(model)
        self.assertEqual(payload["log"]["trace_id"], payload["trace"]["trace_id"])
        self.assertEqual(payload["log"]["span_id"], payload["trace"]["span_id"])
        self.assertEqual(payload["log"]["attributes"]["lab.body.type"], "string")
        self.assertIsInstance(payload["log"]["body"], str)

    def test_repaired_telemetry_exports_structured_body(self) -> None:
        model = run_model(parameters({"mode": ["preserve"]}))
        payload = telemetry_payload(model)
        self.assertIsInstance(payload["log"]["body"], dict)
        self.assertEqual(payload["log"]["body"]["order"]["id"], "ord_7M4")


if __name__ == "__main__":
    unittest.main()
