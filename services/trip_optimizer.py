"""TripOptimizer: finds affordable alternatives for a plan that is over budget.

Nothing here is hard-coded: every alternative is fully recalculated with
the TripCostCalculator and is only recommended if its complete cost fits.
"""

from collections import namedtuple

from utils.constants import ACCOMMODATION_PERCENT, TRANSPORT_PERCENT, TRAVEL_CATEGORIES
from utils.errors import SmartLifePlannerError

# One alternative plan: a label, the changed request and its costs
AlternativePlan = namedtuple("AlternativePlan",
                             ["label", "request", "breakdown", "remaining", "score"])

# One row when comparing destinations
DestinationOption = namedtuple("DestinationOption",
                               ["destinationName", "category", "totalCost", "remaining", "status"])

# Weights used when ranking alternatives (they add up to 100)
WEIGHT_DESTINATION = 25
WEIGHT_TRAVELLERS = 25
WEIGHT_DAYS = 25
WEIGHT_AFFORDABILITY = 15
WEIGHT_REMAINING = 10


class TripOptimizer:
    """Calculates ways to make an unaffordable trip fit the budget."""

    def __init__(self, calculator, checker, destinations):
        self.calculator = calculator
        self.checker = checker
        # Dictionary lookup by lower-case name for quick access
        self.destinationsByName = {item.name.lower(): item for item in destinations}
        self.destinations = list(destinations)

    # ---------- Helpers ----------
    def findDestination(self, name):
        return self.destinationsByName.get(str(name).strip().lower())

    def tryBreakdown(self, request):
        """Return the breakdown for a request, or None if it cannot be priced."""
        destination = self.findDestination(request.destinationName)
        if destination is None:
            return None
        try:
            return self.calculator.calculateBreakdown(destination, request)
        except SmartLifePlannerError:
            return None   # this destination does not support the request

    def makeAlternative(self, label, request, originalRequest, destinationFilter):
        """Price a changed request; return an AlternativePlan only if it fits the budget."""
        breakdown = self.tryBreakdown(request)
        if breakdown is None or not self.checker.isAffordable(breakdown.totalCost, request.budget):
            return None
        remaining = request.budget - breakdown.totalCost
        score = self.scoreAlternative(originalRequest, request, breakdown, destinationFilter)
        return AlternativePlan(label, request, breakdown, remaining, score)

    # ---------- Alternative 1: increase the budget ----------
    def calculateMinimumBudget(self, request):
        """Minimum budget needed for the current plan, and how much more is needed."""
        breakdown = self.tryBreakdown(request)
        if breakdown is None:
            return None
        return breakdown.totalCost, max(0, breakdown.totalCost - request.budget)

    # ---------- Alternative 2: reduce travellers ----------
    def findMaxTravellers(self, request):
        """Largest group (smaller than the current one) that fits; None if not even one."""
        for travellerCount in range(request.travellers, 0, -1):
            smallerRequest = request.copyWith(travellers=travellerCount)
            breakdown = self.tryBreakdown(smallerRequest)
            if breakdown and self.checker.isAffordable(breakdown.totalCost, request.budget):
                return travellerCount
        return None

    # ---------- Alternative 3: reduce duration ----------
    def findFeasibleDuration(self, request):
        """Longest (days, nights) that fits, keeping the same gap between days and nights."""
        daysMinusNights = request.days - request.nights
        for dayCount in range(request.days, 0, -1):
            nightCount = max(0, dayCount - daysMinusNights)
            shorterRequest = request.copyWith(days=dayCount, nights=nightCount)
            breakdown = self.tryBreakdown(shorterRequest)
            if breakdown and self.checker.isAffordable(breakdown.totalCost, request.budget):
                return dayCount, nightCount
        return None   # even the minimum practical trip (1 day) is too expensive

    # ---------- Alternative 4: change destination ----------
    def compareDestinations(self, request, destinationType="Any"):
        """Price every compatible destination, keeping all other settings.

        Returns (options sorted cheapest first, names skipped because the
        destination does not offer the requested category or preferences).
        """
        options = []
        skippedNames = []
        for destination in self.destinations:
            if destinationType != "Any" and destination.category != destinationType:
                continue
            candidate = request.copyWith(destinationName=destination.name)
            breakdown = self.tryBreakdown(candidate)
            if breakdown is None:
                skippedNames.append(destination.name)
                continue
            result = self.checker.check(breakdown.totalCost, request.budget)
            options.append(DestinationOption(destination.name, destination.category,
                                             breakdown.totalCost, result.difference,
                                             result.status))
        options.sort(key=lambda option: option.totalCost)
        return options, skippedNames

    def findAlternativeDestinations(self, request, destinationType="Any"):
        alternatives = []
        options, _ = self.compareDestinations(request, destinationType)
        for option in options:
            if option.destinationName == request.destinationName or option.remaining < 0:
                continue
            candidate = request.copyWith(destinationName=option.destinationName)
            alternative = self.makeAlternative(
                f"Change destination to {option.destinationName}",
                candidate, request, destinationType)
            if alternative:
                alternatives.append(alternative)
        return alternatives

    # ---------- Alternative 5: adjust preferences ----------
    def findPreferenceAlternatives(self, request, destinationType="Any"):
        """Try every transport/accommodation/category combination at the same destination."""
        alternatives = []
        destination = self.findDestination(request.destinationName)
        if destination is None:
            return alternatives
        currentCategoryIndex = TRAVEL_CATEGORIES.index(request.travelCategory)
        # Only the current category or cheaper ones are offered
        for travelCategory in TRAVEL_CATEGORIES[:currentCategoryIndex + 1]:
            for transport in TRANSPORT_PERCENT:
                for accommodation in ACCOMMODATION_PERCENT:
                    candidate = request.copyWith(
                        travelCategory=travelCategory, transportPreference=transport,
                        accommodationPreference=accommodation)
                    if candidate.toDict() == request.toDict():
                        continue
                    label = (f"Use {travelCategory} category, {transport} transport, "
                             f"{accommodation} stay")
                    alternative = self.makeAlternative(label, candidate, request, destinationType)
                    if alternative:
                        alternatives.append(alternative)
        return alternatives

    # ---------- Alternative 6: rank everything ----------
    def scoreAlternative(self, originalRequest, newRequest, breakdown, destinationType):
        """Score 0-100 using five weighted factors (higher is better)."""
        # 1. Destination preference: same place is best, same type is next
        if newRequest.destinationName == originalRequest.destinationName:
            destinationScore = WEIGHT_DESTINATION
        else:
            newDestination = self.findDestination(newRequest.destinationName)
            matchesType = destinationType == "Any" or (
                newDestination is not None and newDestination.category == destinationType)
            destinationScore = WEIGHT_DESTINATION * (0.6 if matchesType else 0.3)

        # 2 and 3. Share of travellers and days that are kept
        travellersScore = WEIGHT_TRAVELLERS * newRequest.travellers / originalRequest.travellers
        daysScore = WEIGHT_DAYS * newRequest.days / originalRequest.days

        # 4. Affordability: how much cheaper than the original plan's cost
        originalBreakdown = self.tryBreakdown(originalRequest)
        if originalBreakdown and originalBreakdown.totalCost > 0:
            savingRatio = 1 - breakdown.totalCost / originalBreakdown.totalCost
            affordabilityScore = WEIGHT_AFFORDABILITY * min(1, max(0, savingRatio))
        else:
            affordabilityScore = 0

        # 5. Remaining budget as a share of the whole budget
        remainingScore = WEIGHT_REMAINING * (newRequest.budget - breakdown.totalCost) / newRequest.budget

        return round(destinationScore + travellersScore + daysScore
                     + affordabilityScore + remainingScore, 2)

    def buildOptimizationReport(self, request, destinationType="Any"):
        """Collect every alternative for an over-budget plan into one dictionary."""
        report = {"messages": [], "alternatives": []}

        # Alternative 1: more budget
        minimumInfo = self.calculateMinimumBudget(request)
        if minimumInfo is None:
            report["messages"].append("This plan cannot be priced, so no alternatives exist.")
            return report
        report["minimumBudget"], report["additionalBudget"] = minimumInfo

        # Alternative 2: fewer travellers
        report["maxTravellers"] = self.findMaxTravellers(request)
        if report["maxTravellers"] is None:
            report["messages"].append(
                "The budget is not enough for even one traveller on this plan.")
        elif report["maxTravellers"] < request.travellers:
            smallerRequest = request.copyWith(travellers=report["maxTravellers"])
            alternative = self.makeAlternative(
                f"Reduce travellers to {report['maxTravellers']}",
                smallerRequest, request, destinationType)
            if alternative:
                report["alternatives"].append(alternative)

        # Alternative 3: shorter trip
        report["feasibleDuration"] = self.findFeasibleDuration(request)
        if report["feasibleDuration"] is None:
            report["messages"].append(
                "Even the minimum practical trip (1 day) is unaffordable at this destination.")
        elif report["feasibleDuration"] != (request.days, request.nights):
            dayCount, nightCount = report["feasibleDuration"]
            shorterRequest = request.copyWith(days=dayCount, nights=nightCount)
            alternative = self.makeAlternative(
                f"Shorten trip to {dayCount} day(s) and {nightCount} night(s)",
                shorterRequest, request, destinationType)
            if alternative:
                report["alternatives"].append(alternative)

        # Alternatives 4 and 5: other destinations and other preferences
        destinationAlternatives = self.findAlternativeDestinations(request, destinationType)
        report["alternatives"].extend(destinationAlternatives)
        report["alternatives"].extend(self.findPreferenceAlternatives(request, destinationType))
        if not destinationAlternatives:
            report["messages"].append(
                "No other destination is affordable with the same settings.")

        # Alternative 6: rank all feasible plans (best score first, then most money left)
        report["alternatives"].sort(key=lambda item: (-item.score, -item.remaining))
        if not report["alternatives"]:
            report["messages"].append(
                "No alternative plan fits the budget. Increase the budget or relax your constraints.")
        return report
