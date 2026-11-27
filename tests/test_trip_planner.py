"""Tests for services/trip_planner.py: validation, plans, changes, confirm/cancel."""

import json
import os

import pytest

from services.trip_planner import TripPlanner
from utils.errors import TripPlanningError, ValidationError


# ---------- Request validation ----------
@pytest.mark.parametrize("fieldName, badValue", [
    ("budget", ""), ("budget", "abc"), ("budget", "0"), ("budget", "-500"),
    ("travellers", "0"), ("travellers", "-1"), ("travellers", "two"), ("travellers", "51"),
    ("days", "0"), ("days", "-3"), ("days", "many"), ("days", "31"),
    ("nights", "-1"), ("nights", "4"), ("nights", "x"),
    ("travelCategory", "Luxury"), ("transportPreference", "Rocket"),
    ("accommodationPreference", "Tent"), ("departureCity", "Atlantis"),
])
def testInvalidRequestValuesAreRejected(planner, rawTripValues, fieldName, badValue):
    rawTripValues[fieldName] = badValue
    with pytest.raises(ValidationError):
        planner.buildRequest(rawTripValues)


def testUnknownDestinationIsRejected(planner, rawTripValues):
    rawTripValues["destinationName"] = "Atlantis"
    with pytest.raises(TripPlanningError):
        planner.buildRequest(rawTripValues)


@pytest.mark.parametrize("days, nights, isValid", [
    (3, 2, True), (3, 0, True), (3, 3, True), (1, 0, True), (2, 3, False), (1, 2, False),
])
def testDayAndNightCombinations(planner, rawTripValues, days, nights, isValid):
    rawTripValues["days"], rawTripValues["nights"] = str(days), str(nights)
    if isValid:
        request = planner.buildRequest(rawTripValues)
        assert (request.days, request.nights) == (days, nights)
    else:
        with pytest.raises(ValidationError):
            planner.buildRequest(rawTripValues)


def testDestinationNameIsCaseInsensitive(planner, rawTripValues):
    rawTripValues["destinationName"] = "tEsTvIlLe"
    assert planner.buildRequest(rawTripValues).destinationName == "Testville"


def testMaximumTravellerLimit(planner, rawTripValues):
    rawTripValues["travellers"] = "50"
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert plan.breakdown.roomsRequired == 17          # ceiling(50 / 3)
    rawTripValues["travellers"] = "51"
    with pytest.raises(ValidationError):
        planner.buildRequest(rawTripValues)


# ---------- Plan creation ----------
def testCreatePlanCalculatesCostAndStatus(planner, rawTripValues):
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert plan.breakdown.totalCost == 23320
    assert plan.breakdown.costPerPerson == 5830
    assert plan.feasibilityStatus == "Within Budget"
    assert plan.difference == 30000 - 23320
    assert plan.isConfirmed is False


@pytest.mark.parametrize("budget, status, difference", [
    ("23319", "Over Budget", -1), ("23320", "Exactly Within Budget", 0),
    ("23321", "Within Budget", 1),
])
def testPlanStatusAtOneRupeeBoundary(planner, rawTripValues, budget, status, difference):
    rawTripValues["budget"] = budget
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert plan.feasibilityStatus == status
    assert plan.difference == difference


def testOnePersonTrip(planner, rawTripValues):
    rawTripValues["travellers"] = "1"
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert plan.breakdown.totalCost == 8030
    assert plan.breakdown.costPerPerson == 8030


def testZeroNightPlanHasNoAccommodationOrCheckIn(planner, rawTripValues):
    rawTripValues["days"], rawTripValues["nights"] = "1", "0"
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert plan.breakdown.accommodation == 0
    allText = " ".join(" ".join(day["items"]) for day in plan.itinerary)
    assert "Check in" not in allText and "Overnight" not in allText


@pytest.mark.parametrize("days, nights", [(1, 0), (2, 1), (5, 4), (7, 6), (3, 0)])
def testItineraryMatchesDaysAndNights(planner, rawTripValues, days, nights):
    rawTripValues["days"], rawTripValues["nights"] = str(days), str(nights)
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert len(plan.itinerary) == days
    allItems = [item for day in plan.itinerary for item in day["items"]]
    assert sum("Overnight stay" in item for item in allItems) == nights
    assert "Depart from" in plan.itinerary[0]["items"][0]
    assert "Return journey" in plan.itinerary[-1]["items"][-1]


def testEvaluateRequestDoesNotChangeState(planner, standardRequest):
    planner.evaluateRequest(standardRequest)
    assert planner.pendingPlan is None and planner.currentPlan is None


def testEvaluateRequestWithBrokenDestinationFails(planner, standardRequest):
    with pytest.raises(TripPlanningError):
        planner.evaluateRequest(standardRequest.copyWith(destinationName="Nowhere"))


def testRecommendDestinationsWithNoMatchReturnsEmpty(planner, rawTripValues):
    request = planner.buildRequest(rawTripValues, requireDestination=False)
    options, _ = planner.recommendDestinations(request, "Historical Places")
    assert options == []


def testRecommendDestinationsMarksAffordability(planner, rawTripValues):
    rawTripValues["budget"] = "16000"
    request = planner.buildRequest(rawTripValues, requireDestination=False)
    options, _ = planner.recommendDestinations(request, "Any")
    affordableNames = [item.destinationName for item in options if item.remaining >= 0]
    assert affordableNames == ["Cheapville"]


# ---------- Dynamic modification ----------
@pytest.fixture
def confirmedPlanner(planner, rawTripValues):
    """A planner that already has one confirmed plan (23,320 cost, 30,000 budget)."""
    planner.createPlan(planner.buildRequest(rawTripValues))
    planner.confirmPending()
    return planner


def testConfirmSavesPlanToDisk(confirmedPlanner, dataManager):
    savedTrips = dataManager.loadTrips()
    assert len(savedTrips) == 1
    assert savedTrips[0]["breakdown"]["totalCost"] == 23320
    assert savedTrips[0]["isConfirmed"] is True
    assert confirmedPlanner.currentPlan.isConfirmed is True


def testModifyWithoutConfirmedPlanFails(planner):
    with pytest.raises(TripPlanningError):
        planner.proposeChanges({"travellers": "2"})


def testEmptyChangesAreRejected(confirmedPlanner):
    with pytest.raises(TripPlanningError):
        confirmedPlanner.proposeChanges({})


@pytest.mark.parametrize("changes, expectedTotal", [
    ({"travellers": "3"}, 15290),
    ({"travellers": "1"}, 8030),
    ({"nights": "0"}, 23320 - 8000 - 800),            # accommodation and its 10% allowance removed
    ({"days": "2", "nights": "1"}, 15400),            # two parameters changed together
    ({"destinationName": "Cheapville"}, 10120),
    ({"travelCategory": "Budget"}, None),             # only check it recalculates and differs
])
def testChangesRecalculateAffectedCosts(confirmedPlanner, changes, expectedTotal):
    pending = confirmedPlanner.proposeChanges(changes)
    if expectedTotal is None:
        assert pending.breakdown.totalCost != 23320
    else:
        assert pending.breakdown.totalCost == expectedTotal


def testBudgetChangeUpdatesFeasibilityOnly(confirmedPlanner):
    pending = confirmedPlanner.proposeChanges({"budget": "20000"})
    assert pending.breakdown.totalCost == 23320
    assert pending.feasibilityStatus == "Over Budget"
    assert pending.difference == -3320


def testRepeatedBudgetChangesStayConsistent(confirmedPlanner):
    for budget in ["20000", "23320", "23321", "1000000", "5"]:
        pending = confirmedPlanner.proposeChanges({"budget": budget})
        assert pending.difference == int(budget) - 23320
        confirmedPlanner.cancelPending()
    assert confirmedPlanner.currentPlan.request.budget == 30000


def testMultipleParametersChangedTogether(confirmedPlanner):
    pending = confirmedPlanner.proposeChanges(
        {"budget": "12000", "travellers": "2", "days": "2", "nights": "1",
         "destinationName": "Cheapville"})
    request = pending.request
    assert (request.budget, request.travellers, request.days, request.nights) == (12000, 2, 2, 1)
    assert request.destinationName == "Cheapville"
    assert pending.breakdown.totalCost <= 12000
    assert pending.feasibilityStatus != "Over Budget"


def testInvalidChangeLeavesEverythingUnchanged(confirmedPlanner):
    oldPlan = confirmedPlanner.currentPlan
    with pytest.raises(ValidationError):
        confirmedPlanner.proposeChanges({"days": "1"})      # nights (2) would exceed days (1)
    assert confirmedPlanner.pendingPlan is None
    assert confirmedPlanner.currentPlan is oldPlan


def testIncompatibleDestinationChangeIsRejected(confirmedPlanner):
    with pytest.raises(TripPlanningError):
        confirmedPlanner.proposeChanges({"destinationName": "Atlantis"})


def testCancelledChangesDoNotOverwritePreviousPlan(confirmedPlanner, dataManager):
    oldPlan = confirmedPlanner.currentPlan
    confirmedPlanner.proposeChanges({"travellers": "2"})
    assert confirmedPlanner.hasPendingChanges()
    confirmedPlanner.cancelPending()
    assert confirmedPlanner.currentPlan is oldPlan
    assert confirmedPlanner.currentPlan.request.travellers == 4
    assert len(dataManager.loadTrips()) == 1            # nothing extra was saved


def testPendingChangesDoNotReplaceConfirmedPlan(confirmedPlanner):
    confirmedPlanner.proposeChanges({"travellers": "2"})
    assert confirmedPlanner.currentPlan.request.travellers == 4      # still the old plan
    assert confirmedPlanner.pendingPlan.request.travellers == 2


def testConfirmedChangesBecomeCurrentAndAreSaved(confirmedPlanner, dataManager):
    confirmedPlanner.proposeChanges({"travellers": "3"})
    newPlan = confirmedPlanner.confirmPending()
    assert confirmedPlanner.currentPlan is newPlan
    assert confirmedPlanner.pendingPlan is None
    savedTrips = dataManager.loadTrips()
    assert len(savedTrips) == 2
    assert savedTrips[-1]["breakdown"]["totalCost"] == 15290


def testConfirmWithoutPendingPlanFails(planner):
    with pytest.raises(TripPlanningError):
        planner.confirmPending()


def testExitingWithoutConfirmingKeepsOnlyConfirmedPlan(confirmedPlanner, dataManager,
                                                       testDestination, cheapDestination):
    confirmedPlanner.proposeChanges({"travellers": "2"})      # never confirmed
    restartedPlanner = TripPlanner([testDestination, cheapDestination], dataManager)
    restartedPlanner.loadSavedPlans()
    assert len(restartedPlanner.confirmedPlans) == 1
    assert restartedPlanner.currentPlan.request.travellers == 4


def testFailedSaveKeepsPreviousState(confirmedPlanner):
    # Make saving impossible by replacing the data manager with one that always fails
    class BrokenDataManager:
        warnings = []

        def saveTrips(self, trips):
            from utils.errors import DataFileError
            raise DataFileError("disk full")

    confirmedPlanner.dataManager = BrokenDataManager()
    oldPlan = confirmedPlanner.currentPlan
    confirmedPlanner.proposeChanges({"travellers": "2"})
    with pytest.raises(Exception):
        confirmedPlanner.confirmPending()
    assert confirmedPlanner.currentPlan is oldPlan
    assert len(confirmedPlanner.confirmedPlans) == 1


# ---------- Corrupted saved data ----------
def testCorruptedSavedTripsAreSkippedSafely(planner, dataManager, testDestination,
                                            cheapDestination, tmp_path):
    os.makedirs(dataManager.dataDirectory, exist_ok=True)
    brokenContent = {"confirmedTrips": [{"planId": "X"}, "garbage", 42]}
    with open(os.path.join(dataManager.dataDirectory, "trips.json"), "w") as fileHandle:
        json.dump(brokenContent, fileHandle)
    freshPlanner = TripPlanner([testDestination, cheapDestination], dataManager)
    skipped = freshPlanner.loadSavedPlans()
    assert skipped == 3
    assert freshPlanner.confirmedPlans == [] and freshPlanner.currentPlan is None
    assert any("corrupted" in warning for warning in dataManager.warnings)


def testInvalidJsonInTripsFileStartsEmpty(dataManager, testDestination, cheapDestination):
    os.makedirs(dataManager.dataDirectory, exist_ok=True)
    with open(os.path.join(dataManager.dataDirectory, "trips.json"), "w") as fileHandle:
        fileHandle.write("{ this is not json")
    freshPlanner = TripPlanner([testDestination, cheapDestination], dataManager)
    assert freshPlanner.loadSavedPlans() == 0
    assert freshPlanner.confirmedPlans == []


def testSavedPlanRoundTripKeepsAllValues(confirmedPlanner, dataManager, testDestination, cheapDestination):
    freshPlanner = TripPlanner([testDestination, cheapDestination], dataManager)
    freshPlanner.loadSavedPlans()
    loaded, original = freshPlanner.currentPlan, confirmedPlanner.currentPlan
    assert loaded.planId == original.planId
    assert loaded.breakdown == original.breakdown
    assert loaded.request.toDict() == original.request.toDict()
    assert loaded.isConfirmed is True


def testRecentActivityKeepsOnlyLastTenActions(planner, rawTripValues):
    request = planner.buildRequest(rawTripValues)
    for _ in range(15):
        planner.createPlan(request)
    assert len(planner.recentActivity) == 10
