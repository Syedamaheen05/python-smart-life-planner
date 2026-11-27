"""MonthlyBudgetManager: keeps all budgets, saves them and logs recent actions."""

from collections import deque

from models.budget import Budget, budgetFromDict, createBudget
from models.expense import Expense
from services.report_generator import BudgetReportGenerator
from utils.constants import RECENT_ACTIVITY_LIMIT
from utils.errors import BudgetError, SmartLifePlannerError


class MonthlyBudgetManager:
    """Creates and edits budgets. Every change is saved when a DataManager is given."""

    def __init__(self, dataManager=None):
        self.dataManager = dataManager
        self.budgets = {}                                           # budgetId -> Budget
        self.recentActivity = deque(maxlen=RECENT_ACTIVITY_LIMIT)   # last few actions
        self.reportGenerator = BudgetReportGenerator()

    # ---------- Saving and loading ----------
    def loadBudgets(self):
        """Load budgets from disk. Corrupted entries are skipped with a warning."""
        if self.dataManager is None:
            return 0
        skippedCount = 0
        for entry in self.dataManager.loadBudgets():
            try:
                budget = budgetFromDict(entry)
                self.budgets[budget.budgetId] = budget
            except (SmartLifePlannerError, KeyError, TypeError, AttributeError):
                skippedCount += 1
        if skippedCount:
            self.dataManager.warnings.append(
                f"{skippedCount} saved budget(s) were corrupted and skipped.")
        return skippedCount

    def saveBudgets(self):
        if self.dataManager is not None:
            self.dataManager.saveBudgets([item.toDict() for item in self.budgets.values()])

    def _logAndSave(self, message):
        """Remember what happened and write the change to disk."""
        self.recentActivity.append(message)
        self.saveBudgets()

    # ---------- Budget management ----------
    def createBudget(self, month, totalAmount, budgetType):
        budget = createBudget(month, totalAmount, budgetType)
        if budget.budgetId in self.budgets:
            raise BudgetError(f"A {budget.budgetType} budget for {budget.month} already exists.")
        self.budgets[budget.budgetId] = budget
        self._logAndSave(f"Created {budget.budgetType} budget for {budget.month}")
        return budget

    def getBudget(self, budgetId):
        budget = self.budgets.get(budgetId)
        if budget is None:
            raise BudgetError(f"Budget '{budgetId}' was not found.")
        return budget

    def listBudgets(self):
        return sorted(self.budgets.values(), key=lambda item: (item.month, item.budgetType))

    def deleteBudget(self, budgetId):
        self.getBudget(budgetId)
        del self.budgets[budgetId]
        self._logAndSave(f"Deleted budget {budgetId}")

    # ---------- Categories ----------
    def addCategory(self, budgetId, name, plannedAmount=0):
        cleanName = self.getBudget(budgetId).addCategory(name, plannedAmount)
        self._logAndSave(f"Added category {cleanName}")
        return cleanName

    def setPlannedAmount(self, budgetId, name, plannedAmount):
        self.getBudget(budgetId).setPlannedAmount(name, plannedAmount)
        self._logAndSave(f"Planned amount updated for {name}")

    def renameCategory(self, budgetId, oldName, newName):
        self.getBudget(budgetId).renameCategory(oldName, newName)
        self._logAndSave(f"Renamed category {oldName} to {newName}")

    def removeCategory(self, budgetId, name):
        self.getBudget(budgetId).removeCategory(name)
        self._logAndSave(f"Removed category {name}")

    # ---------- Expenses ----------
    def generateExpenseId(self, budgetId):
        """Next free ID such as EXP-001 (skips IDs that already exist)."""
        budget = self.getBudget(budgetId)
        counter = len(budget.getAllExpenses()) + 1
        while budget.hasExpenseId(f"EXP-{counter:03d}"):
            counter += 1
        return f"EXP-{counter:03d}"

    def recordExpense(self, budgetId, category, amount, description, date, expenseId=None):
        budget = self.getBudget(budgetId)
        if expenseId is None or str(expenseId).strip() == "":
            expenseId = self.generateExpenseId(budgetId)
        storedCategory = budget.findCategoryName(category)
        # If the category does not exist we still pass the text so the budget raises a clear error
        expense = Expense(expenseId, storedCategory or category, amount, description, date)
        budget.addExpense(expense)
        self._logAndSave(f"Recorded expense {expense.expenseId}")
        return expense

    def updateExpense(self, budgetId, expenseId, **changes):
        expense = self.getBudget(budgetId).updateExpense(expenseId, **changes)
        self._logAndSave(f"Updated expense {expenseId}")
        return expense

    def deleteExpense(self, budgetId, expenseId):
        expense = self.getBudget(budgetId).deleteExpense(expenseId)
        self._logAndSave(f"Deleted expense {expenseId}")
        return expense

    # ---------- Confirmation and reports ----------
    def confirmBudget(self, budgetId):
        self.getBudget(budgetId).confirm()
        self._logAndSave(f"Confirmed budget {budgetId}")

    def buildReportSummary(self, budgetId):
        return self.reportGenerator.buildSummary(self.getBudget(budgetId))
