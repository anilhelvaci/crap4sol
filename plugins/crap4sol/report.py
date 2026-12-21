"""Report table (spec §11) and CRAP threshold check (spec §12)."""

from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Decimal

from crap4sol.metrics import Metric
from gatekit import table

THRESHOLD = 8.0

_HEADERS = ("Function", "Contract", "Kind", "CC", "Cov%", "CRAP")
_RIGHT_ALIGNED = {"CC", "Cov%", "CRAP"}
_NA = "N/A"


def sort_metrics(metrics: list[Metric]) -> list[Metric]:
    """CRAP descending, N/A rows last; ties by contract, then signature."""

    def key(m: Metric):
        is_na = m.crap is None
        c = m.callable
        return (is_na, 0.0 if is_na else -m.crap, c.contract, c.signature, c.file, c.start_line)

    return sorted(metrics, key=key)


_SNAP = Decimal("1e-9")


def _round_to(x: float, digits: int, rounding: str, scale: int = 1) -> str:
    """Format x*scale to `digits` decimals with directed rounding.

    The scaled value is first snapped to 1e-9 (half-even) so float noise from the formula
    (6.6000000000000005) isn't bumped a step, while a deliberate offset of 1e-9 or more
    still moves away from the step.
    """
    value = (Decimal(repr(x)) * scale).quantize(_SNAP, rounding=ROUND_HALF_EVEN)
    return str(value.quantize(Decimal(1).scaleb(-digits), rounding=rounding))


def _format_crap(value: float) -> str:
    """CRAP rounded up to 2dp; a value that fails the gate never displays at/below it."""
    cell = _round_to(value, 2, ROUND_CEILING)
    threshold = Decimal(repr(THRESHOLD))
    if value > THRESHOLD and Decimal(cell) <= threshold:
        cell = str(threshold.quantize(Decimal("0.01")) + Decimal("0.01"))
    return cell


def _cells(m: Metric) -> tuple[str, ...]:
    c = m.callable
    # Display never flatters: coverage rounds down, CRAP rounds up.
    cov = _NA if m.coverage is None else f"{_round_to(m.coverage, 1, ROUND_FLOOR, scale=100)}%"
    crap = _NA if m.crap is None else _format_crap(m.crap)
    return (c.signature, c.contract, c.kind.value, str(c.cc), cov, crap)


def render(metrics: list[Metric]) -> str:
    """Render metrics as an aligned text table, in the given order."""
    return table.render(_HEADERS, [_cells(m) for m in metrics], _RIGHT_ALIGNED)


def max_crap(metrics: list[Metric]) -> float:
    """Largest numeric CRAP; 0.0 when there is none."""
    return max((m.crap for m in metrics if m.crap is not None), default=0.0)


def breach(metrics: list[Metric]) -> str | None:
    """The message to fail with if max CRAP > THRESHOLD, else None."""
    worst = max_crap(metrics)
    return f"CRAP threshold exceeded: {worst} > {THRESHOLD}" if worst > THRESHOLD else None
