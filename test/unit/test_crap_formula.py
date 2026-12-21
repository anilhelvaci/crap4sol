"""T1.1: CRAP formula (spec §10)."""

import pytest

from crap4sol.metrics import crap


def test_crap_with_zero_coverage_is_cc_squared_plus_cc():
    assert crap(4, 0.0) == pytest.approx(20.0)


def test_crap_with_half_coverage_applies_cubed_uncovered_fraction():
    assert crap(4, 0.5) == pytest.approx(6.0)


def test_crap_with_full_coverage_equals_cc():
    assert crap(4, 1.0) == pytest.approx(4.0)


def test_crap_of_trivial_uncovered_callable_is_two():
    assert crap(1, 0.0) == pytest.approx(2.0)


def test_crap_returns_float():
    assert isinstance(crap(3, 1.0), float)
