"""Trip models: the request typed by the user, the cost breakdown and the plan."""

import uuid
from collections import namedtuple
from datetime import datetime

# namedtuple: an immutable record with named fields, ideal for cost results
CostBreakdown = namedtuple("CostBreakdown", [
    "transportation", "roomsRequired", "accommodation", "food",
    "activities", "miscellaneous", "subtotal", "emergencyAllowance",
    "totalCost", "costPerPerson",
])


class TripRequest:
    """Everything the user asked for. Values here are already validated."""

    def __init__(self, departureCity, destinationName, budget, travellers,
                 days, nights, travelCategory, transportPreference,
                 accommodationPreference):
        self.departureCity = departureCity
        self.destinationName = destinationName
        self.budget = budget
        self.travellers = travellers
        self.days = days
        self.nights = nights
        self.travelCategory = travelCategory
        self.transportPreference = transportPreference
        self.accommodationPreference = accommodationPreference

    def toDict(self):
        return dict(self.__dict__)

    def copyWith(self, **changes):
        """Return a copy with some fields changed; the original stays untouched."""
        newValues = self.toDict()
        newValues.update(changes)
        return TripRequest(**newValues)

    @classmethod
    def fromDict(cls, data):
        return cls(**{key: data[key] for key in (
            "departureCity", "destinationName", "budget", "travellers", "days",
            "nights", "travelCategory", "transportPreference",
            "accommodationPreference")})


class TripPlan:
    """A request together with its calculated costs, status and itinerary."""

    def __init__(self, request, breakdown, feasibilityStatus, difference,
                 itinerary, planId=None, createdAt=None, isConfirmed=False):
        self.request = request
        self.breakdown = breakdown
        self.feasibilityStatus = feasibilityStatus
        self.difference = difference          # budget - total (negative = shortage)
        self.itinerary = itinerary            # list of {"day", "title", "items"}
        self.planId = planId or self._createPlanId()
        self.createdAt = createdAt or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._isConfirmed = isConfirmed

    @staticmethod
    def _createPlanId():
        """Unique ID like TRIP-20260301-A1B2C3."""
        return f"TRIP-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"

    @property
    def isConfirmed(self):
        return self._isConfirmed

    def markConfirmed(self):
        self._isConfirmed = True

    def toDict(self):
        return {
            "planId": self.planId,
            "createdAt": self.createdAt,
            "isConfirmed": self._isConfirmed,
            "request": self.request.toDict(),
            "breakdown": self.breakdown._asdict(),
            "feasibilityStatus": self.feasibilityStatus,
            "difference": self.difference,
            "itinerary": self.itinerary,
        }

    @classmethod
    def fromDict(cls, data):
        """Rebuild a plan from saved JSON. Raises KeyError/TypeError if corrupted."""
        return cls(
            request=TripRequest.fromDict(data["request"]),
            breakdown=CostBreakdown(**data["breakdown"]),
            feasibilityStatus=data["feasibilityStatus"],
            difference=int(data["difference"]),
            itinerary=list(data["itinerary"]),
            planId=data["planId"],
            createdAt=data["createdAt"],
            isConfirmed=bool(data["isConfirmed"]),
        )
