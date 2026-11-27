"""Tests for reports and PDFs (services/report_generator.py and pdf/pdf_generator.py).

PDFs are written uncompressed (compressPages=False) so the test can search the
raw bytes for amounts and developer details.
"""

import os
import re

import pytest

from pdf.pdf_generator import PDFReportGenerator
from services.report_generator import BudgetReportGenerator, TripReportGenerator
from utils.calculations import formatPkr
from utils.errors import BudgetError, PDFGenerationError, TripPlanningError


def readPdfBytes(filePath):
    with open(filePath, "rb") as fileHandle:
        return fileHandle.read()


def countPages(pdfBytes):
    """Count '/Type /Page' objects (the pattern [^s] skips '/Type /Pages')."""
    return len(re.findall(rb"/Type\s*/Page[^s]", pdfBytes))


@pytest.fixture
def pdfGenerator(developerConfig, tmp_path):
    return PDFReportGenerator(developerConfig, str(tmp_path / "reports"), compressPages=False)


@pytest.fixture
def confirmedPlan(planner, rawTripValues):
    planner.createPlan(planner.buildRequest(rawTripValues))
    return planner.confirmPending()


@pytest.fixture
def tripSummary(confirmedPlan):
    return TripReportGenerator().buildSummary(confirmedPlan)


@pytest.fixture
def budgetSummary(budgetManager):
    budget = budgetManager.createBudget("2026-03", 100000, "Home & Kitchen")
    budgetManager.setPlannedAmount(budget.budgetId, "Grocery", 30000)
    budgetManager.recordExpense(budget.budgetId, "Grocery", 35000, "Shopping", "2026-03-02")
    budgetManager.recordExpense(budget.budgetId, "Emergency Savings", 5000, "Saved", "2026-03-03")
    return budgetManager.buildReportSummary(budget.budgetId)


# ---------- Report summaries ----------
def testTripSummaryMatchesPlanCalculations(confirmedPlan, tripSummary):
    assert tripSummary["breakdown"] == confirmedPlan.breakdown._asdict()
    assert tripSummary["breakdown"]["totalCost"] == 23320
    assert tripSummary["difference"] == 30000 - 23320
    assert tripSummary["feasibilityStatus"] == "Within Budget"
    assert tripSummary["reportId"].startswith("TRIP-")


def testTripTextSummaryContainsTotals(confirmedPlan):
    text = TripReportGenerator().buildTextSummary(confirmedPlan)
    assert "PKR 23,320" in text and "PKR 5,830" in text and "Testville" in text


def testBudgetSummaryValues(budgetSummary):
    assert budgetSummary["totalPlanned"] == 30000
    assert budgetSummary["totalActual"] == 40000
    assert budgetSummary["remainingBalance"] == 60000
    assert budgetSummary["unallocated"] == 70000
    assert budgetSummary["savings"] == 65000 and budgetSummary["savingsPercent"] == 65.0
    assert budgetSummary["overspentCategories"][0]["category"] == "Grocery"
    categoryTotals = {row["category"]: row["actual"] for row in budgetSummary["rows"]}
    assert categoryTotals["Grocery"] == 35000 and categoryTotals["Emergency Savings"] == 5000


def testReportIdsAreUnique():
    generator = TripReportGenerator()
    assert generator.generateReportId() != generator.generateReportId()


def testInvalidSourcesAreRejectedByGenerators():
    with pytest.raises(TripPlanningError):
        TripReportGenerator().buildSummary("not a plan")
    with pytest.raises(BudgetError):
        BudgetReportGenerator().buildSummary(None)


def testBaseReportGeneratorCannotBuildSummary():
    from services.report_generator import ReportGenerator
    with pytest.raises(NotImplementedError):
        ReportGenerator("X").buildSummary(object())


# ---------- Trip PDF ----------
def testTripPdfIsCreatedWithCorrectContent(pdfGenerator, tripSummary):
    filePath = pdfGenerator.generateTripReport(tripSummary, isConfirmed=True)
    assert os.path.exists(filePath) and filePath.endswith(".pdf")
    pdfBytes = readPdfBytes(filePath)
    assert pdfBytes.startswith(b"%PDF")
    for expectedText in ["Smart Life Planner", "Pakistan Trip Plan", tripSummary["reportId"],
                         "Testville", "Within Budget", "Day 1"]:
        assert expectedText.encode() in pdfBytes


def testTripPdfAmountsMatchApplicationCalculations(pdfGenerator, tripSummary):
    pdfBytes = readPdfBytes(pdfGenerator.generateTripReport(tripSummary, True))
    costs = tripSummary["breakdown"]
    for fieldName in ["transportation", "accommodation", "food", "activities", "miscellaneous",
                      "subtotal", "emergencyAllowance", "totalCost", "costPerPerson"]:
        assert formatPkr(costs[fieldName]).encode() in pdfBytes, fieldName
    assert formatPkr(tripSummary["budget"]).encode() in pdfBytes
    assert formatPkr(tripSummary["difference"]).encode() in pdfBytes


def testTripPdfShowsShortageWhenOverBudget(pdfGenerator, tripSummary):
    tripSummary = {**tripSummary, "difference": -3320, "feasibilityStatus": "Over Budget"}
    pdfBytes = readPdfBytes(pdfGenerator.generateTripReport(tripSummary, True))
    assert b"Shortage" in pdfBytes and b"PKR 3,320" in pdfBytes and b"Over Budget" in pdfBytes


# ---------- Budget PDF ----------
def testBudgetPdfIsCreatedWithCorrectContent(pdfGenerator, budgetSummary):
    pdfBytes = readPdfBytes(pdfGenerator.generateBudgetReport(budgetSummary, True))
    for expectedText in ["Monthly Financial Report", budgetSummary["reportId"], "2026-03",
                         "Home & Kitchen", "Overspending", "Grocery"]:
        assert expectedText.encode() in pdfBytes
    for amount in [budgetSummary["totalAmount"], budgetSummary["totalPlanned"],
                   budgetSummary["totalActual"], budgetSummary["remainingBalance"],
                   budgetSummary["savings"], budgetSummary["unallocated"]]:
        assert formatPkr(amount).encode() in pdfBytes
    assert b"65.0%" in pdfBytes


# ---------- Footer, confirmation, file rules ----------
def testDeveloperDetailsAppearOnEveryPageOfMultiPageReport(budgetManager, pdfGenerator, developerConfig):
    budget = budgetManager.createBudget("2026-03", 1000000, "Personal Finance")
    for number in range(60):                         # many categories force several pages
        budgetManager.addCategory(budget.budgetId, f"Extra Item {number}x", 100)
    summary = budgetManager.buildReportSummary(budget.budgetId)
    pdfBytes = readPdfBytes(pdfGenerator.generateBudgetReport(summary, True))
    pageCount = countPages(pdfBytes)
    assert pageCount >= 2
    assert pdfBytes.count(developerConfig["github_username"].encode()) == pageCount
    assert pdfBytes.count(developerConfig["email"].encode()) == pageCount


def testTripPdfFooterContainsDeveloperInformation(pdfGenerator, tripSummary, developerConfig):
    pdfBytes = readPdfBytes(pdfGenerator.generateTripReport(tripSummary, True))
    assert developerConfig["github_username"].encode() in pdfBytes
    assert developerConfig["email"].encode() in pdfBytes
    assert developerConfig["developer_name"].encode() in pdfBytes


def testPdfIsNotCreatedBeforeConfirmation(pdfGenerator, tripSummary, budgetSummary):
    with pytest.raises(PDFGenerationError, match="confirmation"):
        pdfGenerator.generateTripReport(tripSummary, isConfirmed=False)
    with pytest.raises(PDFGenerationError, match="confirmation"):
        pdfGenerator.generateBudgetReport(budgetSummary, isConfirmed=False)
    assert not os.path.exists(pdfGenerator.reportsDirectory) or os.listdir(pdfGenerator.reportsDirectory) == []


def testUnconfirmedPlanIsNotMarkedConfirmed(planner, rawTripValues):
    plan = planner.createPlan(planner.buildRequest(rawTripValues))
    assert plan.isConfirmed is False


def testExistingReportsAreNeverOverwritten(pdfGenerator, tripSummary):
    firstPath = pdfGenerator.generateTripReport(tripSummary, True)
    secondPath = pdfGenerator.generateTripReport(tripSummary, True)    # same report ID
    assert firstPath != secondPath
    assert os.path.exists(firstPath) and os.path.exists(secondPath)


def testMissingReportsDirectoryIsCreated(developerConfig, tmp_path, tripSummary):
    newFolder = tmp_path / "does" / "not" / "exist"
    generator = PDFReportGenerator(developerConfig, str(newFolder), compressPages=False)
    assert os.path.exists(generator.generateTripReport(tripSummary, True))


@pytest.mark.parametrize("badSummary", [None, "text", [], {}, {"reportId": "x"}])
def testInvalidReportDataIsRejected(pdfGenerator, badSummary):
    with pytest.raises(PDFGenerationError):
        pdfGenerator.generateTripReport(badSummary, True)
    with pytest.raises(PDFGenerationError):
        pdfGenerator.generateBudgetReport(badSummary, True)


@pytest.mark.parametrize("brokenChange", [{"email": ""}, {"email": "wrong"}, {"github_username": ""}])
def testMissingDeveloperInformationBlocksPdfGeneration(developerConfig, tmp_path, brokenChange):
    developerConfig.update(brokenChange)
    with pytest.raises(PDFGenerationError):
        PDFReportGenerator(developerConfig, str(tmp_path / "reports"))


def testCompressedPdfIsStillValid(developerConfig, tmp_path, tripSummary):
    generator = PDFReportGenerator(developerConfig, str(tmp_path / "reports"), compressPages=True)
    assert readPdfBytes(generator.generateTripReport(tripSummary, True)).startswith(b"%PDF")


def testPdfFailureIsReportedAsPdfGenerationError(developerConfig, tmp_path, tripSummary):
    # A file where the reports folder should be makes folder creation fail
    blockingFile = tmp_path / "blocked"
    blockingFile.write_text("I am a file, not a folder")
    generator = PDFReportGenerator(developerConfig, str(blockingFile / "reports"))
    with pytest.raises(PDFGenerationError):
        generator.generateTripReport(tripSummary, True)
