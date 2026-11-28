<p align="center">
  <img src="assets/banner.svg" alt="Smart Life Planner banner" width="100%">
</p>

<p align="center">
  <a href="https://syedamaheen05.github.io/python-smart-life-planner/"><b>🔗 Live Demo</b></a>
  &nbsp;|&nbsp;
  <a href="https://github.com/Syedamaheen05/python-smart-life-planner"><b>Source Code</b></a>
  &nbsp;|&nbsp;
  <a href="#13-testing-with-pytest"><b>Tests</b></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/tests-339%20passed-brightgreen" alt="339 tests passed">
  <img src="https://img.shields.io/badge/PDF-reportlab-orange" alt="reportlab">
  <a href="https://github.com/Syedamaheen05/python-smart-life-planner/stargazers"><img src="https://img.shields.io/github/stars/Syedamaheen05/python-smart-life-planner?style=social" alt="GitHub stars"></a>
</p>

# Smart Life Planner – Pakistan Trip Planner & Monthly Budget Manager

**Author:** Syyeda Maheen Bukhari ([@Syedamaheen05](https://github.com/Syedamaheen05))

> ⭐ **If you like this project, please give it a star on GitHub!** It helps others find it.
> [**Star this repository**](https://github.com/Syedamaheen05/python-smart-life-planner) · [**Try the live demo**](https://syedamaheen05.github.io/python-smart-life-planner/)

### Run the HTML preview

Open `docs/index.html` in a modern desktop browser. Keep the entire `docs/` folder together when moving it or publishing it through GitHub Pages.

- **Trip Planner** updates the cost breakdown and day-wise itinerary as you edit. Use the destination type filter and open **Browse and compare destinations** to compare costs. Review a ranked alternative or your own draft, then choose **Confirm & save**. **Cancel changes** restores the last confirmed plan. **Download confirmed PDF** uses that saved plan.
- **Budget Manager** lets you create and reopen monthly budgets, manage categories and planned amounts, and add, edit, delete or filter dated expense records. Confirm the budget to enable its PDF download. Changes require a new confirmation.
- **Reports** lists the PDFs generated in the browser and lets you download them again. The preview stores records and report snapshots in the current browser, separately from the Python app's JSON files.

The preview downloads PDFs with the bundled MIT-licensed pdf-lib. The command-line application creates PDFs with ReportLab. After changing the destinations, developer details or shared constants, run `python docs/update_preview_data.py` to refresh the static preview data.

A menu-driven **Python** application (Python 3.10+) that helps a user plan trips inside Pakistan and manage a monthly budget. Both modules calculate real costs, validate every input, save their data to JSON files and create PDF reports with `reportlab`. The project is tested with `pytest`.

## 1. Problem Statement

Planning a trip is hard to do by hand: the cost depends on transport, rooms, food, activities and an emergency reserve, and when the total is above the budget it is not obvious what to change. Household and personal budgets have a similar problem: people plan amounts but do not see where they overspend. This project solves both problems:

* it **calculates** the full cost of a trip and says clearly whether it fits the budget;
* when it does not fit, it **calculates** (never guesses) alternatives that really fit;
* it tracks planned vs. actual monthly spending, savings and overspending;
* it creates professional **PDF reports** after the user confirms.

## 2. Features

### Pakistan Trip Planner
* Inputs: budget, travellers, departure city, days, nights, destination (or destination type), travel category (Budget / Standard / Premium), transport and accommodation preference.
* Days and nights are separate. A trip may have **zero nights** (accommodation cost = 0).
* 9 destinations: Murree, Nathiagali, Swat, Kalam, Hunza, Skardu, Naran, Lahore, Islamabad.
* Full cost breakdown, cost per person, remaining budget or shortage.
* Feasibility status: *Within Budget*, *Exactly Within Budget*, *Over Budget*.
* Optimization when over budget (see section 4).
* Modify a confirmed plan (several fields at once) → review → confirm or cancel.
* Day-wise itinerary that matches the real number of days and nights.
* PDF report (only after confirmation).

### Monthly Budget Manager
* Two budget types: **Home & Kitchen** and **Personal Finance**, plus custom categories.
* Create budgets, set planned amounts, add / rename / remove categories.
* Record, update and delete expenses (automatic or manual IDs).
* View all expenses or expenses grouped by category.
* Totals: planned, actual, remaining balance, unallocated amount, savings and savings %.
* Overall and per-category overspending warnings.
* Save / load all budgets; PDF financial report after confirmation.

### Main menu
1. Pakistan Trip Planner  2. Monthly Budget Manager  3. View Previous Reports  4. Developer Information  5. Exit

## 3. How the Two Modules Work

**Trip workflow:** the user answers prompts → `TripPlanner.buildRequest()` validates every value → `TripCostCalculator` prices the trip → `TripFeasibilityChecker` classifies it → the plan is shown as **pending** → the user confirms (saved to `data/trips.json`) or cancels (nothing changes).

**Budget workflow:** create a budget (month, amount, type) → set planned amounts → record expenses → view the summary → confirm → PDF. Any change after confirmation removes the confirmed flag, so the PDF always matches the final data.

### 3.1 Overall Application Flow

```mermaid
flowchart TD
    A(["Start: python main.py"]) --> B["Load data: destinations, saved trips, saved budgets, developer config"]
    B --> C{"Main Menu"}
    C -->|1| D["Pakistan Trip Planner"]
    C -->|2| E["Monthly Budget Manager"]
    C -->|3| F["View Previous Reports"]
    C -->|4| G["Developer Information"]
    C -->|5| H(["Exit"])
    D --> C
    E --> C
    F --> C
    G --> C
```

### 3.2 Pakistan Trip Planner Flow

```mermaid
flowchart TD
    A["Enter budget, travellers, departure city, days and nights"] --> B{"Inputs valid?"}
    B -->|No| B1["Show error message"] --> A
    B -->|Yes| C{"Know the destination?"}
    C -->|Yes| D["Choose destination, travel category, transport and accommodation"]
    C -->|No| E["Choose destination type, category and preferences"]
    E --> F["Compare all matching destinations by total cost"]
    F --> G{"Any destination affordable?"}
    G -->|No| H["Show cheapest option and what would make it affordable"]
    G -->|Yes| I["Pick a destination, or 0 to go back"]
    H --> I
    I -->|0| Z(["Back to trip menu"])
    D --> J["TripCostCalculator: transport, rooms, accommodation, food, activities, emergency allowance"]
    I --> J
    J --> K["TripFeasibilityChecker: Within, Exactly Within or Over Budget"]
    K --> L["Show PENDING plan with cost breakdown and day-wise itinerary"]
    L --> M{"Confirm the plan?"}
    M -->|No| N["Cancel: previous confirmed plan is kept"]
    M -->|Yes| O["Save as CONFIRMED plan in data/trips.json"]
    O --> P{"Over budget?"}
    P -->|Yes| Q["TripOptimizer: more budget, fewer travellers, shorter trip, other destination, other preferences"]
    Q --> R["Rank alternatives and review one"]
    R --> L
    P -->|No| S["Generate PDF report"]
    O --> S
```

### 3.3 Plan Lifecycle (pending, confirmed, cancelled)

```mermaid
stateDiagram-v2
    [*] --> Pending: create plan or propose changes
    Pending --> Confirmed: user confirms and plan is saved
    Pending --> Discarded: user cancels or exits without confirming
    Confirmed --> Pending: modify plan or apply an alternative
    Confirmed --> PdfReport: generate PDF
    Discarded --> [*]
```

A pending plan never replaces the confirmed plan until the user confirms it, so cancelling or exiting always keeps the last confirmed plan.

### 3.4 Monthly Budget Manager Flow

```mermaid
flowchart TD
    A["Create budget: month, total amount, budget type"] --> B["Default categories are loaded with planned amount 0"]
    B --> C["Set planned amounts, add, rename or remove categories"]
    C --> D["Record, update or delete expenses"]
    D --> E["View summary: totals, remaining balance, savings and overspending"]
    E --> F{"Confirm the budget?"}
    F -->|No| D
    F -->|Yes| G["Budget marked as confirmed"]
    G -->|any later change removes confirmation| D
    G --> H["Create PDF report in reports folder"]
    H --> I["Save report reference in data/reports.json"]
```

### 3.5 Code Structure and Data Flow

```mermaid
flowchart LR
    U["ui: TripMenu and BudgetMenu"] --> S["services: planner, calculator, checker, optimizer, budget manager, report generators"]
    S --> M["models: Destination, TripPlan, Budget, Expense"]
    S --> V["utils: validators and calculations"]
    S --> DM["DataManager"]
    DM --> J[("JSON files in data and config")]
    S --> PG["PDFReportGenerator"]
    PG --> R[("PDF files in reports")]
```

## 4. Intelligent Recommendation and Optimization

Nothing is hard-coded. For an over-budget plan, `TripOptimizer` builds each alternative as a new request, **recalculates the full cost** with the same calculator, and keeps it only if `totalCost <= budget`.

| Alternative | How it is calculated |
|---|---|
| Increase budget | minimum budget = total cost; extra needed = total − budget |
| Reduce travellers | tries the group size downward from the current number and returns the largest group that fits (or "not even one traveller") |
| Reduce duration | tries fewer days, keeping the same gap between days and nights; returns the longest trip that fits (or "even 1 day is too expensive") |
| Change destination | prices every other destination with the same settings and keeps the affordable ones |
| Adjust preferences | tries every transport / accommodation / lower-category combination at the same destination |
| Compare alternatives | ranks all feasible plans with a score out of 100 |

**Ranking score (100 points):** destination kept / same type (25) + travellers kept (25) + days kept (25) + cheaper than the original plan (15) + budget left over (10). Ties are broken by the most money left.

## 5. Cost Calculation and Assumptions

> **All prices are rough ESTIMATES for planning, not guaranteed market prices.** They are stored in `data/destinations.json` and can be edited.

* Transportation = base price per person × departure-city % × transport-choice % × travellers.
  Base prices are quoted from Islamabad (100%). Other cities: Rawalpindi 100, Peshawar 90, Lahore 115, Faisalabad 125, Multan 150, Quetta 200, Karachi 220. If the departure city is the destination, a local-trip factor of 10% is used.
* Transport choice: Bus 90%, Private Car 130%, Flight 220% (flights only where available).
* Rooms required = ceiling(travellers ÷ room capacity).
* Accommodation = room price × accommodation-choice % × rooms × nights (Guest House 80%, Hotel 100%, Resort 140%).
* Food, activities and miscellaneous = price per person per **day** × travellers × days.
* Emergency allowance = **10%** of the subtotal, rounded up.
* Total = subtotal + emergency allowance; cost per person = total ÷ travellers (rounded up).
* Money is stored as whole PKR integers, so exact-budget and PKR 1 boundaries are always correct.
* Limits: 1–50 travellers, 1–30 days, nights from 0 up to the number of days.
* Nathiagali has no Premium category and no Resort, so some combinations are correctly rejected.

**Monthly budget definitions:** remaining balance = available amount − actual spending. Savings = unspent money (if positive) + money recorded in the savings categories (*Emergency Savings*, *Investments & Savings*). Savings % = savings ÷ available amount. A category is overspent when actual > planned (savings categories are never treated as overspent).

## 6. Folder Structure

```text
python-smart-life-planner/
|-- main.py                     # SmartLifePlanner class and main menu
|-- config/developer.json       # developer name, GitHub username, email
|-- models/                     # Destination, Expense, TripRequest/TripPlan, Budget classes
|-- services/                   # planner, calculator, checker, optimizer, budget manager, reports
|-- utils/                      # validators, calculations, constants, errors, data manager
|-- pdf/pdf_generator.py        # reportlab PDF creation
|-- ui/                         # console helpers and the two submenus
|-- data/                       # destinations.json, trips.json, budgets.json, reports.json
|-- reports/                    # generated PDFs (not committed)
|-- screenshots/                # images used in this README
|-- assets/banner.svg           # README banner
|-- docs/index.html             # live demo page (GitHub Pages)
|-- tests/                      # pytest files and shared fixtures (conftest.py)
|-- pytest.ini  requirements.txt  .gitignore  README.md
```

## 7. Python Concepts Used

| Concept | Where |
|---|---|
| Variables and data types | everywhere (int money, str, bool, float percentages) |
| Conditions and loops | menus, optimizer search loops, itinerary builder |
| Functions / reusable calculations | `utils/calculations.py`, `utils/validators.py` |
| String handling and formatting | f-strings, `formatPkr`, `strip/split/lower`, table printing |
| Lists, dictionaries, sets, tuples | destination data, category dictionaries, `SAVINGS_CATEGORIES` set, constant tuples |
| Comprehensions | list/dict comprehensions in validators, optimizer, budget summaries |
| File handling | `DataManager` (read, write, safe temp-file save) |
| Exception handling | custom errors in `utils/errors.py`, caught in the menus |
| OOP | classes, encapsulation (private attributes + properties), inheritance |
| `collections` module | see section 9 |
| Automated testing | `pytest` |

## 8. OOP Classes and Responsibilities

| Class | Responsibility |
|---|---|
| `Destination` | holds one destination's data and prices; validates JSON data |
| `TripRequest`, `TripPlan` | the user's trip request, and a request with its costs/status/itinerary |
| `TripCostCalculator` | all trip cost calculations |
| `TripFeasibilityChecker` | classifies a plan as within / exactly within / over budget |
| `TripOptimizer` | calculates and ranks alternatives |
| `TripPlanner` | creates, modifies, confirms and saves plans (pending vs. confirmed) |
| `Expense` | one validated expense record |
| `Budget` → `HomeKitchenBudget`, `PersonalFinanceBudget` | monthly budget logic (**inheritance**: children only set the type and default categories) |
| `MonthlyBudgetManager` | manages many budgets, saves them, logs recent activity |
| `ReportGenerator` → `TripReportGenerator`, `BudgetReportGenerator` | build report summaries (**inheritance**) |
| `PDFReportGenerator` | draws summaries as PDFs |
| `DataManager` | the only class that reads/writes files |
| `TripMenu`, `BudgetMenu` | terminal interaction for each module |
| `SmartLifePlanner` | builds everything and runs the main menu |

## 9. Collections Used

* `namedtuple` – `CostBreakdown`, `FeasibilityResult`, `AlternativePlan`, `DestinationOption`, `CategoryRow`: fixed, readable records with named fields.
* `Counter` – `Budget.calculateActualByCategory()` adds up spending per category (unused categories safely return 0).
* `defaultdict` – `Budget.groupExpensesByCategory()` groups expenses without checking if a key exists.
* `deque(maxlen=10)` – recent activity history in `TripPlanner` and `MonthlyBudgetManager`.

## 10. Installation and Running

```bash
git clone https://github.com/Syedamaheen05/python-smart-life-planner.git
cd python-smart-life-planner
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## 11. Developer Configuration

The developer details are stored in `config/developer.json` (only a public email is used; no passwords or keys are stored):

```json
{
  "developer_name": "Syyeda Maheen Bukhari",
  "github_username": "Syedamaheen05",
  "email": "maheenbukhari224@gmail.com"
}
```

These details appear in the footer of every PDF page and under *Developer Information* in the menu.

## 12. PDF Reports

* Trip: **Pakistan Trip Planner → Plan a new trip → confirm**, then **Generate PDF report**.
* Budget: **Monthly Budget Manager → Confirm budget and generate PDF report**.
* PDFs are saved in `reports/` with a unique name (`trip_report_<ID>.pdf`, `budget_report_<ID>.pdf`); an existing file is never overwritten. Each report has a unique report ID, PKR tables, page numbers and the developer footer.
* A PDF is **not** created before confirmation, and creation fails with a clear message if the developer details are missing or invalid.

## 13. Testing with Pytest

```bash
pytest -v            # run everything
pytest tests/test_trip_optimizer.py -v   # one file
```

| Test file | What it checks |
|---|---|
| `test_validators.py` | empty, alphabetic, negative, zero and out-of-range inputs; menu choices; emails; developer config |
| `test_trip_calculator.py` | transport, rooms (ceiling), accommodation, food, emergency allowance, zero nights, invalid cost data |
| `test_feasibility_checker.py` | exact budget, PKR 1 below / above, emergency allowance pushing a trip over budget |
| `test_trip_optimizer.py` | minimum budget, maximum travellers, feasible duration, destination comparison, no-match cases, every recommendation really fits |
| `test_trip_planner.py` | validation, plans, repeated and multi-field changes, cancel vs. confirm, saving, corrupted saved data |
| `test_budget_manager.py` | budgets, categories, expenses, duplicates, totals, savings, overspending, save/load |
| `test_data_manager.py` | missing/empty/corrupted JSON, saving, missing folders, destination and developer files |
| `test_pdf_generator.py` | report summaries, PDF amounts match calculations, footer on every page, confirmation rule, unique filenames |

Tests use `@pytest.mark.parametrize`, fixtures (`tests/conftest.py`) and `tmp_path`, so real user data is never modified.

**Test results** (`pytest -v`, output shortened; all 339 tests pass):

```text
============================= test session starts =============================
platform win32 -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0
cachedir: .pytest_cache
rootdir: python-smart-life-planner
configfile: pytest.ini
testpaths: tests
collected 339 items

tests/test_budget_manager.py::testCreateValidBudgetForBothTypes PASSED                  [  0%]
tests/test_budget_manager.py::testInvalidMonthlyAmountIsRejected[0] PASSED              [  0%]
tests/test_budget_manager.py::testInvalidMonthlyAmountIsRejected[-5000] PASSED          [  0%]
tests/test_budget_manager.py::testInvalidMonthlyAmountIsRejected[abc] PASSED            [  1%]
tests/test_budget_manager.py::testInvalidMonthlyAmountIsRejected[] PASSED               [  1%]
tests/test_budget_manager.py::testInvalidMonthlyAmountIsRejected[1.5] PASSED            [  1%]
... (329 more PASSED lines omitted) ...
tests/test_validators.py::testMissingDeveloperFieldIsRejected[github_username] PASSED   [ 99%]
tests/test_validators.py::testMissingDeveloperFieldIsRejected[email] PASSED             [ 99%]
tests/test_validators.py::testInvalidDeveloperEmailIsRejected PASSED                    [ 99%]
tests/test_validators.py::testDeveloperConfigMustBeDictionary PASSED                    [100%]

============================= 339 passed in 8.28s =============================
```

## 14. Sample Output and Screenshots

### 14.1 Pakistan Trip Planner (terminal)

The user asks the app to recommend a Lakes & Nature destination. Every destination is over budget, so the app explains what would make the cheapest one (Swat) affordable. The plan is then confirmed and saved.

```text
============================================================
  SMART LIFE PLANNER
============================================================

============================================================
  Main Menu
============================================================
  1. Pakistan Trip Planner
  2. Monthly Budget Manager
  3. View Previous Reports
  4. Developer Information
  5. Exit
Choose an option: 1

============================================================
  Pakistan Trip Planner
============================================================
  (All costs are ESTIMATES, not guaranteed market prices.)
  1. Plan a new trip
  2. View current plan
  3. Modify current plan
  4. Alternatives and optimization
  5. View day-wise itinerary
  6. Browse destinations
  7. Generate PDF report
  8. Back to main menu
Choose an option: 1

============================================================
  Plan a New Trip
============================================================
Available budget (PKR): 30000
Number of travellers: 2
Departure city:
  1. Islamabad
  2. Rawalpindi
  3. Lahore
  4. Peshawar
  5. Faisalabad
  6. Multan
  7. Quetta
  8. Karachi
Choose an option: 2
Number of days: 3
Number of nights (0 to 3): 2
  1. I know my destination
  2. Recommend destinations for me
Choose an option: 2
Destination type:
  1. Mountains
  2. Historical Places
  3. Lakes & Nature
  4. Any
Choose an option: 3
Travel category:
  1. Budget
  2. Standard
  3. Premium
Choose an option: 1
Transport:
  1. Bus
  2. Private Car
  3. Flight
Choose an option: 2
Accommodation:
  1. Guest House
  2. Hotel
  3. Resort
Choose an option: 2
# | Destination | Total cost | Budget left | Status
--+-------------+------------+-------------+------------
1 | Swat        | PKR 56,210 | -PKR 26,210 | Over Budget
2 | Kalam       | PKR 62,810 | -PKR 32,810 | Over Budget
3 | Naran       | PKR 64,240 | -PKR 34,240 | Over Budget

  No destination is affordable with these settings.
  The cheapest option is Swat. To afford it you could:
   - raise the budget to PKR 56,210 (extra PKR 26,210), or
   - shorten the trip to 1 day(s) and 0 night(s), or
   - choose the Budget category with Bus transport and a Guest House.
Pick a destination number (0 to go back): 1

Destination      : Swat (from Rawalpindi)
Travellers       : 2   Days: 3   Nights: 2
Transportation   : PKR 14,300
Accommodation    : PKR 14,000 (1 room(s))
Food             : PKR 13,200
Activities       : PKR 6,000
Miscellaneous    : PKR 3,600
Emergency        : PKR 5,110
TOTAL            : PKR 56,210
Cost per person  : PKR 28,105
Budget           : PKR 30,000
Status           : Over Budget (-PKR 26,210)
  Plan ID: TRIP-20261127-2EB2EC
Confirm and save this plan? (y/n): y

  Plan TRIP-20261127-2EB2EC confirmed and saved.
```

### 14.2 Monthly Budget Manager (terminal)

A Home & Kitchen budget is created, planned amounts are set, the summary is viewed, and the budget is confirmed to create the PDF report.

```text
============================================================
  Monthly Budget Manager
============================================================
  1. Create a new monthly budget
  2. Select an existing budget
  3. Manage categories and planned amounts
  4. Record an expense
  5. Update an expense
  6. Delete an expense
  7. View expenses
  8. View summary (totals, savings, overspending)
  9. Confirm budget and generate PDF report
  10. Back to main menu
Choose an option: 1

============================================================
  Create Monthly Budget
============================================================
Budget month (YYYY-MM): 2026-11
Total monthly available amount (PKR): 60000
Budget type:
  1. Home & Kitchen
  2. Personal Finance
Choose an option: 1

  Budget created: 2026-11|Home & Kitchen
Set planned amounts for the default categories now? (y/n): y
  Planned amount for Grocery (Enter to skip): 20000
  Planned amount for Electricity (Enter to skip): 10000
  Planned amount for Gas (Enter to skip): 5000
  Planned amount for Water (Enter to skip): 2000
  Planned amount for Internet (Enter to skip): 2000
  Planned amount for Rent (Enter to skip):
  Planned amount for Kitchen Supplies (Enter to skip):
  Planned amount for Medical Expenses (Enter to skip): 3000
  Planned amount for Transportation (Enter to skip): 5000
  Planned amount for Emergency Savings (Enter to skip): 5000
  Planned amount for Other Expenses (Enter to skip):

Choose an option: 8

============================================================
  Summary - Home & Kitchen (2026-11)
============================================================
Category          | Planned    | Actual | Difference | Status
------------------+------------+--------+------------+-------
Grocery           | PKR 20,000 | PKR 0  | PKR 20,000 | OK
Electricity       | PKR 10,000 | PKR 0  | PKR 10,000 | OK
Gas               | PKR 5,000  | PKR 0  | PKR 5,000  | OK
Water             | PKR 2,000  | PKR 0  | PKR 2,000  | OK
Internet          | PKR 2,000  | PKR 0  | PKR 2,000  | OK
Rent              | PKR 0      | PKR 0  | PKR 0      | OK
Kitchen Supplies  | PKR 0      | PKR 0  | PKR 0      | OK
Medical Expenses  | PKR 3,000  | PKR 0  | PKR 3,000  | OK
Transportation    | PKR 5,000  | PKR 0  | PKR 5,000  | OK
Emergency Savings | PKR 5,000  | PKR 0  | PKR 5,000  | OK
Other Expenses    | PKR 0      | PKR 0  | PKR 0      | OK

  Available amount : PKR 60,000
  Total planned    : PKR 52,000
  Total actual     : PKR 0
  Remaining balance: PKR 60,000
  Unallocated      : PKR 8,000
  Savings          : PKR 60,000 (100.0%)

Choose an option: 9
Confirm this budget and create the PDF report? (y/n): y

  PDF report created: reports\budget_report_BUD-20261127-D72902.pdf
```

### 14.3 Developer Information

The developer details come from `config/developer.json` and are shown in the main menu (option 4).

![Developer Information screen](screenshots/developer-info.jpg)

### 14.4 PDF Reports

**Pakistan Trip Plan (2 pages, developer footer and page number on each page):**

![Trip PDF report](screenshots/trip-pdf.jpg)

**Monthly Financial Report:**

![Monthly budget PDF report](screenshots/budget-pdf.jpg)

## 15. Data Persistence

`DataManager` saves destinations, confirmed trips, budgets, report references and reads the developer config. Files are written to a temporary file first and then swapped in, so a crash cannot leave half-written data. Missing or empty files start as empty records; corrupted files are replaced by empty data in memory, a warning is shown, and a `.corrupt` backup copy is kept.

## 16. Author

**Syyeda Maheen Bukhari**

* GitHub: [@Syedamaheen05](https://github.com/Syedamaheen05)
* Email: maheenbukhari224@gmail.com
* Live demo: https://syedamaheen05.github.io/python-smart-life-planner/

If this project helped you, please ⭐ [star the repository](https://syedamaheen05.github.io/python-smart-life-planner/).
