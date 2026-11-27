"""TripCostCalculator: turns a trip request into a full cost breakdown."""

from models.trip import CostBreakdown
from utils.calculations import applyPercentage, ceilDivide
from utils.constants import (
    ACCOMMODATION_PERCENT, DEPARTURE_CITY_PERCENT, EMERGENCY_PERCENT,
    LOCAL_TRIP_PERCENT, TRANSPORT_PERCENT,
)
from utils.errors import TripPlanningError


class TripCostCalculator:
    """Does all trip money calculations.

    Assumptions (also explained in the README):
      * Prices come from the destination JSON file and are only estimates.
      * Transport = base price x departure-city % x transport-choice % x travellers.
      * Rooms = ceiling(travellers / room capacity).
      * Accommodation = room price x accommodation-choice % x rooms x nights.
      * Food, activities and miscellaneous are charged per person per day.
      * Emergency allowance = a percentage of the subtotal, rounded up.
    """

    def __init__(self, emergencyPercent=EMERGENCY_PERCENT):
        self.emergencyPercent = emergencyPercent

    def calculateRoomsRequired(self, travellers, roomCapacity):
        """Rooms needed so that everyone has a bed (rounded up)."""
        return ceilDivide(travellers, roomCapacity)

    def calculateTransportPerPerson(self, destination, request, baseCost):
        """Adjust the base transport price for departure city and transport choice."""
        if request.departureCity.lower() == destination.name.lower():
            cityPercent = LOCAL_TRIP_PERCENT          # travelling within the same city
        else:
            cityPercent = DEPARTURE_CITY_PERCENT.get(request.departureCity)
            if cityPercent is None:
                raise TripPlanningError(f"Unknown departure city '{request.departureCity}'.")
        priceAfterCity = applyPercentage(baseCost, cityPercent)
        return applyPercentage(priceAfterCity, TRANSPORT_PERCENT[request.transportPreference])

    def checkRequestMatchesDestination(self, destination, request):
        """Make sure the destination really offers what the request asks for."""
        if not destination.supportsTravelCategory(request.travelCategory):
            raise TripPlanningError(
                f"{destination.name} does not offer the {request.travelCategory} category."
            )
        if not destination.supportsTransport(request.transportPreference):
            raise TripPlanningError(
                f"{request.transportPreference} transport is not available for {destination.name}."
            )
        if not destination.supportsAccommodation(request.accommodationPreference):
            raise TripPlanningError(
                f"{request.accommodationPreference} accommodation is not available "
                f"in {destination.name}."
            )

    def calculateBreakdown(self, destination, request):
        """Return a CostBreakdown namedtuple for this destination and request."""
        self.checkRequestMatchesDestination(destination, request)
        costs = destination.getCosts(request.travelCategory)

        # Transportation: price per person x number of travellers
        transportPerPerson = self.calculateTransportPerPerson(
            destination, request, costs["transportPerPerson"])
        transportation = transportPerPerson * request.travellers

        # Accommodation: only charged for nights; zero nights means zero cost
        roomsRequired = self.calculateRoomsRequired(request.travellers, destination.roomCapacity)
        roomPrice = applyPercentage(costs["roomPerNight"],
                                    ACCOMMODATION_PERCENT[request.accommodationPreference])
        accommodation = roomPrice * roomsRequired * request.nights

        # Per-person-per-day costs use the number of DAYS (not nights)
        personDays = request.travellers * request.days
        food = costs["foodPerPersonPerDay"] * personDays
        activities = costs["activitiesPerPersonPerDay"] * personDays
        miscellaneous = costs["miscPerPersonPerDay"] * personDays

        subtotal = transportation + accommodation + food + activities + miscellaneous
        emergencyAllowance = applyPercentage(subtotal, self.emergencyPercent, roundUp=True)
        totalCost = subtotal + emergencyAllowance
        costPerPerson = ceilDivide(totalCost, request.travellers)

        return CostBreakdown(
            transportation=transportation, roomsRequired=roomsRequired,
            accommodation=accommodation, food=food, activities=activities,
            miscellaneous=miscellaneous, subtotal=subtotal,
            emergencyAllowance=emergencyAllowance, totalCost=totalCost,
            costPerPerson=costPerPerson,
        )
