"""Small reusable calculation helpers.

All money in this project is stored as whole PKR integers, so we never
suffer from floating point rounding mistakes at the PKR 1 boundaries.
"""


def ceilDivide(numerator, denominator):
    """Divide and round UP to the next whole number (e.g. 7 / 3 -> 3)."""
    if denominator <= 0:
        raise ValueError("Denominator must be greater than zero.")
    # Negating twice turns Python's floor division into ceiling division
    return -(-numerator // denominator)


def applyPercentage(amount, percent, roundUp=False):
    """Return `percent` % of `amount` as a whole number of rupees."""
    rawValue = amount * percent
    if roundUp:
        return ceilDivide(rawValue, 100)
    # Adding 50 before dividing rounds half-up instead of always down
    return (rawValue + 50) // 100


def calculatePercentage(part, whole):
    """Return what percent `part` is of `whole`, rounded to 2 decimals."""
    if whole == 0:
        return 0.0
    return round(part * 100 / whole, 2)


def formatPkr(amount):
    """Format a number as PKR text, for example 25000 -> 'PKR 25,000'."""
    roundedAmount = int(round(amount))
    if roundedAmount < 0:
        return f"-PKR {abs(roundedAmount):,}"
    return f"PKR {roundedAmount:,}"
