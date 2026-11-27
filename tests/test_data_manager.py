"""Tests for utils/data_manager.py. Everything is written inside tmp_path."""

import json
import os

import pytest

from utils.data_manager import DataManager
from utils.errors import DataFileError


def writeText(filePath, text):
    os.makedirs(os.path.dirname(filePath), exist_ok=True)
    with open(filePath, "w", encoding="utf-8") as fileHandle:
        fileHandle.write(text)


def testMissingFileReturnsDefault(dataManager, tmp_path):
    assert dataManager.loadJson(str(tmp_path / "missing.json"), {"x": 1}) == {"x": 1}
    assert dataManager.warnings == []


def testEmptyFileReturnsDefaultWithWarning(dataManager, tmp_path):
    filePath = str(tmp_path / "empty.json")
    writeText(filePath, "   \n")
    assert dataManager.loadJson(filePath, []) == []
    assert any("empty" in warning for warning in dataManager.warnings)


def testCorruptedJsonReturnsDefaultAndKeepsBackup(dataManager, tmp_path):
    filePath = str(tmp_path / "broken.json")
    writeText(filePath, "{ not valid json")
    assert dataManager.loadJson(filePath, {"safe": True}) == {"safe": True}
    assert any("corrupted" in warning for warning in dataManager.warnings)
    assert os.path.exists(filePath + ".corrupt")


def testSaveAndLoadRoundTrip(dataManager, tmp_path):
    filePath = str(tmp_path / "round.json")
    dataManager.saveJson(filePath, {"name": "Murree", "values": [1, 2, 3]})
    assert dataManager.loadJson(filePath, None) == {"name": "Murree", "values": [1, 2, 3]}


def testSaveCreatesMissingFolders(dataManager, tmp_path):
    filePath = str(tmp_path / "a" / "b" / "file.json")
    dataManager.saveJson(filePath, {"ok": True})
    assert os.path.exists(filePath)


def testSaveLeavesNoTemporaryFile(dataManager, tmp_path):
    filePath = str(tmp_path / "clean.json")
    dataManager.saveJson(filePath, {"ok": True})
    assert not os.path.exists(filePath + ".tmp")


def testSavingUnserialisableDataRaisesDataFileError(dataManager, tmp_path):
    with pytest.raises(DataFileError):
        dataManager.saveJson(str(tmp_path / "bad.json"), {"value": object()})


def testEnsureDirectoryCreatesReportsFolder(dataManager):
    assert not os.path.exists(dataManager.reportsDirectory)
    dataManager.ensureDirectory(dataManager.reportsDirectory)
    assert os.path.isdir(dataManager.reportsDirectory)


def testEmptyStartReturnsEmptyRecords(dataManager):
    assert dataManager.loadDestinations() == []
    assert dataManager.loadTrips() == []
    assert dataManager.loadBudgets() == []
    assert dataManager.loadReportReferences() == []


@pytest.mark.parametrize("fileName, loaderName", [
    ("trips.json", "loadTrips"), ("budgets.json", "loadBudgets"),
    ("reports.json", "loadReportReferences"),
])
def testWrongJsonShapeReturnsEmptyList(dataManager, fileName, loaderName):
    writeText(os.path.join(dataManager.dataDirectory, fileName), json.dumps(["not", "an", "object"]))
    assert getattr(dataManager, loaderName)() == []


def testTripsAndBudgetsSaveAndLoad(dataManager):
    dataManager.saveTrips([{"planId": "T1"}])
    dataManager.saveBudgets([{"month": "2026-03"}])
    assert dataManager.loadTrips() == [{"planId": "T1"}]
    assert dataManager.loadBudgets() == [{"month": "2026-03"}]


def testReportReferencesAreAppended(dataManager):
    dataManager.addReportReference({"reportId": "R1"})
    dataManager.addReportReference({"reportId": "R2"})
    assert [item["reportId"] for item in dataManager.loadReportReferences()] == ["R1", "R2"]


def testInvalidDestinationsAreSkippedWithWarning(dataManager, testDestination):
    goodEntry = testDestination.toDict()
    badEntry = {**testDestination.toDict(), "name": "Broken", "costs": {}}
    dataManager.saveJson(os.path.join(dataManager.dataDirectory, "destinations.json"),
                         {"destinations": [goodEntry, badEntry, "not a dict"]})
    loaded = dataManager.loadDestinations()
    assert [item.name for item in loaded] == ["Testville"]
    assert len(dataManager.warnings) == 2


def testRealDestinationFileIsValid():
    projectFolder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    realManager = DataManager(os.path.join(projectFolder, "data"))
    names = {item.name for item in realManager.loadDestinations()}
    required = {"Murree", "Nathiagali", "Swat", "Kalam", "Hunza", "Skardu", "Naran", "Lahore", "Islamabad"}
    assert required <= names
    assert realManager.warnings == []


# ---------- Developer configuration ----------
def testValidDeveloperConfigIsLoaded(dataManager, developerConfig):
    dataManager.saveJson(os.path.join(dataManager.configDirectory, "developer.json"), developerConfig)
    assert dataManager.loadDeveloperConfig()["email"] == "test.dev@example.com"


def testMissingDeveloperFileRaisesClearError(dataManager):
    with pytest.raises(DataFileError, match="missing"):
        dataManager.loadDeveloperConfig()


def testEmptyDeveloperFileRaisesError(dataManager):
    writeText(os.path.join(dataManager.configDirectory, "developer.json"), "")
    with pytest.raises(DataFileError):
        dataManager.loadDeveloperConfig()


def testCorruptedDeveloperFileRaisesError(dataManager):
    writeText(os.path.join(dataManager.configDirectory, "developer.json"), "{oops")
    with pytest.raises(DataFileError):
        dataManager.loadDeveloperConfig()


@pytest.mark.parametrize("brokenChange", [{"email": "bad-email"}, {"email": ""}, {"github_username": ""},
                                          {"developer_name": "  "}])
def testInvalidDeveloperValuesRaiseError(dataManager, developerConfig, brokenChange):
    developerConfig.update(brokenChange)
    dataManager.saveJson(os.path.join(dataManager.configDirectory, "developer.json"), developerConfig)
    with pytest.raises(DataFileError):
        dataManager.loadDeveloperConfig()
