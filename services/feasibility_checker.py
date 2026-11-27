"""TripFeasibilityChecker: decides if a trip fits inside the budget."""

from collections import namedtuple

# difference = budget - total cost (positive = money left, negative = shortage)
FeasibilityResult = namedtuple("FeasibilityResult", ["status", "difference"])


class TripFeasibilityChecker:
    """Compares the total estimated cost with the available budget."""

    WITHIN_BUDGET = "Within Budget"
    EXACTLY_WITHIN_BUDGET = "Exactly Within Budget"
    OVER_BUDGET = "Over Budget"

    def check(self, totalCost, budget):
        """Classify the plan using whole-rupee comparisons (no rounding errors)."""
        difference = budget - totalCost
        if difference > 0:
            status = self.WITHIN_BUDGET
        elif difference == 0:
            status = self.EXACTLY_WITHIN_BUDGET
        else:
            status = self.OVER_BUDGET
        return FeasibilityResult(status, difference)

    def isAffordable(self, totalCost, budget):
        """True when the full cost fits (including an exact match)."""
        return totalCost <= budget

    def describe(self, result):
        """Plain-English explanation of a feasibility result."""
        if result.status == self.OVER_BUDGET:
            return f"Over budget: you are short by PKR {abs(result.difference):,}."
        if result.status == self.EXACTLY_WITHIN_BUDGET:
            return "The estimated cost matches your budget exactly (PKR 0 left)."
        return f"Within budget: PKR {result.difference:,} remains."
