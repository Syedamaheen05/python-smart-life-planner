"""DataManager: the only class that reads and writes files.

Keeping file handling here means the rest of the program never touches the
disk directly, so storage stays separate from application logic.
"""

import json
import os
import shutil

from models.destination import Destination
from utils.errors import DataFileError, DestinationDataError, ValidationError
from utils.validators import validateDeveloperConfig


class DataManager:
    """Loads and saves JSON files for destinations, trips, budgets, reports and config."""

    def __init__(self, dataDirectory="data", configDirectory="config", reportsDirectory="reports"):
        self.dataDirectory = dataDirectory
        self.configDirectory = configDirectory
        self.reportsDirectory = reportsDirectory
        self.warnings = []   # messages about problems found while loading

    # ---------- Generic JSON helpers ----------
    def ensureDirectory(self, directoryPath):
        """Create a folder (and parents) if it does not exist yet."""
        try:
            os.makedirs(directoryPath, exist_ok=True)
        except OSError as error:
            raise DataFileError(f"Cannot create folder '{directoryPath}': {error}")

    def loadJson(self, filePath, defaultValue):
        """Read a JSON file. Missing, empty or corrupted files return the default."""
        if not os.path.exists(filePath):
            return defaultValue
        try:
            with open(filePath, "r", encoding="utf-8") as fileHandle:
                fileText = fileHandle.read()
            if fileText.strip() == "":
                self.warnings.append(f"{filePath} is empty; starting with empty data.")
                return defaultValue
            return json.loads(fileText)
        except json.JSONDecodeError:
            self.warnings.append(f"{filePath} is corrupted; starting with empty data.")
            self._backupCorruptedFile(filePath)
            return defaultValue
        except OSError as error:
            raise DataFileError(f"Cannot read '{filePath}': {error}")

    def _backupCorruptedFile(self, filePath):
        """Keep a copy of a corrupted file so the user's data is not lost."""
        try:
            shutil.copyfile(filePath, filePath + ".corrupt")
        except OSError:
            pass   # a failed backup should never crash the program

    def saveJson(self, filePath, data):
        """Write JSON safely: write a temp file first, then replace the real one."""
        self.ensureDirectory(os.path.dirname(filePath) or ".")
        temporaryPath = filePath + ".tmp"
        try:
            with open(temporaryPath, "w", encoding="utf-8") as fileHandle:
                json.dump(data, fileHandle, indent=2)
            os.replace(temporaryPath, filePath)
        except (OSError, TypeError) as error:
            raise DataFileError(f"Cannot save '{filePath}': {error}")

    def _path(self, directory, fileName):
        return os.path.join(directory, fileName)

    # ---------- Destinations ----------
    def loadDestinations(self):
        """Return a list of valid Destination objects; bad entries are skipped."""
        content = self.loadJson(self._path(self.dataDirectory, "destinations.json"), {})
        entries = content.get("destinations", []) if isinstance(content, dict) else []
        destinations = []
        for entry in entries:
            try:
                destinations.append(Destination.fromDict(entry))
            except DestinationDataError as error:
                self.warnings.append(f"Skipped a destination: {error}")
        return destinations

    # ---------- Trips ----------
    def loadTrips(self):
        content = self.loadJson(self._path(self.dataDirectory, "trips.json"), {})
        trips = content.get("confirmedTrips", []) if isinstance(content, dict) else []
        return trips if isinstance(trips, list) else []

    def saveTrips(self, tripDictionaries):
        self.saveJson(self._path(self.dataDirectory, "trips.json"),
                      {"confirmedTrips": tripDictionaries})

    # ---------- Budgets ----------
    def loadBudgets(self):
        content = self.loadJson(self._path(self.dataDirectory, "budgets.json"), {})
        budgets = content.get("budgets", []) if isinstance(content, dict) else []
        return budgets if isinstance(budgets, list) else []

    def saveBudgets(self, budgetDictionaries):
        self.saveJson(self._path(self.dataDirectory, "budgets.json"),
                      {"budgets": budgetDictionaries})

    # ---------- Report references ----------
    def loadReportReferences(self):
        content = self.loadJson(self._path(self.dataDirectory, "reports.json"), {})
        references = content.get("reports", []) if isinstance(content, dict) else []
        return references if isinstance(references, list) else []

    def addReportReference(self, reference):
        """Append one report record (ID, type, date, file path) to reports.json."""
        references = self.loadReportReferences()
        references.append(reference)
        self.saveJson(self._path(self.dataDirectory, "reports.json"), {"reports": references})

    # ---------- Developer configuration ----------
    def loadDeveloperConfig(self):
        """Return the validated developer info or raise a clear error."""
        configPath = self._path(self.configDirectory, "developer.json")
        if not os.path.exists(configPath):
            raise DataFileError(f"Developer file '{configPath}' is missing.")
        content = self.loadJson(configPath, None)
        if content is None:
            raise DataFileError(f"Developer file '{configPath}' is empty or corrupted.")
        try:
            return validateDeveloperConfig(content)
        except ValidationError as error:
            raise DataFileError(str(error))
