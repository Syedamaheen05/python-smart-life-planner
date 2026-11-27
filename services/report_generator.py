"""Report generators: turn trip plans and budgets into plain summary dictionaries.

ReportGenerator is the parent class; the trip and budget generators
inherit from it. The PDF module only draws these summaries.
"""

import uuid
from datetime import datetime

from models.budget import Budget
from models.trip import TripPlan
from utils.calculations import formatPkr
from utils.errors import BudgetError, TripPlanningError


class ReportGenerator:
    """Shared behaviour: unique report IDs and the report date."""

    def __init__(self, reportPrefix):
        self.reportPrefix = reportPrefix

    def generateReportId(self):
        """Unique ID such as TRIP-20260301-4F9A1C."""
        return f"{self.reportPrefix}-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"

    def getReportDate(self):
        return datetime.now().strftime("%Y-%m-%d")

    def buildSummary(self, source):
        """Child classes must provide their own version of this method."""
        raise NotImplementedError("Child classes must implement buildSummary().")


class TripReportGenerator(ReportGenerator):
    """Builds the summary for a confirmed trip plan."""

    def __init__(self):
        super().__init__("TRIP")

    def buildSummary(self, plan):
        if not isinstance(plan, TripPlan):
            raise TripPlanningError("Invalid trip plan: cannot build a report.")
        request, breakdown = plan.request, plan.breakdown
        return {
            "reportType": "trip",
            "reportId": self.generateReportId(),
            "reportDate": self.getReportDate(),
            "planId": plan.planId,
            "destination": request.destinationName,
            "departureCity": request.departureCity,
            "travellers": request.travellers,
            "days": request.days,
            "nights": request.nights,
            "travelCategory": request.travelCategory,
            "transportPreference": request.transportPreference,
            "accommodationPreference": request.accommodationPreference,
            "breakdown": breakdown._asdict(),
            "budget": request.budget,
            "difference": plan.difference,
            "feasibilityStatus": plan.feasibilityStatus,
            "itinerary": plan.itinerary,
        }

    def buildTextSummary(self, plan):
        """Short multi-line text used in the terminal."""
        summary = self.buildSummary(plan)
        costs = summary["breakdown"]
        return "\n".join([
            f"Destination      : {summary['destination']} (from {summary['departureCity']})",
            f"Travellers       : {summary['travellers']}   Days: {summary['days']}   Nights: {summary['nights']}",
            f"Transportation   : {formatPkr(costs['transportation'])}",
            f"Accommodation    : {formatPkr(costs['accommodation'])} ({costs['roomsRequired']} room(s))",
            f"Food             : {formatPkr(costs['food'])}",
            f"Activities       : {formatPkr(costs['activities'])}",
            f"Miscellaneous    : {formatPkr(costs['miscellaneous'])}",
            f"Emergency        : {formatPkr(costs['emergencyAllowance'])}",
            f"TOTAL            : {formatPkr(costs['totalCost'])}",
            f"Cost per person  : {formatPkr(costs['costPerPerson'])}",
            f"Budget           : {formatPkr(summary['budget'])}",
            f"Status           : {summary['feasibilityStatus']} ({formatPkr(summary['difference'])})",
        ])


class BudgetReportGenerator(ReportGenerator):
    """Builds the summary for a monthly budget."""

    def __init__(self):
        super().__init__("BUD")

    def buildSummary(self, budget):
        if not isinstance(budget, Budget):
            raise BudgetError("Invalid budget: cannot build a report.")
        rows = budget.buildCategoryRows()
        return {
            "reportType": "budget",
            "reportId": self.generateReportId(),
            "reportDate": self.getReportDate(),
            "month": budget.month,
            "budgetType": budget.budgetType,
            "totalAmount": budget.totalAmount,
            "rows": [row._asdict() for row in rows],
            "totalPlanned": budget.calculateTotalPlanned(),
            "totalActual": budget.calculateTotalActual(),
            "remainingBalance": budget.calculateRemainingBalance(),
            "unallocated": budget.calculateUnallocated(),
            "savings": budget.calculateSavings(),
            "savingsPercent": budget.calculateSavingsPercent(),
            "overspentCategories": [
                {"category": name, "planned": planned, "actual": actual, "excess": excess}
                for name, planned, actual, excess in budget.findOverspentCategories()],
            "overallOverspent": budget.isOverallOverspent(),
            "plannedOverBudget": budget.isPlannedOverBudget(),
            "expenseCount": len(budget.getAllExpenses()),
        }
