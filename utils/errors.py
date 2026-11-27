"""Custom exception classes used across Smart Life Planner.

Having our own exception types lets the menu code catch only the errors
we expect and show a friendly message instead of crashing.
"""


class SmartLifePlannerError(Exception):
    """Base class for every error raised on purpose by this application."""


class ValidationError(SmartLifePlannerError):
    """Raised when a value typed by the user is not acceptable."""


class DestinationDataError(SmartLifePlannerError):
    """Raised when a destination has missing or invalid cost information."""


class TripPlanningError(SmartLifePlannerError):
    """Raised when a trip plan cannot be created or changed."""


class BudgetError(SmartLifePlannerError):
    """Raised when a monthly budget operation is not allowed."""


class DataFileError(SmartLifePlannerError):
    """Raised when a data file cannot be read or written."""


class PDFGenerationError(SmartLifePlannerError):
    """Raised when a PDF report cannot be created."""
