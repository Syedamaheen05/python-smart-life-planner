"""Menu for the Monthly Budget Manager module."""

from ui.console_helpers import (
    askFromList, askMenuChoice, askValidated, askYesNo, printHeader, printTable,
)
from utils.calculations import formatPkr
from utils.constants import BUDGET_TYPES
from utils.errors import SmartLifePlannerError
from utils.validators import (
    validateAmount, validateCategoryName, validateDate, validateDescription,
    validateMonth,
)


class BudgetMenu:
    """Talks to the user and calls MonthlyBudgetManager for the real work."""

    def __init__(self, manager, createPdfCallback):
        self.manager = manager
        self.createPdfCallback = createPdfCallback     # function(budget) -> pdf path
        self.activeBudgetId = None

    def run(self):
        while True:
            printHeader("Monthly Budget Manager")
            if self.activeBudgetId:
                print(f"  Active budget: {self.activeBudgetId}")
            choice = askMenuChoice([
                "Create a new monthly budget", "Select an existing budget",
                "Manage categories and planned amounts", "Record an expense",
                "Update an expense", "Delete an expense", "View expenses",
                "View summary (totals, savings, overspending)",
                "Confirm budget and generate PDF report", "Back to main menu"])
            try:
                if choice == 1:
                    self.createBudget()
                elif choice == 2:
                    self.selectBudget()
                elif choice == 10:
                    return
                elif self.requireActiveBudget():
                    self.handleActiveBudgetChoice(choice)
            except SmartLifePlannerError as error:
                print(f"\n  ! {error}")

    def requireActiveBudget(self):
        if self.activeBudgetId is None:
            print("\n  Create or select a budget first.")
            return False
        return True

    def handleActiveBudgetChoice(self, choice):
        """Run the menu options that need an active budget."""
        if choice == 3:
            self.manageCategories()
        elif choice == 4:
            self.recordExpense()
        elif choice == 5:
            self.updateExpense()
        elif choice == 6:
            self.deleteExpense()
        elif choice == 7:
            self.viewExpenses()
        elif choice == 8:
            self.viewSummary()
        elif choice == 9:
            self.confirmAndGeneratePdf()

    def activeBudget(self):
        return self.manager.getBudget(self.activeBudgetId)

    # ---------- Create and select ----------
    def createBudget(self):
        printHeader("Create Monthly Budget")
        month = askValidated("Budget month (YYYY-MM): ", validateMonth)
        totalAmount = askValidated(
            "Total monthly available amount (PKR): ",
            lambda value: validateAmount(value, "Monthly budget", allowZero=False))
        budgetType = askFromList("Budget type:", BUDGET_TYPES)
        budget = self.manager.createBudget(month, totalAmount, budgetType)
        self.activeBudgetId = budget.budgetId
        print(f"\n  Budget created: {budget.budgetId}")
        if askYesNo("Set planned amounts for the default categories now?"):
            for categoryName in list(budget.categories):
                answer = input(f"  Planned amount for {categoryName} (Enter to skip): ").strip()
                if answer:
                    try:
                        self.manager.setPlannedAmount(budget.budgetId, categoryName, answer)
                    except SmartLifePlannerError as error:
                        print(f"  ! {error} (skipped)")

    def selectBudget(self):
        budgets = self.manager.listBudgets()
        if not budgets:
            print("\n  No saved budgets yet.")
            return
        chosenText = askFromList("Choose a budget:", [item.budgetId for item in budgets])
        self.activeBudgetId = chosenText

    # ---------- Categories ----------
    def manageCategories(self):
        choice = askMenuChoice(["Add a category", "Rename a category",
                                "Remove a category", "Set planned amount", "Back"])
        budget = self.activeBudget()
        if choice == 5:
            return
        if choice == 1:
            name = askValidated("New category name: ", validateCategoryName)
            planned = askValidated("Planned amount (PKR): ", validateAmount)
            self.manager.addCategory(budget.budgetId, name, planned)
        else:
            existingName = askFromList("Which category?", list(budget.categories))
            if choice == 2:
                newName = askValidated("New name: ", validateCategoryName)
                self.manager.renameCategory(budget.budgetId, existingName, newName)
            elif choice == 3:
                self.manager.removeCategory(budget.budgetId, existingName)
            else:
                planned = askValidated("Planned amount (PKR): ", validateAmount)
                self.manager.setPlannedAmount(budget.budgetId, existingName, planned)
        print("\n  Done.")
        if budget.isPlannedOverBudget():
            print("  Warning: planned amounts are now higher than the monthly amount.")

    # ---------- Expenses ----------
    def recordExpense(self):
        budget = self.activeBudget()
        category = askFromList("Category:", list(budget.categories))
        amount = askValidated("Amount (PKR): ",
                              lambda value: validateAmount(value, "Expense amount", allowZero=False))
        description = askValidated("Description: ", validateDescription)
        date = askValidated(f"Date (YYYY-MM-DD, inside {budget.month}): ", validateDate)
        expenseId = input("Expense ID (press Enter for automatic): ").strip()
        expense = self.manager.recordExpense(budget.budgetId, category, amount,
                                             description, date, expenseId or None)
        print(f"\n  Recorded: {expense}")
        if budget.findOverspentCategories():
            print("  Warning: at least one category is now overspent.")

    def pickExpenseId(self):
        expenses = self.activeBudget().getAllExpenses()
        if not expenses:
            print("\n  There are no expenses yet.")
            return None
        return input("Expense ID: ").strip()

    def updateExpense(self):
        expenseId = self.pickExpenseId()
        if expenseId is None:
            return
        budget = self.activeBudget()
        current = budget.getExpense(expenseId)
        print(f"  Current: {current}")
        print("  Press Enter to keep a value.")
        changes = {}
        newAmount = input("  New amount: ").strip()
        if newAmount:
            changes["amount"] = newAmount
        newDescription = input("  New description: ").strip()
        if newDescription:
            changes["description"] = newDescription
        newDate = input("  New date (YYYY-MM-DD): ").strip()
        if newDate:
            changes["date"] = newDate
        if askYesNo("Change the category too?"):
            changes["category"] = askFromList("New category:", list(budget.categories))
        if not changes:
            print("  Nothing to change.")
            return
        print(f"\n  Updated: {self.manager.updateExpense(budget.budgetId, expenseId, **changes)}")

    def deleteExpense(self):
        expenseId = self.pickExpenseId()
        if expenseId is None:
            return
        if askYesNo(f"Really delete expense {expenseId}?"):
            self.manager.deleteExpense(self.activeBudgetId, expenseId)
            print("\n  Expense deleted.")

    def viewExpenses(self):
        budget = self.activeBudget()
        if not budget.getAllExpenses():
            print("\n  No expense records yet.")
            return
        choice = askMenuChoice(["All expenses", "Grouped by category"])
        if choice == 1:
            printTable(["ID", "Date", "Category", "Amount", "Description"],
                       [[item.expenseId, item.date, item.category, formatPkr(item.amount),
                         item.description] for item in budget.getAllExpenses()])
        else:
            for categoryName, expenseList in budget.groupExpensesByCategory().items():
                total = sum(item.amount for item in expenseList)
                print(f"\n  {categoryName} - {formatPkr(total)}")
                for item in expenseList:
                    print(f"     {item}")

    # ---------- Summary and PDF ----------
    def viewSummary(self):
        summary = self.manager.buildReportSummary(self.activeBudgetId)
        printHeader(f"Summary - {summary['budgetType']} ({summary['month']})")
        printTable(["Category", "Planned", "Actual", "Difference", "Status"],
                   [[row["category"], formatPkr(row["planned"]), formatPkr(row["actual"]),
                     formatPkr(row["difference"]), row["status"]] for row in summary["rows"]])
        print(f"\n  Available amount : {formatPkr(summary['totalAmount'])}")
        print(f"  Total planned    : {formatPkr(summary['totalPlanned'])}")
        print(f"  Total actual     : {formatPkr(summary['totalActual'])}")
        print(f"  Remaining balance: {formatPkr(summary['remainingBalance'])}")
        print(f"  Unallocated      : {formatPkr(summary['unallocated'])}")
        print(f"  Savings          : {formatPkr(summary['savings'])} ({summary['savingsPercent']}%)")
        if summary["plannedOverBudget"]:
            print("  Warning: planned amounts exceed the available amount.")
        if summary["overspentCategories"]:
            print("  Overspent categories: " + ", ".join(
                f"{item['category']} (+{formatPkr(item['excess'])})"
                for item in summary["overspentCategories"]))
        if summary["overallOverspent"]:
            print("  Warning: total spending is higher than the available amount.")

    def confirmAndGeneratePdf(self):
        self.viewSummary()
        if not askYesNo("Confirm this budget and create the PDF report?"):
            print("\n  Not confirmed, so no PDF was created.")
            return
        self.manager.confirmBudget(self.activeBudgetId)
        filePath = self.createPdfCallback(self.activeBudget())
        print(f"\n  PDF report created: {filePath}")
