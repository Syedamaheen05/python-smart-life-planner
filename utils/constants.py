"""Fixed values (limits, categories, price adjustments) shared by the whole app."""

# ---------- Limits used for input validation ----------
MAX_TRAVELLERS = 50            # largest group the planner supports
MAX_DAYS = 30                  # longest trip the planner supports
MAX_AMOUNT = 1_000_000_000     # largest money value accepted (PKR)

# ---------- Trip planner settings ----------
EMERGENCY_PERCENT = 10         # emergency allowance added on top of the trip cost
TRAVEL_CATEGORIES = ("Budget", "Standard", "Premium")
DESTINATION_TYPES = ("Mountains", "Historical Places", "Lakes & Nature")
DESTINATION_FILTERS = DESTINATION_TYPES + ("Any",)

# Percentage applied to the base transport price for each transport choice
TRANSPORT_PERCENT = {"Bus": 90, "Private Car": 130, "Flight": 220}

# Percentage applied to the base room price for each accommodation choice
ACCOMMODATION_PERCENT = {"Guest House": 80, "Hotel": 100, "Resort": 140}

# Base transport prices in the JSON file are quoted from Islamabad (100%).
# Other departure cities are cheaper or dearer depending on distance.
DEPARTURE_CITY_PERCENT = {
    "Islamabad": 100,
    "Rawalpindi": 100,
    "Lahore": 115,
    "Peshawar": 90,
    "Faisalabad": 125,
    "Multan": 150,
    "Quetta": 200,
    "Karachi": 220,
}
LOCAL_TRIP_PERCENT = 10        # used when the departure city IS the destination

# ---------- Monthly budget settings ----------
BUDGET_TYPES = ("Home & Kitchen", "Personal Finance")

DEFAULT_CATEGORIES = {
    "Home & Kitchen": [
        "Grocery", "Electricity", "Gas", "Water", "Internet", "Rent",
        "Kitchen Supplies", "Medical Expenses", "Transportation",
        "Emergency Savings", "Other Expenses",
    ],
    "Personal Finance": [
        "Cosmetics & Personal Care", "Fitness & Gym", "Health & Medical",
        "Shopping", "Clothing", "Food & Restaurants", "Transportation",
        "Education", "Entertainment", "Investments & Savings", "Other Expenses",
    ],
}

# Categories whose money counts as "saved" rather than "spent and gone"
SAVINGS_CATEGORIES = {"Emergency Savings", "Investments & Savings"}

RECENT_ACTIVITY_LIMIT = 10     # how many recent actions the deque remembers
