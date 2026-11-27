"""Tests for services/trip_optimizer.py.

Reference costs for Testville (Standard, Bus, Hotel, from Islamabad, 3 days / 2 nights):
  1 traveller  = 8,030     2 travellers = 11,660
  3 travellers = 15,290    4 travellers = 23,320
Shortening 4 travellers to 2 days / 1 night = 15,400.
Cheapville with 4 travellers, 3 days / 2 nights = 10,120.
"""

import pytest

from services.trip_optimizer import TripOptimizer


@pytest.fixture
def optimizer(calculator, checker, testDestination, cheapDestination):
    return TripOptimizer(calculator, checker, [testDestination, cheapDestination])


def testMinimumBudgetAndAdditionalAmount(optimizer, standardRequest):
    minimumBudget, additional = optimizer.calculateMinimumBudget(standardRequest.copyWith(budget=20000))
    assert minimumBudget == 23320
    assert additional == 3320


def testNoAdditionalBudgetNeededWhenAffordable(optimizer, standardRequest):
    _, additional = optimizer.calculateMinimumBudget(standardRequest.copyWith(budget=50000))
    assert additional == 0


@pytest.mark.parametrize("budget, expectedMax", [
    (16000, 3), (15290, 3), (15289, 2), (11660, 2), (11659, 1), (8030, 1), (8029, None),
])
def testMaximumTravellersWithinBudget(optimizer, standardRequest, budget, expectedMax):
    assert optimizer.findMaxTravellers(standardRequest.copyWith(budget=budget)) == expectedMax


def testBudgetTooSmallForEvenOneTraveller(optimizer, standardRequest):
    report = optimizer.buildOptimizationReport(standardRequest.copyWith(budget=500))
    assert report["maxTravellers"] is None
    assert any("one traveller" in message for message in report["messages"])


def testFeasibleDurationKeepsGapBetweenDaysAndNights(optimizer, standardRequest):
    assert optimizer.findFeasibleDuration(standardRequest.copyWith(budget=16000)) == (2, 1)


def testShorterTripCostIsWithinBudget(optimizer, calculator, testDestination, standardRequest):
    request = standardRequest.copyWith(budget=16000)
    days, nights = optimizer.findFeasibleDuration(request)
    shorter = request.copyWith(days=days, nights=nights)
    assert calculator.calculateBreakdown(testDestination, shorter).totalCost <= 16000


def testMinimumPracticalDurationStillUnaffordable(optimizer, standardRequest):
    assert optimizer.findFeasibleDuration(standardRequest.copyWith(budget=100)) is None


def testCompareDestinationsSortsByCost(optimizer, standardRequest):
    options, skipped = optimizer.compareDestinations(standardRequest.copyWith(budget=16000))
    assert [option.destinationName for option in options] == ["Cheapville", "Testville"]
    assert options[0].totalCost == 10120 and options[0].status == "Within Budget"
    assert options[1].status == "Over Budget"
    assert skipped == []


def testCompareDestinationsFiltersByType(optimizer, standardRequest):
    options, _ = optimizer.compareDestinations(standardRequest, "Lakes & Nature")
    assert [option.destinationName for option in options] == ["Cheapville"]


def testCompareDestinationsHandlesNoMatchingType(optimizer, standardRequest):
    options, _ = optimizer.compareDestinations(standardRequest, "Historical Places")
    assert options == []


def testDestinationsWithoutRequestedCategoryAreSkipped(optimizer, standardRequest):
    options, skipped = optimizer.compareDestinations(standardRequest.copyWith(travelCategory="Premium"))
    assert options == [] and sorted(skipped) == ["Cheapville", "Testville"]


def testAlternativeDestinationsAreAffordableAndComplete(optimizer, standardRequest):
    alternatives = optimizer.findAlternativeDestinations(standardRequest.copyWith(budget=16000))
    assert len(alternatives) == 1
    assert alternatives[0].request.destinationName == "Cheapville"
    assert alternatives[0].remaining == 16000 - 10120


def testNoDestinationAffordable(optimizer, standardRequest):
    report = optimizer.buildOptimizationReport(standardRequest.copyWith(budget=100))
    assert report["alternatives"] == []
    assert report["feasibleDuration"] is None
    assert any("No alternative plan fits" in message for message in report["messages"])


def testPreferenceAlternativesRecalculateCosts(optimizer, standardRequest):
    # Budget 22,000 is just under 23,320, but a Guest House stay brings it to 21,560
    alternatives = optimizer.findPreferenceAlternatives(standardRequest.copyWith(budget=22000))
    guestHouse = [item for item in alternatives
                  if item.request.accommodationPreference == "Guest House"
                  and item.request.travelCategory == "Standard"
                  and item.request.transportPreference == "Bus"]
    assert guestHouse and guestHouse[0].breakdown.totalCost == 21560


@pytest.mark.parametrize("budget", [100, 8029, 8030, 11659, 15289, 16000, 22000, 23319])
def testEveryRecommendedAlternativeFitsTheBudget(optimizer, calculator, testDestination,
                                                 cheapDestination, standardRequest, budget):
    request = standardRequest.copyWith(budget=budget)
    report = optimizer.buildOptimizationReport(request)
    destinations = {testDestination.name: testDestination, cheapDestination.name: cheapDestination}
    for alternative in report["alternatives"]:
        # Recalculate independently: the full cost must really fit the budget
        destination = destinations[alternative.request.destinationName]
        recalculated = calculator.calculateBreakdown(destination, alternative.request)
        assert recalculated.totalCost == alternative.breakdown.totalCost
        assert recalculated.totalCost <= budget
        assert alternative.remaining == budget - recalculated.totalCost


def testAlternativesAreRankedBestFirst(optimizer, standardRequest):
    report = optimizer.buildOptimizationReport(standardRequest.copyWith(budget=16000))
    scores = [item.score for item in report["alternatives"]]
    assert scores == sorted(scores, reverse=True)
    assert len(scores) > 1


def testKeepingTheSameDestinationAndTravellersRanksHigher(optimizer, standardRequest):
    request = standardRequest.copyWith(budget=22000)
    report = optimizer.buildOptimizationReport(request)
    best = report["alternatives"][0]
    assert best.request.destinationName == request.destinationName
    assert best.request.travellers == request.travellers


def testAffordablePlanStillReportsZeroShortage(optimizer, standardRequest):
    report = optimizer.buildOptimizationReport(standardRequest.copyWith(budget=50000))
    assert report["additionalBudget"] == 0
    assert report["maxTravellers"] == 4
