"""Tests for services/trip_calculator.py (all expected numbers worked out by hand).

Testville / Standard / Bus / Hotel / from Islamabad, 4 travellers, 3 days, 2 nights:
  transport      = 1000 x 90% = 900 per person x 4        = 3,600
  rooms          = ceil(4 / 3)                            = 2
  accommodation  = 2000 x 2 rooms x 2 nights              = 8,000
  food           = 500 x 4 x 3 days                       = 6,000
  activities     = 200 x 4 x 3                            = 2,400
  miscellaneous  = 100 x 4 x 3                            = 1,200
  subtotal                                                = 21,200
  emergency 10%                                           = 2,120
  total                                                   = 23,320   (5,830 per person)
"""

import pytest

from models.destination import Destination
from utils.errors import DestinationDataError, TripPlanningError


def testFullBreakdownMatchesManualCalculation(calculator, testDestination, standardRequest):
    result = calculator.calculateBreakdown(testDestination, standardRequest)
    assert result.transportation == 3600
    assert result.roomsRequired == 2
    assert result.accommodation == 8000
    assert result.food == 6000
    assert result.activities == 2400
    assert result.miscellaneous == 1200
    assert result.subtotal == 21200
    assert result.emergencyAllowance == 2120
    assert result.totalCost == 23320
    assert result.costPerPerson == 5830


@pytest.mark.parametrize("travellers, capacity, expectedRooms", [
    (1, 3, 1), (3, 3, 1), (4, 3, 2), (6, 3, 2), (7, 3, 3), (50, 4, 13), (2, 1, 2),
])
def testRoomsRequiredUsesCeiling(calculator, travellers, capacity, expectedRooms):
    assert calculator.calculateRoomsRequired(travellers, capacity) == expectedRooms


def testZeroNightTripHasZeroAccommodation(calculator, testDestination, standardRequest):
    dayTrip = standardRequest.copyWith(days=1, nights=0)
    result = calculator.calculateBreakdown(testDestination, dayTrip)
    assert result.accommodation == 0
    assert result.roomsRequired == 2          # rooms are still counted, but cost nothing
    assert result.food == 500 * 4 * 1


def testMoreNightsCostMoreAccommodation(calculator, testDestination, standardRequest):
    twoNights = calculator.calculateBreakdown(testDestination, standardRequest)
    threeNights = calculator.calculateBreakdown(testDestination, standardRequest.copyWith(nights=3))
    assert threeNights.accommodation - twoNights.accommodation == 2000 * 2   # one night, 2 rooms


def testEmergencyAllowanceUsesConfiguredPercentage(testDestination, standardRequest):
    from services.trip_calculator import TripCostCalculator
    fifteenPercent = TripCostCalculator(emergencyPercent=15)
    result = fifteenPercent.calculateBreakdown(testDestination, standardRequest)
    assert result.emergencyAllowance == 3180      # 15% of 21,200
    assert result.totalCost == 24380


def testEmergencyAllowanceRoundsUp(testDestination, standardRequest):
    from services.trip_calculator import TripCostCalculator
    oddPercent = TripCostCalculator(emergencyPercent=1)   # 1% of 21,200 = 212 exactly
    assert oddPercent.calculateBreakdown(testDestination, standardRequest).emergencyAllowance == 212
    onePerson = standardRequest.copyWith(travellers=1, days=1, nights=0)
    result = oddPercent.calculateBreakdown(testDestination, onePerson)
    # subtotal 900 + 500 + 200 + 100 = 1700 -> 1% = 17
    assert result.emergencyAllowance == 17


def testDepartureCityChangesTransportOnly(calculator, testDestination, standardRequest):
    fromLahore = calculator.calculateBreakdown(testDestination, standardRequest.copyWith(departureCity="Lahore"))
    # 1000 x 115% = 1150, x 90% = 1035 per person, x 4
    assert fromLahore.transportation == 4140
    assert fromLahore.food == 6000


def testLocalTripUsesSmallTransportCost(calculator, testDestination, standardRequest):
    local = calculator.calculateBreakdown(testDestination, standardRequest.copyWith(departureCity="Islamabad", destinationName="Testville"))
    sameCity = Destination.fromDict({**testDestination.toDict(), "name": "Islamabad"})
    result = calculator.calculateBreakdown(sameCity, standardRequest.copyWith(destinationName="Islamabad"))
    assert result.transportation < local.transportation
    assert result.transportation == 90 * 4        # 1000 x 10% = 100, x 90% = 90


def testOnePersonTripCostsLessThanFour(calculator, testDestination, standardRequest):
    one = calculator.calculateBreakdown(testDestination, standardRequest.copyWith(travellers=1))
    four = calculator.calculateBreakdown(testDestination, standardRequest)
    assert one.totalCost < four.totalCost
    assert one.roomsRequired == 1


@pytest.mark.parametrize("changes", [
    {"travelCategory": "Premium"},            # Testville has no Premium prices
    {"transportPreference": "Flight"},        # Testville has no flights
    {"accommodationPreference": "Resort"},    # Testville has no resorts
])
def testUnsupportedOptionsAreRejected(calculator, testDestination, standardRequest, changes):
    with pytest.raises(TripPlanningError):
        calculator.calculateBreakdown(testDestination, standardRequest.copyWith(**changes))


def testMissingCostCategoryRaisesError(testDestination):
    with pytest.raises(DestinationDataError):
        testDestination.getCosts("Premium")


@pytest.mark.parametrize("brokenData", [
    {"costs": {}},                                                       # no cost information
    {"costs": {"Standard": {"transportPerPerson": 100}}},                # missing price fields
    {"roomCapacity": 0},                                                 # impossible capacity
    {"category": "Deserts"},                                             # unknown category
    {"name": ""},                                                        # missing name
])
def testInvalidDestinationDataIsRejected(testDestination, brokenData):
    data = {**testDestination.toDict(), **brokenData}
    with pytest.raises(DestinationDataError):
        Destination.fromDict(data)


def testNegativePriceInDestinationDataIsRejected(testDestination):
    data = testDestination.toDict()
    data["costs"]["Standard"]["roomPerNight"] = -5
    with pytest.raises(DestinationDataError):
        Destination.fromDict(data)
