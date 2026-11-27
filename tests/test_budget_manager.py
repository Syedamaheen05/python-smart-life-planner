"""Tests for the Monthly Budget Manager (models/budget.py, models/expense.py,
services/budget_manager.py).

Main scenario: Home & Kitchen budget of PKR 100,000 for 2026-03
  planned: Grocery 30,000, Rent 40,000          -> total planned 70,000, unallocated 30,000
  actual : Grocery 35,000, Rent 40,000, Emergency Savings 5,000 -> total actual 80,000
  remaining = 20,000 ; savings = 20,000 + 5,000 = 25,000 (25.0%) ; Grocery overspent by 5,000
"""

from collections import Counter

import pytest

from models.expense import Expense
from services.budget_manager import MonthlyBudgetManager
from utils.errors import BudgetError, ValidationError


@pytest.fixture
def budgetId(budgetManager):
    """ID of a fresh 100,000 Home & Kitchen budget."""
    return budgetManager.createBudget("2026-03", 100000, "Home & Kitchen").budgetId


@pytest.fixture
def fullBudgetId(budgetManager, budgetId):
    """The main scenario described at the top of this file."""
    budgetManager.setPlannedAmount(budgetId, "Grocery", 30000)
    budgetManager.setPlannedAmount(budgetId, "Rent", 40000)
    budgetManager.recordExpense(budgetId, "Grocery", 20000, "First shop", "2026-03-02")
    budgetManager.recordExpense(budgetId, "Grocery", 15000, "Second shop", "2026-03-20")
    budgetManager.recordExpense(budgetId, "Rent", 40000, "March rent", "2026-03-01")
    budgetManager.recordExpense(budgetId, "Emergency Savings", 5000, "Saved", "2026-03-25")
    return budgetId


# ---------- Creating budgets ----------
def testCreateValidBudgetForBothTypes(budgetManager):
    home = budgetManager.createBudget("2026-03", 50000, "Home & Kitchen")
    personal = budgetManager.createBudget("2026-03", 50000, "personal finance")
    assert home.budgetType == "Home & Kitchen" and "Grocery" in home.categories
    assert personal.budgetType == "Personal Finance" and "Fitness & Gym" in personal.categories
    assert type(home).__name__ == "HomeKitchenBudget"       # inheritance: child classes
    assert type(personal).__name__ == "PersonalFinanceBudget"


@pytest.mark.parametrize("badAmount", ["0", "-5000", "abc", "", "1.5"])
def testInvalidMonthlyAmountIsRejected(budgetManager, badAmount):
    with pytest.raises(ValidationError):
        budgetManager.createBudget("2026-03", badAmount, "Home & Kitchen")


@pytest.mark.parametrize("badMonth", ["", "2026-13", "March 2026"])
def testInvalidMonthIsRejected(budgetManager, badMonth):
    with pytest.raises(ValidationError):
        budgetManager.createBudget(badMonth, 1000, "Home & Kitchen")


def testInvalidBudgetTypeIsRejected(budgetManager):
    with pytest.raises(ValidationError):
        budgetManager.createBudget("2026-03", 1000, "Business")


def testDuplicateBudgetForSameMonthAndTypeIsRejected(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.createBudget("2026-03", 5000, "Home & Kitchen")


def testUnknownBudgetIdRaisesError(budgetManager):
    with pytest.raises(BudgetError):
        budgetManager.getBudget("nope")


# ---------- Categories ----------
def testAddCustomCategory(budgetManager, budgetId):
    assert budgetManager.addCategory(budgetId, "  pet   care ", 3000) == "pet care"
    assert budgetManager.getBudget(budgetId).categories["pet care"] == 3000


@pytest.mark.parametrize("duplicateName", ["Grocery", "grocery", "  GROCERY "])
def testDuplicateCategoryIsRejectedIgnoringCase(budgetManager, budgetId, duplicateName):
    with pytest.raises(BudgetError):
        budgetManager.addCategory(budgetId, duplicateName, 0)


@pytest.mark.parametrize("badName", ["", "!!", "123", "x"])
def testInvalidCustomCategoryIsRejected(budgetManager, budgetId, badName):
    with pytest.raises(ValidationError):
        budgetManager.addCategory(budgetId, badName, 0)


def testNegativePlannedAmountIsRejected(budgetManager, budgetId):
    with pytest.raises(ValidationError):
        budgetManager.setPlannedAmount(budgetId, "Grocery", -1)
    with pytest.raises(ValidationError):
        budgetManager.addCategory(budgetId, "Pets", "-50")


def testSetPlannedAmountForUnknownCategoryFails(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.setPlannedAmount(budgetId, "Yacht", 100)


def testRemoveCategoryWithoutExpenses(budgetManager, budgetId):
    budgetManager.removeCategory(budgetId, "Gas")
    assert "Gas" not in budgetManager.getBudget(budgetId).categories


def testCannotRemoveCategoryThatHasExpenses(budgetManager, fullBudgetId):
    with pytest.raises(BudgetError):
        budgetManager.removeCategory(fullBudgetId, "Grocery")


def testRenameCategoryMovesItsExpenses(budgetManager, fullBudgetId):
    budgetManager.renameCategory(fullBudgetId, "Grocery", "Food Supplies")
    budget = budgetManager.getBudget(fullBudgetId)
    assert "Grocery" not in budget.categories
    assert budget.calculateActualByCategory()["Food Supplies"] == 35000
    assert budget.categories["Food Supplies"] == 30000


def testRenameToExistingCategoryIsRejected(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.renameCategory(budgetId, "Gas", "Water")


# ---------- Expenses ----------
def testRecordExpenseGeneratesSequentialIds(budgetManager, budgetId):
    first = budgetManager.recordExpense(budgetId, "Grocery", 500, "Milk", "2026-03-03")
    second = budgetManager.recordExpense(budgetId, "Gas", 900, "Cylinder", "2026-03-04")
    assert (first.expenseId, second.expenseId) == ("EXP-001", "EXP-002")


def testGeneratedIdSkipsExistingIds(budgetManager, budgetId):
    budgetManager.recordExpense(budgetId, "Grocery", 500, "Milk", "2026-03-03", "EXP-002")
    generated = budgetManager.recordExpense(budgetId, "Gas", 900, "Cylinder", "2026-03-04")
    assert generated.expenseId == "EXP-003"      # EXP-002 is taken, so the next free ID is used


def testDuplicateExpenseIdIsRejected(budgetManager, budgetId):
    budgetManager.recordExpense(budgetId, "Grocery", 500, "Milk", "2026-03-03", "A1")
    with pytest.raises(BudgetError):
        budgetManager.recordExpense(budgetId, "Gas", 900, "Cylinder", "2026-03-04", "A1")


def testExpenseWithMissingIdIsRejectedAtModelLevel():
    with pytest.raises(ValidationError):
        Expense("", "Grocery", 500, "Milk", "2026-03-03")


@pytest.mark.parametrize("amount", ["0", "-10", "abc", ""])
def testInvalidExpenseAmountIsRejected(budgetManager, budgetId, amount):
    with pytest.raises(ValidationError):
        budgetManager.recordExpense(budgetId, "Grocery", amount, "Milk", "2026-03-03")


def testExpenseInUnknownCategoryIsRejected(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.recordExpense(budgetId, "Yacht", 500, "Fuel", "2026-03-03")


def testExpenseOutsideBudgetMonthIsRejected(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.recordExpense(budgetId, "Grocery", 500, "Milk", "2026-04-01")


def testUpdateExpenseChangesValues(budgetManager, fullBudgetId):
    updated = budgetManager.updateExpense(fullBudgetId, "EXP-002", amount="12000", description="Smaller shop")
    assert updated.amount == 12000 and updated.description == "Smaller shop"
    assert budgetManager.getBudget(fullBudgetId).calculateTotalActual() == 20000 + 12000 + 40000 + 5000


def testUpdateExpenseCategoryMustExist(budgetManager, fullBudgetId):
    with pytest.raises(BudgetError):
        budgetManager.updateExpense(fullBudgetId, "EXP-001", category="Yacht")


def testInvalidUpdateLeavesExpenseUnchanged(budgetManager, fullBudgetId):
    with pytest.raises(ValidationError):
        budgetManager.updateExpense(fullBudgetId, "EXP-001", amount="-5")
    assert budgetManager.getBudget(fullBudgetId).getExpense("EXP-001").amount == 20000


def testUpdateNonexistentExpenseFails(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.updateExpense(budgetId, "EXP-999", amount="100")


def testDeleteExpenseRemovesIt(budgetManager, fullBudgetId):
    budgetManager.deleteExpense(fullBudgetId, "EXP-003")
    assert budgetManager.getBudget(fullBudgetId).calculateTotalActual() == 40000


def testDeleteNonexistentExpenseFails(budgetManager, budgetId):
    with pytest.raises(BudgetError):
        budgetManager.deleteExpense(budgetId, "EXP-999")


# ---------- Calculations ----------
def testTotalsRemainingAndSavings(budgetManager, fullBudgetId):
    budget = budgetManager.getBudget(fullBudgetId)
    assert budget.calculateTotalPlanned() == 70000
    assert budget.calculateTotalActual() == 80000
    assert budget.calculateRemainingBalance() == 20000
    assert budget.calculateUnallocated() == 30000
    assert budget.calculateSavings() == 25000
    assert budget.calculateSavingsPercent() == 25.0


def testCategoryOverspendingIsDetected(budgetManager, fullBudgetId):
    budget = budgetManager.getBudget(fullBudgetId)
    assert budget.findOverspentCategories() == [("Grocery", 30000, 35000, 5000)]
    assert budget.isOverallOverspent() is False
    statuses = {row.category: row.status for row in budget.buildCategoryRows()}
    assert statuses["Grocery"] == "Overspent" and statuses["Rent"] == "OK"


def testOverallOverspendingGivesNegativeBalanceAndZeroSavings(budgetManager, budgetId):
    budgetManager.recordExpense(budgetId, "Rent", 100001, "Too much", "2026-03-01")
    budget = budgetManager.getBudget(budgetId)
    assert budget.isOverallOverspent() is True
    assert budget.calculateRemainingBalance() == -1
    assert budget.calculateSavings() == 0
    assert budget.calculateSavingsPercent() == 0.0


def testNoExpensesMeansAllMoneyIsSaved(budgetManager, budgetId):
    budget = budgetManager.getBudget(budgetId)
    assert budget.getAllExpenses() == []
    assert budget.calculateTotalActual() == 0
    assert budget.calculateSavings() == 100000
    assert budget.calculateSavingsPercent() == 100.0
    assert budget.findOverspentCategories() == []


def testSpendingEverythingGivesZeroSavings(budgetManager, budgetId):
    budgetManager.recordExpense(budgetId, "Rent", 100000, "All of it", "2026-03-01")
    budget = budgetManager.getBudget(budgetId)
    assert budget.calculateRemainingBalance() == 0
    assert budget.calculateSavings() == 0


def testAllMoneyAllocatedLeavesNothingUnallocated(budgetManager, budgetId):
    budgetManager.setPlannedAmount(budgetId, "Rent", 100000)
    assert budgetManager.getBudget(budgetId).calculateUnallocated() == 0


def testPlannedAmountsExceedingBudgetAreDetected(budgetManager, budgetId):
    budgetManager.setPlannedAmount(budgetId, "Rent", 70000)
    budgetManager.setPlannedAmount(budgetId, "Grocery", 50000)
    budget = budgetManager.getBudget(budgetId)
    assert budget.isPlannedOverBudget() is True
    assert budget.calculateUnallocated() == -20000


def testCustomCategoryExpensesAreCounted(budgetManager, budgetId):
    budgetManager.addCategory(budgetId, "Pet Care", 2000)
    budgetManager.recordExpense(budgetId, "pet care", 2500, "Vet", "2026-03-10")
    budget = budgetManager.getBudget(budgetId)
    assert budget.findOverspentCategories() == [("Pet Care", 2000, 2500, 500)]


def testCollectionsGroupingAndCounting(budgetManager, fullBudgetId):
    budget = budgetManager.getBudget(fullBudgetId)
    totals = budget.calculateActualByCategory()
    assert isinstance(totals, Counter)
    assert totals["Grocery"] == 35000 and totals["Rent"] == 40000
    assert totals["Water"] == 0                      # Counter returns 0 for unused categories
    grouped = budget.groupExpensesByCategory()
    assert len(grouped["Grocery"]) == 2 and len(grouped["Rent"]) == 1
    assert [item.date for item in grouped["Grocery"]] == ["2026-03-02", "2026-03-20"]


def testRecentActivityIsLimitedToTenItems(budgetManager, budgetId):
    for number in range(15):
        budgetManager.addCategory(budgetId, f"Extra Item {chr(65 + number)}", 0)
    assert len(budgetManager.recentActivity) == 10
    assert "Extra Item O" in budgetManager.recentActivity[-1]


# ---------- Confirmation and saving ----------
def testChangingConfirmedBudgetRequiresNewConfirmation(budgetManager, fullBudgetId):
    budgetManager.confirmBudget(fullBudgetId)
    assert budgetManager.getBudget(fullBudgetId).isConfirmed is True
    budgetManager.recordExpense(fullBudgetId, "Gas", 100, "Cylinder", "2026-03-28")
    assert budgetManager.getBudget(fullBudgetId).isConfirmed is False


def testSaveAndLoadBudgetsRoundTrip(budgetManager, fullBudgetId, dataManager):
    budgetManager.confirmBudget(fullBudgetId)
    reloaded = MonthlyBudgetManager(dataManager)
    assert reloaded.loadBudgets() == 0
    loadedBudget = reloaded.getBudget(fullBudgetId)
    original = budgetManager.getBudget(fullBudgetId)
    assert loadedBudget.toDict() == original.toDict()
    assert loadedBudget.calculateSavings() == 25000
    assert loadedBudget.isConfirmed is True


def testDuplicateExpenseIdsInSavedDataAreSkippedSafely(dataManager):
    badBudget = {
        "month": "2026-03", "totalAmount": 1000, "budgetType": "Home & Kitchen",
        "categories": {"Grocery": 500},
        "expenses": [
            {"expenseId": "A1", "category": "Grocery", "amount": 10, "description": "x", "date": "2026-03-01"},
            {"expenseId": "A1", "category": "Grocery", "amount": 20, "description": "y", "date": "2026-03-02"},
        ],
    }
    dataManager.saveBudgets([badBudget])
    manager = MonthlyBudgetManager(dataManager)
    assert manager.loadBudgets() == 1
    assert manager.listBudgets() == []


def testSavingsCategoriesAreNeverFlaggedAsOverspent(budgetManager, budgetId):
    budgetManager.recordExpense(budgetId, "Emergency Savings", 9000, "Put aside", "2026-03-05")
    budget = budgetManager.getBudget(budgetId)
    assert budget.findOverspentCategories() == []
    statuses = {row.category: row.status for row in budget.buildCategoryRows()}
    assert statuses["Emergency Savings"] == "Saved"
