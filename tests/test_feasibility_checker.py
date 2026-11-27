"""Tests for services/feasibility_checker.py including the PKR 1 boundaries."""

import pytest

from services.trip_calculator import TripCostCalculator

TOTAL_COST = 23320   # see test_trip_calculator.py for the hand calculation


@pytest.mark.parametrize("budget, expectedStatus, expectedDifference", [
    (TOTAL_COST - 1, "Over Budget", -1),
    (TOTAL_COST, "Exactly Within Budget", 0),
    (TOTAL_COST + 1, "Within Budget", 1),
    (100000, "Within Budget", 100000 - TOTAL_COST),
    (1, "Over Budget", 1 - TOTAL_COST),
])
def testBudgetBoundaries(checker, budget, expectedStatus, expectedDifference):
    result = checker.check(TOTAL_COST, budget)
    assert result.status == expectedStatus
    assert result.difference == expectedDifference


@pytest.mark.parametrize("budget, expected", [
    (TOTAL_COST - 1, False), (TOTAL_COST, True), (TOTAL_COST + 1, True),
])
def testIsAffordableMatchesBoundary(checker, budget, expected):
    assert checker.isAffordable(TOTAL_COST, budget) is expected


def testEmergencyAllowanceCanMakeAffordableTripUnaffordable(
        checker, calculator, testDestination, standardRequest):
    breakdown = calculator.calculateBreakdown(testDestination, standardRequest)
    # The budget covers the subtotal exactly, but not the 10% emergency allowance
    result = checker.check(breakdown.totalCost, breakdown.subtotal)
    assert result.status == "Over Budget"
    assert result.difference == -breakdown.emergencyAllowance


def testWithoutEmergencyAllowanceSameBudgetWouldFit(checker, testDestination, standardRequest):
    noAllowance = TripCostCalculator(emergencyPercent=0)
    breakdown = noAllowance.calculateBreakdown(testDestination, standardRequest)
    assert checker.check(breakdown.totalCost, breakdown.subtotal).status == "Exactly Within Budget"


def testDescribeMentionsShortage(checker):
    text = checker.describe(checker.check(TOTAL_COST, TOTAL_COST - 500))
    assert "500" in text and "short" in text.lower()


def testDescribeExactMatch(checker):
    assert "exactly" in checker.describe(checker.check(1000, 1000)).lower()
