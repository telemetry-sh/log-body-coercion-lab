from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "model" / "coercion.nu"
NU = os.environ.get("NU_BIN") or shutil.which("nu")


def run_model(*args: str) -> dict:
    if not NU:
        raise unittest.SkipTest("Nushell is not installed")
    result = subprocess.run(
        [NU, str(MODEL), *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=8,
    )
    return json.loads(result.stdout)


class ModelTests(unittest.TestCase):
    def test_default_rollout_loses_nested_queryability(self) -> None:
        model = run_model()
        self.assertEqual(model["scenario"]["affected_logs_per_minute"], 13_000)
        self.assertEqual(model["summary"]["structured_coverage_percent"], 35)
        self.assertEqual(model["summary"]["query_misses_per_minute"], 13_000)
        self.assertEqual(model["summary"]["body_type_after_pipeline"], "string")
        self.assertGreater(model["summary"]["payload_growth_bytes_per_minute"], 0)

    def test_preserve_repair_restores_map(self) -> None:
        model = run_model("--mode", "preserve")
        self.assertEqual(model["summary"]["structured_coverage_percent"], 100)
        self.assertEqual(model["summary"]["query_misses_per_minute"], 0)
        self.assertEqual(model["summary"]["string_bodies_per_minute"], 0)
        self.assertEqual(model["flow"][1]["note"], "identity")

    def test_parse_repair_restores_map(self) -> None:
        model = run_model("--mode", "parse")
        self.assertEqual(model["summary"]["structured_coverage_percent"], 100)
        self.assertEqual(model["flow"][1]["note"], "parse_json(body)")
        self.assertIsInstance(model["specimen"]["structured"]["order"], dict)

    def test_inputs_are_clamped(self) -> None:
        model = run_model(
            "--logs-per-minute",
            "1",
            "--structured-percent",
            "999",
            "--fields-per-event",
            "0",
            "--mode",
            "unknown",
        )
        self.assertEqual(model["scenario"]["logs_per_minute"], 100)
        self.assertEqual(model["scenario"]["structured_percent"], 100)
        self.assertEqual(model["scenario"]["fields_per_event"], 1)
        self.assertEqual(model["scenario"]["mode"], "stringify")

    def test_signals_reconcile_to_total_volume(self) -> None:
        model = run_model("--logs-per-minute", "12345", "--structured-percent", "37")
        body_points = [
            signal["value"]
            for signal in model["signals"]
            if signal["name"] == "lab.log.body_type"
        ]
        self.assertEqual(sum(body_points), 12_345)


if __name__ == "__main__":
    unittest.main()
