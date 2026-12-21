"""CRAP metric and formula (spec §3, §10)."""

from dataclasses import dataclass

from gatekit.model import Callable


@dataclass(frozen=True)
class Metric:
    callable: Callable
    coverage: float | None  # None = N/A
    crap: float | None  # None = N/A


def crap(cc: int, coverage: float) -> float:
    """CRAP = CC² × (1 − coverage)³ + CC (spec §10)."""
    return float(cc**2 * (1 - coverage) ** 3 + cc)
