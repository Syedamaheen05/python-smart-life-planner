"""Shared fixtures used by many test files.

The test destinations use simple round prices so every expected result
can be checked by hand. No real user data is touched: files go to tmp_path.
"""

import pytest

from models.destination import Destination
from models.trip import TripRequest
from services.budget_manager import MonthlyBudgetManager
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator
from services.trip_planner import TripPlanner
from utils.data_manager import DataManager


def makeCosts(transport, room, food, activities, misc):
    """Build one price table in the same shape as destinations.json."""
    return {
        "transportPerPerson": transport,
        "roomPerNight": room,
        "foodPerPersonPerDay": food,
        "activitiesPerPersonPerDay": activities,
        "miscPerPersonPerDay": misc,
    }


@pytest.fixture
def testDestination():
    """Testville: room capacity 3, Budget and Standard categories only."""
    return Destination(
        name="Testville", region="Test Region", category="Mountains", roomCapacity=3,
        costsByCategory={"Budget": makeCosts(600, 1200, 300, 100, 50),
                         "Standard": makeCosts(1000, 2000, 500, 200, 100)},
        transportOptions=["Bus", "Private Car"],
        accommodationOptions=["Guest House", "Hotel"],
        attractions=["Old Fort", "Lake View", "Bazaar"],
        activities=["Hiking", "Boating"])


@pytest.fixture
def cheapDestination():
    """Cheapville: a cheaper lake destination with room capacity 4."""
    return Destination(
        name="Cheapville", region="Test Region", category="Lakes & Nature", roomCapacity=4,
        costsByCategory={"Budget": makeCosts(300, 600, 200, 50, 50),
                         "Standard": makeCosts(500, 1000, 300, 100, 50)},
        transportOptions=["Bus", "Private Car"],
        accommodationOptions=["Guest House", "Hotel"],
        attractions=["Lake Shore", "Hill Top"],
        activities=["Boating"])


@pytest.fixture
def standardRequest():
    """4 travellers, 3 days, 2 nights at Testville. Total cost is PKR 23,320."""
    return TripRequest(
        departureCity="Islamabad", destinationName="Testville", budget=30000,
        travellers=4, days=3, nights=2, travelCategory="Standard",
        transportPreference="Bus", accommodationPreference="Hotel")


@pytest.fixture
def rawTripValues():
    """Raw (string) values exactly as a user would type them."""
    return {
        "budget": "30000", "travellers": "4", "days": "3", "nights": "2",
        "travelCategory": "Standard", "transportPreference": "Bus",
        "accommodationPreference": "Hotel", "departureCity": "Islamabad",
        "destinationName": "Testville",
    }


@pytest.fixture
def calculator():
    return TripCostCalculator()


@pytest.fixture
def checker():
    return TripFeasibilityChecker()


@pytest.fixture
def dataManager(tmp_path):
    """A DataManager that only uses a temporary folder."""
    return DataManager(str(tmp_path / "data"), str(tmp_path / "config"),
                       str(tmp_path / "reports"))


@pytest.fixture
def planner(testDestination, cheapDestination, dataManager):
    return TripPlanner([testDestination, cheapDestination], dataManager)


@pytest.fixture
def budgetManager(dataManager):
    return MonthlyBudgetManager(dataManager)


@pytest.fixture
def developerConfig():
    return {"developer_name": "Test Developer", "github_username": "test-dev-user",
            "email": "test.dev@example.com"}
