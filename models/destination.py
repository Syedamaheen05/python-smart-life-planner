"""Destination model: one place in the destination database."""

from utils.constants import DESTINATION_TYPES
from utils.errors import DestinationDataError

# Every travel category must provide all of these price fields
REQUIRED_COST_FIELDS = (
    "transportPerPerson",
    "roomPerNight",
    "foodPerPersonPerDay",
    "activitiesPerPersonPerDay",
    "miscPerPersonPerDay",
)


class Destination:
    """Holds the details and estimated prices for one destination.

    The attributes start with an underscore (encapsulation): other code
    reads them through the properties below and cannot change them by mistake.
    """

    def __init__(self, name, region, category, roomCapacity, costsByCategory,
                 transportOptions, accommodationOptions, attractions, activities):
        self._name = name
        self._region = region
        self._category = category
        self._roomCapacity = roomCapacity
        self._costsByCategory = costsByCategory
        self._transportOptions = list(transportOptions)
        self._accommodationOptions = list(accommodationOptions)
        self._attractions = list(attractions)
        self._activities = list(activities)

    # ---------- Read-only properties ----------
    @property
    def name(self):
        return self._name

    @property
    def region(self):
        return self._region

    @property
    def category(self):
        return self._category

    @property
    def roomCapacity(self):
        return self._roomCapacity

    @property
    def transportOptions(self):
        return list(self._transportOptions)

    @property
    def accommodationOptions(self):
        return list(self._accommodationOptions)

    @property
    def attractions(self):
        return list(self._attractions)

    @property
    def activities(self):
        return list(self._activities)

    @property
    def travelCategories(self):
        """Travel categories (Budget/Standard/Premium) this place offers."""
        return list(self._costsByCategory.keys())

    # ---------- Availability checks ----------
    def supportsTravelCategory(self, travelCategory):
        return travelCategory in self._costsByCategory

    def supportsTransport(self, transportName):
        return transportName in self._transportOptions

    def supportsAccommodation(self, accommodationName):
        return accommodationName in self._accommodationOptions

    def getCosts(self, travelCategory):
        """Return the price dictionary for a travel category or raise an error."""
        if travelCategory not in self._costsByCategory:
            raise DestinationDataError(
                f"{self._name} has no cost information for the "
                f"'{travelCategory}' category."
            )
        return dict(self._costsByCategory[travelCategory])

    # ---------- Conversion to / from JSON dictionaries ----------
    def toDict(self):
        return {
            "name": self._name,
            "region": self._region,
            "category": self._category,
            "roomCapacity": self._roomCapacity,
            "costs": self._costsByCategory,
            "transportOptions": self._transportOptions,
            "accommodationOptions": self._accommodationOptions,
            "attractions": self._attractions,
            "activities": self._activities,
        }

    @classmethod
    def fromDict(cls, data):
        """Build a Destination from JSON data, rejecting bad or missing values."""
        if not isinstance(data, dict):
            raise DestinationDataError("Destination entry must be an object.")

        name = str(data.get("name", "")).strip()
        if not name:
            raise DestinationDataError("A destination is missing its name.")
        if data.get("category") not in DESTINATION_TYPES:
            raise DestinationDataError(f"{name}: invalid destination category.")

        roomCapacity = data.get("roomCapacity")
        if not isinstance(roomCapacity, int) or roomCapacity <= 0:
            raise DestinationDataError(f"{name}: room capacity must be a positive number.")

        costsByCategory = data.get("costs")
        if not isinstance(costsByCategory, dict) or not costsByCategory:
            raise DestinationDataError(f"{name}: cost information is missing.")

        # Check every price in every travel category
        for travelCategory, priceTable in costsByCategory.items():
            if not isinstance(priceTable, dict):
                raise DestinationDataError(f"{name}: invalid prices for {travelCategory}.")
            for fieldName in REQUIRED_COST_FIELDS:
                priceValue = priceTable.get(fieldName)
                if (not isinstance(priceValue, int) or isinstance(priceValue, bool)
                        or priceValue < 0):
                    raise DestinationDataError(
                        f"{name}: '{fieldName}' for {travelCategory} must be a "
                        "non-negative whole number."
                    )

        transportOptions = data.get("transportOptions") or []
        accommodationOptions = data.get("accommodationOptions") or []
        if not transportOptions or not accommodationOptions:
            raise DestinationDataError(f"{name}: transport/accommodation options missing.")

        return cls(
            name=name,
            region=str(data.get("region", "Unknown")),
            category=data["category"],
            roomCapacity=roomCapacity,
            costsByCategory=costsByCategory,
            transportOptions=transportOptions,
            accommodationOptions=accommodationOptions,
            attractions=data.get("attractions", []),
            activities=data.get("activities", []),
        )

    def __str__(self):
        return f"{self._name} ({self._region}) - {self._category}"
