"""TripPlanner: creates, modifies, confirms and saves trip plans."""

from collections import deque

from models.trip import TripPlan, TripRequest
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import TripOptimizer
from utils.constants import (
    ACCOMMODATION_PERCENT, DEPARTURE_CITY_PERCENT, RECENT_ACTIVITY_LIMIT,
    TRANSPORT_PERCENT,
)
from utils.errors import SmartLifePlannerError, TripPlanningError, ValidationError
from utils.validators import (
    validateBudget, validateChoice, validateDays, validateNights,
    validateTravelCategory, validateTravellers,
)


class TripPlanner:
    """Coordinates the calculator, checker and optimizer.

    State kept by this class:
      * confirmedPlans - plans the user confirmed (saved to disk)
      * currentPlan    - the latest confirmed plan
      * pendingPlan    - a proposed plan waiting for confirm or cancel
    A pending plan never replaces the current plan until it is confirmed.
    """

    def __init__(self, destinations, dataManager=None, calculator=None,
                 checker=None, optimizer=None):
        self.destinations = list(destinations)
        self.dataManager = dataManager
        self.calculator = calculator or TripCostCalculator()
        self.checker = checker or TripFeasibilityChecker()
        self.optimizer = optimizer or TripOptimizer(self.calculator, self.checker, self.destinations)

        self.confirmedPlans = []
        self.currentPlan = None
        self.pendingPlan = None
        self.recentActivity = deque(maxlen=RECENT_ACTIVITY_LIMIT)   # last few actions

    # ---------- Destination lookups ----------
    def findDestination(self, name):
        """Case-insensitive destination search; raises if unknown."""
        destination = self.optimizer.findDestination(name)
        if destination is None:
            knownNames = ", ".join(item.name for item in self.destinations)
            raise TripPlanningError(f"Unknown destination '{name}'. Available: {knownNames}.")
        return destination

    def listDestinations(self, destinationType="Any"):
        return [item for item in self.destinations
                if destinationType == "Any" or item.category == destinationType]

    # ---------- Request creation and validation ----------
    def buildRequest(self, rawValues, requireDestination=True):
        """Validate raw user input and return a clean TripRequest."""
        budget = validateBudget(rawValues.get("budget"))
        travellers = validateTravellers(rawValues.get("travellers"))
        days = validateDays(rawValues.get("days"))
        nights = validateNights(rawValues.get("nights"), days)
        travelCategory = validateTravelCategory(rawValues.get("travelCategory"))
        transport = validateChoice(rawValues.get("transportPreference"),
                                   list(TRANSPORT_PERCENT), "Transport preference")
        accommodation = validateChoice(rawValues.get("accommodationPreference"),
                                       list(ACCOMMODATION_PERCENT), "Accommodation preference")
        departureCity = validateChoice(rawValues.get("departureCity"),
                                       list(DEPARTURE_CITY_PERCENT), "Departure city")

        destinationName = ""
        if requireDestination:
            destinationName = self.findDestination(rawValues.get("destinationName", "")).name

        return TripRequest(departureCity, destinationName, budget, travellers, days,
                           nights, travelCategory, transport, accommodation)

    # ---------- Plan creation ----------
    def evaluateRequest(self, request):
        """Calculate costs, feasibility and itinerary WITHOUT changing any saved state."""
        destination = self.findDestination(request.destinationName)
        breakdown = self.calculator.calculateBreakdown(destination, request)
        result = self.checker.check(breakdown.totalCost, request.budget)
        itinerary = self.buildItinerary(destination, request, breakdown.roomsRequired)
        return TripPlan(request, breakdown, result.status, result.difference, itinerary)

    def createPlan(self, request):
        """Create a plan and keep it as pending until the user confirms it."""
        self.pendingPlan = self.evaluateRequest(request)
        self.recentActivity.append(f"Created plan for {request.destinationName}")
        return self.pendingPlan

    def recommendDestinations(self, request, destinationType="Any"):
        """Compare all destinations for a request that has no destination yet."""
        return self.optimizer.compareDestinations(request, destinationType)

    # ---------- Dynamic modification ----------
    def proposeChanges(self, changes):
        """Apply one or more changed fields to the current plan as a PENDING plan.

        `changes` uses the same keys as a request (budget, travellers, days,
        nights, destinationName, travelCategory, ...). Everything is
        revalidated and recalculated; the current plan is not touched.
        """
        if self.currentPlan is None:
            raise TripPlanningError("There is no confirmed plan to modify yet.")
        if not changes:
            raise TripPlanningError("No changes were given.")
        mergedValues = self.currentPlan.request.toDict()
        mergedValues.update(changes)
        newRequest = self.buildRequest(mergedValues)
        return self.createPlan(newRequest)

    def hasPendingChanges(self):
        return self.pendingPlan is not None

    def confirmPending(self):
        """Make the pending plan the confirmed one and save it."""
        if self.pendingPlan is None:
            raise TripPlanningError("There is no pending plan to confirm.")
        plan = self.pendingPlan
        # Save first: if saving fails, the previous state stays unchanged
        if self.dataManager is not None:
            savedPlans = [item.toDict() for item in self.confirmedPlans]
            confirmedCopy = plan.toDict()
            confirmedCopy["isConfirmed"] = True
            self.dataManager.saveTrips(savedPlans + [confirmedCopy])
        plan.markConfirmed()
        self.confirmedPlans.append(plan)
        self.currentPlan = plan
        self.pendingPlan = None
        self.recentActivity.append(f"Confirmed plan {plan.planId}")
        return plan

    def cancelPending(self):
        """Throw away the pending plan. The confirmed plan stays as it was."""
        if self.pendingPlan is not None:
            self.recentActivity.append("Cancelled pending changes")
        self.pendingPlan = None

    # ---------- Saved data ----------
    def loadSavedPlans(self):
        """Load confirmed plans from disk, skipping any corrupted entries."""
        if self.dataManager is None:
            return 0
        skippedCount = 0
        for entry in self.dataManager.loadTrips():
            try:
                self.confirmedPlans.append(TripPlan.fromDict(entry))
            except (KeyError, TypeError, ValueError, AttributeError):
                skippedCount += 1
        if skippedCount:
            self.dataManager.warnings.append(
                f"{skippedCount} saved trip(s) were corrupted and skipped.")
        if self.confirmedPlans:
            self.currentPlan = self.confirmedPlans[-1]
        return skippedCount

    # ---------- Optimization ----------
    def getOptimizationReport(self, request, destinationType="Any"):
        return self.optimizer.buildOptimizationReport(request, destinationType)

    # ---------- Itinerary ----------
    def buildItinerary(self, destination, request, roomsRequired):
        """Build a day-by-day plan that fits the real number of days and nights."""
        attractions = destination.attractions or ["local sightseeing"]
        activities = destination.activities or ["leisure time"]
        itinerary = []

        for dayNumber in range(1, request.days + 1):
            items = []
            isFirstDay = dayNumber == 1
            isLastDay = dayNumber == request.days

            if isFirstDay:
                items.append(f"Depart from {request.departureCity} by {request.transportPreference}.")
                items.append(f"Travel to {destination.name} ({destination.region}) and arrive.")
                if request.nights > 0:
                    items.append(
                        f"Check in to {request.accommodationPreference} "
                        f"({roomsRequired} room(s) for {request.travellers} traveller(s)).")

            # Rotate through the attraction list so each day looks different
            firstSight = attractions[(dayNumber - 1) % len(attractions)]
            secondSight = attractions[dayNumber % len(attractions)]
            if request.days == 1:
                items.append(f"Sightseeing: {firstSight} and {secondSight}.")
            elif isFirstDay:
                items.append(f"Evening visit: {firstSight}.")
            elif isLastDay:
                items.append(f"Morning visit: {firstSight}.")
            else:
                items.append(f"Sightseeing: {firstSight} and {secondSight}.")
            items.append(f"Activity: {activities[(dayNumber - 1) % len(activities)]}.")

            if dayNumber <= request.nights:
                items.append(f"Overnight stay at {request.accommodationPreference}.")
            if isLastDay:
                if request.nights > 0:
                    items.append("Check out of the accommodation.")
                items.append(f"Return journey to {request.departureCity} by {request.transportPreference}.")

            title = "Departure and arrival" if isFirstDay else (
                "Return day" if isLastDay else "Exploration")
            if request.days == 1:
                title = "Day trip"
            itinerary.append({"day": dayNumber, "title": title, "items": items})
        return itinerary
