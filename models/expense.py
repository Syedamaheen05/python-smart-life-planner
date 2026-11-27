"""Expense model: one real amount of money spent."""

from utils.validators import (
    validateAmount, validateCategoryName, validateDate,
    validateDescription, validateExpenseId,
)


class Expense:
    """A single spending record. Values are validated when it is created."""

    def __init__(self, expenseId, category, amount, description, date):
        # Each value is cleaned and checked before being stored
        self._expenseId = validateExpenseId(expenseId)
        self._category = validateCategoryName(category)
        self._amount = validateAmount(amount, "Expense amount", allowZero=False)
        self._description = validateDescription(description)
        self._date = validateDate(date)

    # ---------- Read-only properties ----------
    @property
    def expenseId(self):
        return self._expenseId

    @property
    def category(self):
        return self._category

    @property
    def amount(self):
        return self._amount

    @property
    def description(self):
        return self._description

    @property
    def date(self):
        return self._date

    @property
    def month(self):
        """The YYYY-MM part of the date, used to match the budget month."""
        return self._date[:7]

    def copyWith(self, **changes):
        """Return a new, validated Expense with some fields replaced."""
        return Expense(
            expenseId=self._expenseId,
            category=changes.get("category", self._category),
            amount=changes.get("amount", self._amount),
            description=changes.get("description", self._description),
            date=changes.get("date", self._date),
        )

    def toDict(self):
        return {
            "expenseId": self._expenseId,
            "category": self._category,
            "amount": self._amount,
            "description": self._description,
            "date": self._date,
        }

    @classmethod
    def fromDict(cls, data):
        return cls(
            expenseId=data["expenseId"],
            category=data["category"],
            amount=data["amount"],
            description=data["description"],
            date=data["date"],
        )

    def __str__(self):
        return (f"[{self._expenseId}] {self._date} | {self._category} | "
                f"PKR {self._amount:,} | {self._description}")
