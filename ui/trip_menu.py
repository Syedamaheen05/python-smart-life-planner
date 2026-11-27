"""Menu for the Pakistan Trip Planner module."""

from services.report_generator import TripReportGenerator
from ui.console_helpers import (
    askFromList, askMenuChoice, askValidated, askYesNo, printHeader, printTable,
)
from utils.calculations import formatPkr
from utils.constants import (
    ACCOMMODATION_PERCENT, DEPARTURE_CITY_PERCENT, DESTINATION_FILTERS,
    TRANSPORT_PERCENT, TRAVEL_CATEGORIES,
)
from utils.errors import SmartLifePlannerError
from utils.validators import (
    validateBudget, validateDays, validateMenuChoice, validateNights,
    validateTravellers,
)

# Fields the user may change later: (label, key inside the request)
MODIFIABLE_FIELDS = [
    ("Budget", "budget"), ("Travellers", "travellers"),
    ("Destination", "destinationName"), ("Days", "days"), ("Nights", "nights"),
    ("Travel category", "travelCategory"), ("Transportation", "transportPreference"),
    ("Accommodation", "accommodationPreference"), ("Departure city", "departureCity"),
]


class TripMenu:
    """Talks to the user and calls TripPlanner for all the real work."""

    def __init__(self, planner, createPdfCallback):
        self.planner = planner
        self.createPdfCallback = createPdfCallback     # function(plan) -> pdf path
        self.reportGenerator = TripReportGenerator()

    def run(self):
        """Show the submenu until the user goes back."""
        while True:
            printHeader("Pakistan Trip Planner")
            print("  (All costs are ESTIMATES, not guaranteed market prices.)")
            choice = askMenuChoice([
                "Plan a new trip", "View current plan", "Modify current plan",
                "Alternatives and optimization", "View day-wise itinerary",
                "Browse destinations", "Generate PDF report", "Back to main menu"])
            try:
                if choice == 1:
                    self.planNewTrip()
                elif choice == 2:
                    self.showCurrentPlan()
                elif choice == 3:
                    self.modifyPlan()
                elif choice == 4:
                    self.showAlternatives()
                elif choice == 5:
                    self.showItinerary()
                elif choice == 6:
                    self.browseDestinations()
                elif choice == 7:
                    self.generatePdf()
                else:
                    return
            except SmartLifePlannerError as error:
                print(f"\n  ! {error}")

    # ---------- Display helpers ----------
    def printPlan(self, plan):
        print()
        print(self.reportGenerator.buildTextSummary(plan))
        print(f"  Plan ID: {plan.planId}")

    def requireCurrentPlan(self):
        if self.planner.currentPlan is None:
            print("\n  No confirmed plan yet. Choose 'Plan a new trip' first.")
            return None
        return self.planner.currentPlan

    # ---------- 1. Plan a new trip ----------
    def planNewTrip(self):
        printHeader("Plan a New Trip")
        rawValues = {
            "budget": askValidated("Available budget (PKR): ", validateBudget),
            "travellers": askValidated("Number of travellers: ", validateTravellers),
        }
        rawValues["departureCity"] = askFromList("Departure city:", DEPARTURE_CITY_PERCENT)
        days = askValidated("Number of days: ", validateDays)
        rawValues["days"] = days
        rawValues["nights"] = askValidated(
            f"Number of nights (0 to {days}): ", lambda value: validateNights(value, days))

        knowsDestination = askMenuChoice(
            ["I know my destination", "Recommend destinations for me"]) == 1

        if knowsDestination:
            destination = self.planner.findDestination(askFromList(
                "Destination:", [item.name for item in self.planner.destinations]))
            rawValues["destinationName"] = destination.name
            rawValues["travelCategory"] = askFromList("Travel category:", destination.travelCategories)
            rawValues["transportPreference"] = askFromList("Transport:", destination.transportOptions)
            rawValues["accommodationPreference"] = askFromList("Accommodation:", destination.accommodationOptions)
            request = self.planner.buildRequest(rawValues)
        else:
            destinationType = askFromList("Destination type:", DESTINATION_FILTERS)
            rawValues["travelCategory"] = askFromList("Travel category:", TRAVEL_CATEGORIES)
            rawValues["transportPreference"] = askFromList("Transport:", TRANSPORT_PERCENT)
            rawValues["accommodationPreference"] = askFromList("Accommodation:", ACCOMMODATION_PERCENT)
            baseRequest = self.planner.buildRequest(rawValues, requireDestination=False)
            options, skippedNames = self.planner.recommendDestinations(baseRequest, destinationType)
            if not options:
                print("\n  No destination matches your type and preferences.")
                return
            printTable(["#", "Destination", "Total cost", "Budget left", "Status"],
                       [[number, option.destinationName, formatPkr(option.totalCost),
                         formatPkr(option.remaining), option.status]
                        for number, option in enumerate(options, start=1)])
            if skippedNames:
                print(f"  Skipped (do not offer your category/preferences): {', '.join(skippedNames)}")
            if not any(option.remaining >= 0 for option in options):
                self.explainNoAffordableDestination(baseRequest, options[0], destinationType)
            # 0 lets the user go back and change the budget, group size or duration
            validNumbers = list(range(0, len(options) + 1))
            pickedNumber = askValidated(
                "Pick a destination number (0 to go back): ",
                lambda value: validateMenuChoice(value, validNumbers))
            if pickedNumber == 0:
                print("\n  Cancelled. Try again with a different budget, group size or duration.")
                return
            request = baseRequest.copyWith(destinationName=options[pickedNumber - 1].destinationName)

        plan = self.planner.createPlan(request)
        self.printPlan(plan)
        self.askConfirmation("Confirm and save this plan?")

    def explainNoAffordableDestination(self, baseRequest, cheapestOption, destinationType):
        """Tell the user what would make the cheapest destination affordable."""
        print("\n  No destination is affordable with these settings.")
        cheapestRequest = baseRequest.copyWith(destinationName=cheapestOption.destinationName)
        report = self.planner.getOptimizationReport(cheapestRequest, destinationType)
        print(f"  The cheapest option is {cheapestOption.destinationName}. To afford it you could:")
        print(f"   - raise the budget to {formatPkr(report['minimumBudget'])} "
              f"(extra {formatPkr(report['additionalBudget'])}), or")
        if report["maxTravellers"]:
            print(f"   - travel with at most {report['maxTravellers']} traveller(s), or")
        if report["feasibleDuration"]:
            print(f"   - shorten the trip to {report['feasibleDuration'][0]} day(s) "
                  f"and {report['feasibleDuration'][1]} night(s), or")
        print("   - choose the Budget category with Bus transport and a Guest House.")

    # ---------- Confirm or cancel the pending plan ----------
    def askConfirmation(self, questionText):
        if askYesNo(questionText):
            plan = self.planner.confirmPending()
            print(f"\n  Plan {plan.planId} confirmed and saved.")
        else:
            self.planner.cancelPending()
            print("\n  Cancelled. Your previous confirmed plan (if any) is unchanged.")

    # ---------- 2. View current plan ----------
    def showCurrentPlan(self):
        plan = self.requireCurrentPlan()
        if plan:
            printHeader("Current Confirmed Plan")
            self.printPlan(plan)

    # ---------- 3. Modify ----------
    def modifyPlan(self):
        oldPlan = self.requireCurrentPlan()
        if oldPlan is None:
            return
        printHeader("Modify Current Plan")
        currentValues = oldPlan.request.toDict()
        for number, (label, key) in enumerate(MODIFIABLE_FIELDS, start=1):
            print(f"  {number}. {label}: {currentValues[key]}")
        rawNumbers = input("Numbers of the fields to change (e.g. 1,4): ")
        pickedNumbers = {part.strip() for part in rawNumbers.split(",") if part.strip()}
        validNumbers = {str(number) for number in range(1, len(MODIFIABLE_FIELDS) + 1)}
        if not pickedNumbers or not pickedNumbers <= validNumbers:
            print("  ! Please enter valid field numbers separated by commas.")
            return

        changes = {}
        for number in sorted(pickedNumbers, key=int):
            label, key = MODIFIABLE_FIELDS[int(number) - 1]
            changes[key] = self.askNewValue(label, key)

        self.planner.proposeChanges(changes)
        print("\n  --- Proposed plan (not saved yet) ---")
        self.printPlan(self.planner.pendingPlan)
        print(f"\n  Old total: {formatPkr(oldPlan.breakdown.totalCost)}  "
              f"->  New total: {formatPkr(self.planner.pendingPlan.breakdown.totalCost)}")
        self.askConfirmation("Confirm these changes?")

    def askNewValue(self, label, key):
        """Ask for the new value of one field using the right kind of prompt."""
        if key in ("budget", "travellers", "days", "nights"):
            return input(f"New {label.lower()}: ")        # validated later with all other fields
        if key == "destinationName":
            return askFromList("New destination:", [item.name for item in self.planner.destinations])
        if key == "travelCategory":
            return askFromList("New travel category:", TRAVEL_CATEGORIES)
        if key == "transportPreference":
            return askFromList("New transport:", TRANSPORT_PERCENT)
        if key == "accommodationPreference":
            return askFromList("New accommodation:", ACCOMMODATION_PERCENT)
        return askFromList("New departure city:", DEPARTURE_CITY_PERCENT)

    # ---------- 4. Alternatives ----------
    def showAlternatives(self):
        plan = self.requireCurrentPlan()
        if plan is None:
            return
        printHeader("Alternatives and Optimization")
        destinationType = askFromList("Preferred destination type (for ranking):", DESTINATION_FILTERS)
        request = plan.request
        options, _ = self.planner.recommendDestinations(request, destinationType)
        print("\nAll destinations with your other settings:")
        printTable(["Destination", "Total cost", "Budget left", "Status"],
                   [[option.destinationName, formatPkr(option.totalCost),
                     formatPkr(option.remaining), option.status] for option in options])

        if plan.feasibilityStatus != "Over Budget":
            print("\n  Your plan already fits the budget, so no changes are needed.")
            return

        report = self.planner.getOptimizationReport(request, destinationType)
        print(f"\n  Shortage: {formatPkr(abs(plan.difference))}")
        print(f"  Minimum budget needed: {formatPkr(report['minimumBudget'])} "
              f"(extra {formatPkr(report['additionalBudget'])})")
        if report["maxTravellers"]:
            print(f"  Maximum travellers within budget: {report['maxTravellers']}")
        if report["feasibleDuration"]:
            print(f"  Longest affordable trip: {report['feasibleDuration'][0]} day(s), "
                  f"{report['feasibleDuration'][1]} night(s)")
        for message in report["messages"]:
            print(f"  Note: {message}")

        alternatives = report["alternatives"][:10]
        if not alternatives:
            return
        print("\nTop ranked affordable alternatives:")
        printTable(["#", "Alternative", "Total", "Left", "Score"],
                   [[number, item.label, formatPkr(item.breakdown.totalCost),
                     formatPkr(item.remaining), item.score]
                    for number, item in enumerate(alternatives, start=1)])
        rawPick = input("Enter a number to review that alternative (or press Enter to skip): ").strip()
        if rawPick.isdigit() and 1 <= int(rawPick) <= len(alternatives):
            self.planner.createPlan(alternatives[int(rawPick) - 1].request)
            self.printPlan(self.planner.pendingPlan)
            self.askConfirmation("Confirm and save this alternative?")

    # ---------- 5 and 6. Itinerary and destinations ----------
    def showItinerary(self):
        plan = self.requireCurrentPlan()
        if plan is None:
            return
        printHeader(f"Itinerary - {plan.request.destinationName}")
        for dayEntry in plan.itinerary:
            print(f"\nDay {dayEntry['day']}: {dayEntry['title']}")
            for itemText in dayEntry["items"]:
                print(f"   - {itemText}")

    def browseDestinations(self):
        destinationType = askFromList("Show destinations of type:", DESTINATION_FILTERS)
        printTable(["Destination", "Region", "Type", "Room capacity", "Categories"],
                   [[item.name, item.region, item.category, item.roomCapacity,
                     ", ".join(item.travelCategories)]
                    for item in self.planner.listDestinations(destinationType)])

    # ---------- 7. PDF ----------
    def generatePdf(self):
        plan = self.requireCurrentPlan()
        if plan is None:
            return
        filePath = self.createPdfCallback(plan)
        print(f"\n  PDF report created: {filePath}")