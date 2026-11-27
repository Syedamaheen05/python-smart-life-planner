"""Small helpers for printing and asking questions in the terminal."""

from utils.errors import ValidationError
from utils.validators import validateMenuChoice


def printHeader(titleText):
    """Print a title between two lines."""
    print("\n" + "=" * 60)
    print(f"  {titleText}")
    print("=" * 60)


def askValidated(promptText, validatorFunction):
    """Keep asking until the validator accepts the answer, then return the clean value."""
    while True:
        answer = input(promptText)
        try:
            return validatorFunction(answer)
        except ValidationError as error:
            print(f"  ! {error}")


def askMenuChoice(optionTexts):
    """Show a numbered menu and return the number the user picked."""
    for number, text in enumerate(optionTexts, start=1):
        print(f"  {number}. {text}")
    validNumbers = list(range(1, len(optionTexts) + 1))
    return askValidated("Choose an option: ", lambda value: validateMenuChoice(value, validNumbers))


def askFromList(promptText, options):
    """Show options as a numbered list and return the chosen item."""
    print(promptText)
    optionList = list(options)
    choiceNumber = askMenuChoice(optionList)
    return optionList[choiceNumber - 1]


def askYesNo(promptText):
    """Ask a yes/no question; returns True for yes."""
    while True:
        answer = input(f"{promptText} (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  ! Please type y or n.")


def printTable(headers, rows):
    """Print a simple text table with columns sized to the longest value."""
    allRows = [headers] + [[str(cell) for cell in row] for row in rows]
    widths = [max(len(str(row[index])) for row in allRows) for index in range(len(headers))]
    separator = "-+-".join("-" * width for width in widths)
    for rowIndex, row in enumerate(allRows):
        print(" | ".join(str(cell).ljust(widths[index]) for index, cell in enumerate(row)))
        if rowIndex == 0:
            print(separator)
