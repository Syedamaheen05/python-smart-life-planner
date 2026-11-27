"""Smart Life Planner - main program.

Run with:  python main.py
"""

import os
from datetime import datetime

from pdf.pdf_generator import PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.report_generator import BudgetReportGenerator, TripReportGenerator
from services.trip_planner import TripPlanner
from ui.budget_menu import BudgetMenu
from ui.console_helpers import askMenuChoice, printHeader, printTable
from ui.trip_menu import TripMenu
from utils.data_manager import DataManager
from utils.errors import DataFileError, PDFGenerationError, SmartLifePlannerError


class SmartLifePlanner:
    """Top-level application: builds all the parts and runs the main menu."""

    def __init__(self, baseDirectory=None):
        # Use the folder that contains main.py so the app works from any location
        self.baseDirectory = baseDirectory or os.path.dirname(os.path.abspath(__file__))
        self.dataManager = DataManager(
            dataDirectory=os.path.join(self.baseDirectory, "data"),
            configDirectory=os.path.join(self.baseDirectory, "config"),
            reportsDirectory=os.path.join(self.baseDirectory, "reports"))

        # Load saved data when the application starts
        destinations = self.dataManager.loadDestinations()
        self.tripPlanner = TripPlanner(destinations, self.dataManager)
        self.tripPlanner.loadSavedPlans()
        self.budgetManager = MonthlyBudgetManager(self.dataManager)
        self.budgetManager.loadBudgets()

        self.tripReportGenerator = TripReportGenerator()
        self.budgetReportGenerator = BudgetReportGenerator()

        self.tripMenu = TripMenu(self.tripPlanner, self.createTripPdf)
        self.budgetMenu = BudgetMenu(self.budgetManager, self.createBudgetPdf)

    # ---------- PDF creation (shared by both modules) ----------
    def createPdfGenerator(self):
        """Build the PDF generator using the developer information from config."""
        try:
            developerConfig = self.dataManager.loadDeveloperConfig()
        except DataFileError as error:
            raise PDFGenerationError(f"Cannot create PDF. {error}")
        return PDFReportGenerator(developerConfig, self.dataManager.reportsDirectory)

    def saveReportReference(self, summary, reportType, filePath):
        """Remember the report so it can be listed under 'View Previous Reports'."""
        self.dataManager.addReportReference({
            "reportId": summary["reportId"], "type": reportType,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "path": os.path.relpath(filePath, self.baseDirectory),
        })

    def createTripPdf(self, plan):
        summary = self.tripReportGenerator.buildSummary(plan)
        filePath = self.createPdfGenerator().generateTripReport(summary, plan.isConfirmed)
        self.saveReportReference(summary, "Trip Plan", filePath)
        return filePath

    def createBudgetPdf(self, budget):
        summary = self.budgetReportGenerator.buildSummary(budget)
        filePath = self.createPdfGenerator().generateBudgetReport(summary, budget.isConfirmed)
        self.saveReportReference(summary, "Monthly Budget", filePath)
        return filePath

    # ---------- Main menu actions ----------
    def viewPreviousReports(self):
        printHeader("Previous Reports")
        references = self.dataManager.loadReportReferences()
        if not references:
            print("  No reports have been generated yet.")
            return
        rows = []
        for reference in references:
            fullPath = os.path.join(self.baseDirectory, str(reference.get("path", "")))
            rows.append([reference.get("reportId", "?"), reference.get("type", "?"),
                         reference.get("date", "?"), reference.get("path", "?"),
                         "yes" if os.path.exists(fullPath) else "missing"])
        printTable(["Report ID", "Type", "Created", "File", "Exists"], rows)

    def showDeveloperInformation(self):
        printHeader("Developer Information")
        try:
            developerConfig = self.dataManager.loadDeveloperConfig()
        except DataFileError as error:
            print(f"  ! {error}")
            print("  Edit config/developer.json with your name, GitHub username and email.")
            return
        print(f"  Name    : {developerConfig['developer_name']}")
        print(f"  GitHub  : {developerConfig['github_username']}")
        print(f"  Email   : {developerConfig['email']}")

    def run(self):
        """Main loop: keeps running until the user picks Exit."""
        printHeader("SMART LIFE PLANNER")
        for warningText in self.dataManager.warnings:
            print(f"  Warning: {warningText}")
        if not self.tripPlanner.destinations:
            print("  Warning: no destinations were loaded, so trip planning is unavailable.")

        while True:
            printHeader("Main Menu")
            choice = askMenuChoice(["Pakistan Trip Planner", "Monthly Budget Manager",
                                    "View Previous Reports", "Developer Information", "Exit"])
            try:
                if choice == 1:
                    self.tripMenu.run()
                elif choice == 2:
                    self.budgetMenu.run()
                elif choice == 3:
                    self.viewPreviousReports()
                elif choice == 4:
                    self.showDeveloperInformation()
                else:
                    print("\nGoodbye! Any unconfirmed changes were not saved.")
                    return
            except SmartLifePlannerError as error:
                print(f"\n  ! {error}")


def main():
    try:
        SmartLifePlanner().run()
    except (KeyboardInterrupt, EOFError):
        print("\n\nProgram closed. Any unconfirmed changes were not saved.")


if __name__ == "__main__":
    main()
