"""Tests for utils/validators.py"""

import pytest

from utils.errors import ValidationError
from utils.validators import (
    validateAmount, validateBudget, validateCategoryName, validateChoice,
    validateDate, validateDays, validateDeveloperConfig, validateEmail,
    validateExpenseId, validateMenuChoice, validateMonth, validateNights,
    validateTravellers, validateTravelCategory,
)


@pytest.mark.parametrize("rawValue, expected", [
    ("50000", 50000), (" 1 ", 1), ("1,500,000", 1500000), (25000, 25000),
])
def testValidBudgetIsAccepted(rawValue, expected):
    assert validateBudget(rawValue) == expected


@pytest.mark.parametrize("rawValue", ["", "   ", "abc", "0", "-100", "12.5", "5k", None, True])
def testInvalidBudgetIsRejected(rawValue):
    with pytest.raises(ValidationError):
        validateBudget(rawValue)


@pytest.mark.parametrize("rawValue, expected", [("1", 1), ("4", 4), ("50", 50)])
def testValidTravellersAreAccepted(rawValue, expected):
    assert validateTravellers(rawValue) == expected


@pytest.mark.parametrize("rawValue", ["0", "-2", "abc", "", "51", "1000"])
def testInvalidTravellersAreRejected(rawValue):
    with pytest.raises(ValidationError):
        validateTravellers(rawValue)


@pytest.mark.parametrize("rawValue", ["0", "-1", "x", "", "31"])
def testInvalidDaysAreRejected(rawValue):
    with pytest.raises(ValidationError):
        validateDays(rawValue)


def testMaximumDaysAreAccepted():
    assert validateDays("30") == 30


@pytest.mark.parametrize("rawNights, days, expected", [
    ("0", 3, 0), ("2", 3, 2), ("3", 3, 3), ("0", 1, 0),
])
def testValidNightsAreAccepted(rawNights, days, expected):
    assert validateNights(rawNights, days) == expected


@pytest.mark.parametrize("rawNights, days", [("-1", 3), ("4", 3), ("abc", 3), ("", 3), ("2", 1)])
def testInvalidNightsAreRejected(rawNights, days):
    with pytest.raises(ValidationError):
        validateNights(rawNights, days)


@pytest.mark.parametrize("rawValue, validChoices", [("1", [1, 2, 3]), (" 3 ", [1, 2, 3])])
def testValidMenuChoice(rawValue, validChoices):
    assert validateMenuChoice(rawValue, validChoices) in validChoices


@pytest.mark.parametrize("rawValue", ["0", "4", "-1", "abc", "", "1.5"])
def testInvalidMenuChoice(rawValue):
    with pytest.raises(ValidationError):
        validateMenuChoice(rawValue, [1, 2, 3])


def testTravelCategoryIgnoresCase():
    assert validateTravelCategory("pReMiUm") == "Premium"


@pytest.mark.parametrize("rawValue", ["", "Luxury", "gold"])
def testInvalidTravelCategoryIsRejected(rawValue):
    with pytest.raises(ValidationError):
        validateTravelCategory(rawValue)


def testValidateChoiceReturnsCorrectSpelling():
    assert validateChoice("private car", ["Bus", "Private Car"], "Transport") == "Private Car"


@pytest.mark.parametrize("rawValue, allowZero", [("0", True), ("500", True), ("500", False)])
def testValidAmounts(rawValue, allowZero):
    assert validateAmount(rawValue, "Amount", allowZero) == int(rawValue)


@pytest.mark.parametrize("rawValue, allowZero", [("-1", True), ("abc", True), ("", True), ("0", False)])
def testInvalidAmounts(rawValue, allowZero):
    with pytest.raises(ValidationError):
        validateAmount(rawValue, "Amount", allowZero)


@pytest.mark.parametrize("rawValue, expected", [
    ("Pet Care", "Pet Care"), ("  pet    care ", "pet care"), ("Health & Gym", "Health & Gym"),
])
def testValidCategoryNames(rawValue, expected):
    assert validateCategoryName(rawValue) == expected


@pytest.mark.parametrize("rawValue", ["", "  ", "A", "123", "Bad<Name>", "x" * 41, None])
def testInvalidCategoryNames(rawValue):
    with pytest.raises(ValidationError):
        validateCategoryName(rawValue)


@pytest.mark.parametrize("rawValue", ["2026-03", " 2025-12 "])
def testValidMonth(rawValue):
    assert validateMonth(rawValue) == rawValue.strip()


@pytest.mark.parametrize("rawValue", ["2026-13", "March", "2026/03", "", "26-03"])
def testInvalidMonth(rawValue):
    with pytest.raises(ValidationError):
        validateMonth(rawValue)


@pytest.mark.parametrize("rawValue", ["2026-02-30", "2026-03-5x", "", "05-03-2026"])
def testInvalidDate(rawValue):
    with pytest.raises(ValidationError):
        validateDate(rawValue)


def testValidDate():
    assert validateDate("2026-03-05") == "2026-03-05"


@pytest.mark.parametrize("rawValue", ["", "   ", "has space", "bad/id", "x" * 21, None])
def testInvalidExpenseIds(rawValue):
    with pytest.raises(ValidationError):
        validateExpenseId(rawValue)


@pytest.mark.parametrize("rawValue", ["a@b.com", "first.last@mail.example.org"])
def testValidEmail(rawValue):
    assert validateEmail(rawValue) == rawValue


@pytest.mark.parametrize("rawValue", ["", "plain", "a@b", "@b.com", "a b@c.com"])
def testInvalidEmail(rawValue):
    with pytest.raises(ValidationError):
        validateEmail(rawValue)


def testValidDeveloperConfig(developerConfig):
    assert validateDeveloperConfig(developerConfig)["github_username"] == "test-dev-user"


@pytest.mark.parametrize("brokenKey", ["developer_name", "github_username", "email"])
def testMissingDeveloperFieldIsRejected(developerConfig, brokenKey):
    developerConfig[brokenKey] = ""
    with pytest.raises(ValidationError):
        validateDeveloperConfig(developerConfig)


def testInvalidDeveloperEmailIsRejected(developerConfig):
    developerConfig["email"] = "not-an-email"
    with pytest.raises(ValidationError):
        validateDeveloperConfig(developerConfig)


def testDeveloperConfigMustBeDictionary():
    with pytest.raises(ValidationError):
        validateDeveloperConfig(["not", "a", "dict"])
