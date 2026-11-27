"""Input validation functions.

Every function takes the raw value typed by the user (usually a string),
checks it, and returns a clean value. If the value is wrong it raises a
ValidationError with a message that explains what to fix.
"""

import re
from datetime import datetime

from utils.constants import (
    MAX_AMOUNT, MAX_DAYS, MAX_TRAVELLERS, TRAVEL_CATEGORIES,
)
from utils.errors import ValidationError

# Pre-compiled patterns so we do not rebuild them on every call
WHOLE_NUMBER_PATTERN = re.compile(r"^-?\d+$")
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
GITHUB_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
EXPENSE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
CATEGORY_PATTERN = re.compile(r"^[A-Za-z0-9 &'/-]+$")


def parseWholeNumber(rawValue, fieldName, minimum, maximum=None):
    """Convert text to an int and make sure it lies inside the allowed range."""
    # bool is a subclass of int in Python, so reject it explicitly
    if isinstance(rawValue, bool) or rawValue is None:
        raise ValidationError(f"{fieldName} is required.")

    textValue = str(rawValue).strip().replace(",", "")
    if textValue == "":
        raise ValidationError(f"{fieldName} cannot be empty.")
    if not WHOLE_NUMBER_PATTERN.match(textValue):
        raise ValidationError(f"{fieldName} must be a whole number (digits only).")

    numberValue = int(textValue)
    if numberValue < minimum:
        if minimum == 0:
            raise ValidationError(f"{fieldName} cannot be negative.")
        raise ValidationError(f"{fieldName} must be at least {minimum}.")
    if maximum is not None and numberValue > maximum:
        raise ValidationError(f"{fieldName} cannot be more than {maximum:,}.")
    return numberValue


def validateBudget(rawValue):
    """Trip budget in PKR: must be a positive whole number."""
    return parseWholeNumber(rawValue, "Budget", 1, MAX_AMOUNT)


def validateTravellers(rawValue):
    """Number of travellers: 1 up to MAX_TRAVELLERS."""
    return parseWholeNumber(rawValue, "Number of travellers", 1, MAX_TRAVELLERS)


def validateDays(rawValue):
    """Trip length in days: 1 up to MAX_DAYS."""
    return parseWholeNumber(rawValue, "Number of days", 1, MAX_DAYS)


def validateNights(rawValue, days):
    """Nights: 0 is allowed, but nights can never be more than days."""
    nights = parseWholeNumber(rawValue, "Number of nights", 0, MAX_DAYS)
    if nights > days:
        raise ValidationError(
            f"Nights ({nights}) cannot be greater than days ({days})."
        )
    return nights


def validateAmount(rawValue, fieldName="Amount", allowZero=True):
    """Money amount in PKR for planned or actual budget values."""
    minimum = 0 if allowZero else 1
    return parseWholeNumber(rawValue, fieldName, minimum, MAX_AMOUNT)


def validateMenuChoice(rawValue, validChoices):
    """Make sure a menu answer is one of the allowed numbers."""
    textValue = str(rawValue).strip()
    if not textValue.isdigit() or int(textValue) not in validChoices:
        allowedText = ", ".join(str(choice) for choice in validChoices)
        raise ValidationError(f"Invalid option. Please choose one of: {allowedText}.")
    return int(textValue)


def validateChoice(rawValue, allowedValues, fieldName):
    """Match text against a list of allowed names, ignoring upper/lower case."""
    textValue = str(rawValue or "").strip().lower()
    if textValue == "":
        raise ValidationError(f"{fieldName} cannot be empty.")
    # Build a lookup so we can return the correctly spelled version
    lookup = {str(item).lower(): item for item in allowedValues}
    if textValue not in lookup:
        raise ValidationError(
            f"Invalid {fieldName.lower()} '{str(rawValue).strip()}'. "
            f"Choose from: {', '.join(allowedValues)}."
        )
    return lookup[textValue]


def validateTravelCategory(rawValue):
    """Travel category must be Budget, Standard or Premium."""
    return validateChoice(rawValue, TRAVEL_CATEGORIES, "Travel category")


def validateCategoryName(rawValue):
    """Budget category names: 2-40 characters, letters/numbers and a few symbols."""
    cleanName = " ".join(str(rawValue or "").split())  # trims and fixes spacing
    if cleanName == "":
        raise ValidationError("Category name cannot be empty.")
    if len(cleanName) < 2 or len(cleanName) > 40:
        raise ValidationError("Category name must be 2 to 40 characters long.")
    if not CATEGORY_PATTERN.match(cleanName):
        raise ValidationError(
            "Category name can only use letters, numbers, spaces and & ' / -"
        )
    if not any(character.isalpha() for character in cleanName):
        raise ValidationError("Category name must contain at least one letter.")
    return cleanName


def validateMonth(rawValue):
    """Budget month in YYYY-MM format, for example 2026-03."""
    textValue = str(rawValue or "").strip()
    try:
        datetime.strptime(textValue, "%Y-%m")
    except ValueError:
        raise ValidationError("Month must be in YYYY-MM format, e.g. 2026-03.")
    return textValue


def validateDate(rawValue):
    """Expense date in YYYY-MM-DD format."""
    textValue = str(rawValue or "").strip()
    try:
        datetime.strptime(textValue, "%Y-%m-%d")
    except ValueError:
        raise ValidationError("Date must be a real date in YYYY-MM-DD format.")
    return textValue


def validateExpenseId(rawValue):
    """Expense ID: required, short, and made of safe characters only."""
    textValue = str(rawValue or "").strip()
    if textValue == "":
        raise ValidationError("Expense ID is missing.")
    if not EXPENSE_ID_PATTERN.match(textValue):
        raise ValidationError(
            "Expense ID can only contain letters, numbers, - and _ (max 20)."
        )
    return textValue


def validateDescription(rawValue):
    """Expense description: required text up to 100 characters."""
    textValue = " ".join(str(rawValue or "").split())
    if textValue == "":
        raise ValidationError("Description cannot be empty.")
    if len(textValue) > 100:
        raise ValidationError("Description must be 100 characters or fewer.")
    return textValue


def validateEmail(rawValue):
    """Basic e-mail format check."""
    textValue = str(rawValue or "").strip()
    if not EMAIL_PATTERN.match(textValue):
        raise ValidationError(f"'{textValue}' is not a valid email address.")
    return textValue


def validateDeveloperConfig(config):
    """Check the developer.json content and return a cleaned copy."""
    if not isinstance(config, dict):
        raise ValidationError("Developer configuration must be a JSON object.")

    requiredKeys = ("developer_name", "github_username", "email")
    missingKeys = [key for key in requiredKeys
                   if not str(config.get(key, "")).strip()]
    if missingKeys:
        raise ValidationError(
            "Developer information is missing: " + ", ".join(missingKeys)
        )

    githubUsername = str(config["github_username"]).strip()
    if not GITHUB_PATTERN.match(githubUsername):
        raise ValidationError(f"'{githubUsername}' is not a valid GitHub username.")

    return {
        "developer_name": str(config["developer_name"]).strip(),
        "github_username": githubUsername,
        "email": validateEmail(config["email"]),
    }
