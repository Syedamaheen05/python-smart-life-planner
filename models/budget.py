"""Budget models: a monthly budget and its two types (with inheritance)."""

from collections import Counter, defaultdict, namedtuple

from models.expense import Expense
from utils.calculations import calculatePercentage
from utils.constants import BUDGET_TYPES, DEFAULT_CATEGORIES, SAVINGS_CATEGORIES
from utils.errors import BudgetError, ValidationError
from utils.validators import (
    validateAmount, validateCategoryName, validateChoice, validateMonth,
)

# namedtuple used for one row of the category table in summaries and PDFs
CategoryRow = namedtuple("CategoryRow", ["category", "planned", "actual", "difference", "status"])


class Budget:
    """A monthly budget: available money, categories with planned amounts, and expenses.

    This is the parent class. HomeKitchenBudget and PersonalFinanceBudget
    inherit from it and only change the budget type and default categories.
    """

    BUDGET_TYPE = None   # overridden by the child classes

    def __init__(self, month, totalAmount, budgetType=None):
        self._month = validateMonth(month)
        self._totalAmount = validateAmount(totalAmount, "Monthly budget", allowZero=False)
        self._budgetType = budgetType or self.BUDGET_TYPE
        if self._budgetType not in BUDGET_TYPES:
            raise ValidationError(f"Unknown budget type '{self._budgetType}'.")

        self._categories = {}      # category name -> planned amount
        self._expenses = {}        # expense ID -> Expense object
        self._isConfirmed = False
        self._loadDefaultCategories()

    def _loadDefaultCategories(self):
        """Start with the standard categories for this budget type (planned = 0)."""
        for categoryName in DEFAULT_CATEGORIES[self._budgetType]:
            self._categories[categoryName] = 0

    # ---------- Read-only properties ----------
    @property
    def month(self):
        return self._month

    @property
    def totalAmount(self):
        return self._totalAmount

    @property
    def budgetType(self):
        return self._budgetType

    @property
    def budgetId(self):
        """Unique key for this budget, e.g. 2026-03|Home & Kitchen."""
        return f"{self._month}|{self._budgetType}"

    @property
    def categories(self):
        return dict(self._categories)

    @property
    def isConfirmed(self):
        return self._isConfirmed

    def confirm(self):
        self._isConfirmed = True

    def _markModified(self):
        """Any change after confirmation means the user must confirm again."""
        self._isConfirmed = False

    # ---------- Category management ----------
    def findCategoryName(self, rawName):
        """Return the stored spelling of a category (case-insensitive) or None."""
        cleanName = " ".join(str(rawName or "").split()).lower()
        for storedName in self._categories:
            if storedName.lower() == cleanName:
                return storedName
        return None

    def _requireCategory(self, rawName):
        storedName = self.findCategoryName(rawName)
        if storedName is None:
            raise BudgetError(f"Category '{rawName}' does not exist in this budget.")
        return storedName

    def addCategory(self, name, plannedAmount=0):
        cleanName = validateCategoryName(name)
        if self.findCategoryName(cleanName) is not None:
            raise BudgetError(f"Category '{cleanName}' already exists.")
        self._categories[cleanName] = validateAmount(plannedAmount, "Planned amount")
        self._markModified()
        return cleanName

    def setPlannedAmount(self, name, plannedAmount):
        storedName = self._requireCategory(name)
        self._categories[storedName] = validateAmount(plannedAmount, "Planned amount")
        self._markModified()

    def renameCategory(self, oldName, newName):
        """Rename a category and move its expenses to the new name."""
        storedName = self._requireCategory(oldName)
        cleanNewName = validateCategoryName(newName)
        existingName = self.findCategoryName(cleanNewName)
        if existingName is not None and existingName != storedName:
            raise BudgetError(f"Category '{cleanNewName}' already exists.")

        self._categories[cleanNewName] = self._categories.pop(storedName)
        # Keep every expense pointing at an existing category
        for expenseId, expense in list(self._expenses.items()):
            if expense.category == storedName:
                self._expenses[expenseId] = expense.copyWith(category=cleanNewName)
        self._markModified()

    def removeCategory(self, name):
        storedName = self._requireCategory(name)
        if any(expense.category == storedName for expense in self._expenses.values()):
            raise BudgetError(
                f"Cannot remove '{storedName}' because it still has expenses. "
                "Delete or move those expenses first."
            )
        del self._categories[storedName]
        self._markModified()

    # ---------- Expense management ----------
    def addExpense(self, expense):
        if not isinstance(expense, Expense):
            raise BudgetError("Only Expense objects can be added.")
        if expense.expenseId in self._expenses:
            raise BudgetError(f"Expense ID '{expense.expenseId}' already exists.")
        self._checkExpenseFits(expense)
        self._expenses[expense.expenseId] = expense
        self._markModified()

    def _checkExpenseFits(self, expense):
        """An expense must use an existing category and fall in the budget month."""
        if self.findCategoryName(expense.category) is None:
            raise BudgetError(f"Category '{expense.category}' does not exist in this budget.")
        if expense.month != self._month:
            raise BudgetError(
                f"Expense date {expense.date} is outside the budget month {self._month}."
            )

    def getExpense(self, expenseId):
        expense = self._expenses.get(str(expenseId).strip())
        if expense is None:
            raise BudgetError(f"Expense '{expenseId}' was not found.")
        return expense

    def updateExpense(self, expenseId, **changes):
        oldExpense = self.getExpense(expenseId)
        if "category" in changes:
            changes["category"] = self._requireCategory(changes["category"])
        newExpense = oldExpense.copyWith(**changes)   # validates the new values
        self._checkExpenseFits(newExpense)
        self._expenses[oldExpense.expenseId] = newExpense
        self._markModified()
        return newExpense

    def deleteExpense(self, expenseId):
        removedExpense = self.getExpense(expenseId)
        del self._expenses[removedExpense.expenseId]
        self._markModified()
        return removedExpense

    def getAllExpenses(self):
        """All expenses sorted by date, then by ID."""
        return sorted(self._expenses.values(), key=lambda item: (item.date, item.expenseId))

    def hasExpenseId(self, expenseId):
        return str(expenseId).strip() in self._expenses

    # ---------- Grouping and calculations ----------
    def groupExpensesByCategory(self):
        """defaultdict that maps each category name to its list of expenses."""
        groupedExpenses = defaultdict(list)
        for expense in self.getAllExpenses():
            groupedExpenses[expense.category].append(expense)
        return groupedExpenses

    def calculateActualByCategory(self):
        """Counter that adds up the amount spent in each category."""
        totals = Counter()
        for expense in self._expenses.values():
            totals[expense.category] += expense.amount
        return totals

    def calculateTotalPlanned(self):
        return sum(self._categories.values())

    def calculateTotalActual(self):
        return sum(expense.amount for expense in self._expenses.values())

    def calculateRemainingBalance(self):
        """Money available minus money spent (negative when overspent)."""
        return self._totalAmount - self.calculateTotalActual()

    def calculateUnallocated(self):
        """Money available minus money planned (negative when over-planned)."""
        return self._totalAmount - self.calculateTotalPlanned()

    def calculateSavings(self):
        """Money not spent, plus money put into savings categories."""
        actualByCategory = self.calculateActualByCategory()
        savedInCategories = sum(amount for category, amount in actualByCategory.items()
                                if category in SAVINGS_CATEGORIES)
        return max(0, self.calculateRemainingBalance()) + savedInCategories

    def calculateSavingsPercent(self):
        return calculatePercentage(self.calculateSavings(), self._totalAmount)

    def isOverallOverspent(self):
        return self.calculateTotalActual() > self._totalAmount

    def isPlannedOverBudget(self):
        return self.calculateTotalPlanned() > self._totalAmount

    def findOverspentCategories(self):
        """Return (category, planned, actual, excess) for each overspent category."""
        actualByCategory = self.calculateActualByCategory()
        # Money put into a savings category is not "overspending", so it is skipped
        return [(name, planned, actualByCategory[name], actualByCategory[name] - planned)
                for name, planned in self._categories.items()
                if name not in SAVINGS_CATEGORIES and actualByCategory[name] > planned]

    def buildCategoryRows(self):
        """One CategoryRow per category: planned, actual, difference and status."""
        actualByCategory = self.calculateActualByCategory()
        rows = []
        for name, planned in self._categories.items():
            actual = actualByCategory[name]
            difference = planned - actual
            if name in SAVINGS_CATEGORIES:
                status = "Saved" if actual > 0 else "OK"
            else:
                status = "Overspent" if actual > planned else "OK"
            rows.append(CategoryRow(name, planned, actual, difference, status))
        return rows

    # ---------- Conversion to / from JSON dictionaries ----------
    def toDict(self):
        return {
            "month": self._month,
            "totalAmount": self._totalAmount,
            "budgetType": self._budgetType,
            "isConfirmed": self._isConfirmed,
            "categories": self._categories,
            "expenses": [expense.toDict() for expense in self.getAllExpenses()],
        }


class HomeKitchenBudget(Budget):
    """Budget for household and kitchen spending."""
    BUDGET_TYPE = "Home & Kitchen"


class PersonalFinanceBudget(Budget):
    """Budget for personal spending, shopping and investments."""
    BUDGET_TYPE = "Personal Finance"


def createBudget(month, totalAmount, budgetType):
    """Factory: return the right Budget subclass for the chosen type."""
    cleanType = validateChoice(budgetType, BUDGET_TYPES, "Budget type")
    budgetClass = HomeKitchenBudget if cleanType == "Home & Kitchen" else PersonalFinanceBudget
    return budgetClass(month, totalAmount)


def budgetFromDict(data):
    """Rebuild a Budget (with categories and expenses) from saved JSON data."""
    budget = createBudget(data["month"], data["totalAmount"], data["budgetType"])
    # Replace default categories with the saved ones
    budget._categories = {}
    for name, planned in data["categories"].items():
        budget._categories[validateCategoryName(name)] = validateAmount(planned, "Planned amount")
    for expenseData in data.get("expenses", []):
        budget.addExpense(Expense.fromDict(expenseData))
    budget._isConfirmed = bool(data.get("isConfirmed", False))
    return budget
