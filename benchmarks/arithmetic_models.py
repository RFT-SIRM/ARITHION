"""Separate timing harness for exact and approximate arithmetic workloads.

Run after installing the package with:
    python benchmarks/arithmetic_models.py --iterations 1000

The harness reports measurements only. It has no timing thresholds and does
not use one arithmetic model as a correctness oracle for another.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
from time import perf_counter

from arithion.numerics import (
    BinaryFloat,
    BinaryFormat,
    FloatingPointContext,
    RationalInterval,
    RoundingMode,
)


@dataclass(frozen=True)
class BenchmarkMeasurement:
    label: str
    elapsed_seconds: float
    result: object


def exact_rational_workload(iterations: int) -> Fraction:
    value = Fraction(0)
    coefficient = Fraction(999, 1000)
    increment = Fraction(1, 10000)
    for _ in range(iterations):
        value = value * coefficient + increment
    return value


def interval_workload(iterations: int) -> RationalInterval:
    value = RationalInterval.point(0)
    coefficient = RationalInterval.point(Fraction(999, 1000))
    increment = RationalInterval(Fraction(1, 10000), Fraction(10001, 100000000))
    for _ in range(iterations):
        value = value * coefficient + increment
    return value


def binary_float_workload(iterations: int) -> BinaryFloat:
    context = FloatingPointContext(
        BinaryFormat(precision=53, min_exponent=-1022, max_exponent=1023),
        RoundingMode.NEAREST_TIES_TO_EVEN,
    )
    value = BinaryFloat.zero(context)
    coefficient = BinaryFloat.from_fraction(Fraction(999, 1000), context)
    increment = BinaryFloat.from_fraction(Fraction(1, 10000), context)
    for _ in range(iterations):
        value = value * coefficient + increment
    return value


def run_benchmarks(iterations: int = 1000) -> tuple[BenchmarkMeasurement, ...]:
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations <= 0:
        raise ValueError("iterations must be a positive integer")

    workloads = (
        ("exact rational", exact_rational_workload),
        ("exact rational intervals", interval_workload),
        ("approximate binary floating point", binary_float_workload),
    )
    measurements: list[BenchmarkMeasurement] = []
    for label, workload in workloads:
        start = perf_counter()
        result = workload(iterations)
        elapsed = perf_counter() - start
        measurements.append(BenchmarkMeasurement(label, elapsed, result))
    return tuple(measurements)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark separate Arithion numeric models")
    parser.add_argument("--iterations", type=int, default=1000)
    args = parser.parse_args()
    for measurement in run_benchmarks(args.iterations):
        print(
            f"{measurement.label}: {measurement.elapsed_seconds:.6f} s "
            f"({args.iterations} iterations); result={measurement.result}"
        )


if __name__ == "__main__":
    main()
