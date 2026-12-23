from fractions import Fraction
import math
import unittest

from benchmarks.arithmetic_models import (
    BenchmarkMeasurement,
    binary_float_workload,
    exact_rational_workload,
    interval_workload,
    run_benchmarks,
)
from arithion.numerics import BinaryFloat, RationalInterval


class NumericBenchmarkTests(unittest.TestCase):
    def test_models_run_independently(self):
        self.assertIsInstance(exact_rational_workload(8), Fraction)
        self.assertIsInstance(interval_workload(8), RationalInterval)
        self.assertIsInstance(binary_float_workload(8), BinaryFloat)

    def test_benchmark_harness_reports_each_model_separately(self):
        results = run_benchmarks(8)
        self.assertEqual(
            tuple(result.label for result in results),
            (
                "exact rational",
                "exact rational intervals",
                "approximate binary floating point",
            ),
        )
        self.assertTrue(all(isinstance(result, BenchmarkMeasurement) for result in results))
        self.assertTrue(all(math.isfinite(result.elapsed_seconds) for result in results))
        self.assertTrue(all(result.elapsed_seconds >= 0 for result in results))

    def test_benchmark_rejects_invalid_iteration_count(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_benchmarks(value)


if __name__ == "__main__":
    unittest.main()
