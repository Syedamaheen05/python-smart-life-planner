"""PDFReportGenerator: draws trip and budget summaries as professional PDFs (reportlab)."""

import os
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from utils.calculations import formatPkr
from utils.errors import PDFGenerationError, ValidationError
from utils.validators import validateDeveloperConfig

# Colours used throughout the report
DARK_GREEN = colors.HexColor("#01411C")
LIGHT_GREEN = colors.HexColor("#E6F2EA")
GREY_LINE = colors.HexColor("#B8C4BC")
RED_TEXT = colors.HexColor("#B00020")

TRIP_KEYS = ("reportId", "reportDate", "destination", "departureCity", "travellers",
             "days", "nights", "breakdown", "budget", "difference",
             "feasibilityStatus", "itinerary")
BUDGET_KEYS = ("reportId", "reportDate", "month", "budgetType", "totalAmount", "rows",
               "totalPlanned", "totalActual", "remainingBalance", "unallocated",
               "savings", "savingsPercent", "overspentCategories")


class PDFReportGenerator:
    """Creates PDF files inside the reports folder with a developer footer on every page."""

    def __init__(self, developerConfig, reportsDirectory="reports", compressPages=True):
        try:
            self.developerConfig = validateDeveloperConfig(developerConfig)
        except ValidationError as error:
            raise PDFGenerationError(f"Developer information problem: {error}")
        self.reportsDirectory = reportsDirectory
        self.compressPages = compressPages
        self.styles = self._buildStyles()

    # ---------- Styles ----------
    def _buildStyles(self):
        baseStyles = getSampleStyleSheet()
        return {
            "title": ParagraphStyle("ReportTitle", parent=baseStyles["Title"],
                                    textColor=DARK_GREEN, fontSize=24, spaceAfter=2),
            "subtitle": ParagraphStyle("ReportSubtitle", parent=baseStyles["Heading2"],
                                       alignment=1, textColor=colors.HexColor("#333333")),
            "heading": ParagraphStyle("SectionHeading", parent=baseStyles["Heading2"],
                                      textColor=DARK_GREEN, spaceBefore=12, spaceAfter=6),
            "body": baseStyles["BodyText"],
            "note": ParagraphStyle("Note", parent=baseStyles["BodyText"],
                                   fontSize=8, textColor=colors.HexColor("#555555")),
            "warning": ParagraphStyle("Warning", parent=baseStyles["BodyText"],
                                      textColor=RED_TEXT),
        }

    # ---------- Helpers ----------
    def getUniqueFilePath(self, baseName):
        """Return a path that does not exist yet (adds _1, _2 ... when needed)."""
        try:
            os.makedirs(self.reportsDirectory, exist_ok=True)
        except OSError as error:
            raise PDFGenerationError(f"Cannot create reports folder: {error}")
        candidatePath = os.path.join(self.reportsDirectory, f"{baseName}.pdf")
        copyNumber = 1
        while os.path.exists(candidatePath):
            candidatePath = os.path.join(self.reportsDirectory, f"{baseName}_{copyNumber}.pdf")
            copyNumber += 1
        return candidatePath

    def _checkSummary(self, summary, requiredKeys, isConfirmed):
        """Refuse to build a PDF for unconfirmed or incomplete data."""
        if not isConfirmed:
            raise PDFGenerationError("The report can only be generated after confirmation.")
        if not isinstance(summary, dict):
            raise PDFGenerationError("Invalid report data.")
        missingKeys = [key for key in requiredKeys if key not in summary]
        if missingKeys:
            raise PDFGenerationError("Report data is missing: " + ", ".join(missingKeys))

    def _drawFooter(self, canvas, document):
        """Runs for EVERY page: draws the developer details and page number."""
        canvas.saveState()
        pageWidth = A4[0]
        canvas.setStrokeColor(GREY_LINE)
        canvas.line(2 * cm, 1.9 * cm, pageWidth - 2 * cm, 1.9 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#444444"))
        footerText = (f"Developer: {self.developerConfig['developer_name']} | "
                      f"GitHub: {self.developerConfig['github_username']} | "
                      f"Email: {self.developerConfig['email']}")
        canvas.drawString(2 * cm, 1.4 * cm, footerText)
        canvas.drawRightString(pageWidth - 2 * cm, 1.4 * cm, f"Page {document.page}")
        canvas.restoreState()

    def _makeTable(self, rows, columnWidths, hasHeader=True, rightAlignFrom=1):
        """Build a styled table; text goes in Paragraphs so long values wrap."""
        cellStyle = self.styles["body"]
        tableRows = [[Paragraph(escape(str(cell)), cellStyle) for cell in row] for row in rows]
        table = Table(tableRows, colWidths=columnWidths, repeatRows=1 if hasHeader else 0)
        commands = [
            ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1 if hasHeader else 0), (-1, -1), [colors.white, LIGHT_GREEN]),
        ]
        if hasHeader:
            commands.append(("BACKGROUND", (0, 0), (-1, 0), DARK_GREEN))
            # Header text must be white, so rebuild the header cells with a white style
            whiteStyle = ParagraphStyle("HeaderCell", parent=cellStyle, textColor=colors.white)
            tableRows[0] = [Paragraph(f"<b>{escape(str(cell))}</b>", whiteStyle) for cell in rows[0]]
            table = Table(tableRows, colWidths=columnWidths, repeatRows=1)
        table.setStyle(TableStyle(commands))
        return table

    def _buildDocument(self, filePath, story, title):
        """Write the story to a PDF file with the footer on every page."""
        try:
            document = SimpleDocTemplate(
                filePath, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                topMargin=1.8 * cm, bottomMargin=2.6 * cm, title=title,
                author=self.developerConfig["developer_name"],
                pageCompression=1 if self.compressPages else 0)
            document.build(story, onFirstPage=self._drawFooter, onLaterPages=self._drawFooter)
        except (OSError, ValueError, TypeError, KeyError) as error:
            raise PDFGenerationError(f"Could not create the PDF: {error}")
        return filePath

    def _headerBlock(self, reportTitle):
        return [
            Paragraph("Smart Life Planner", self.styles["title"]),
            Paragraph(escape(reportTitle), self.styles["subtitle"]),
            Spacer(1, 8),
        ]

    # ---------- Trip report ----------
    def generateTripReport(self, summary, isConfirmed):
        """Create the Pakistan Trip Plan PDF and return its file path."""
        self._checkSummary(summary, TRIP_KEYS, isConfirmed)
        costs = summary["breakdown"]
        story = self._headerBlock("Pakistan Trip Plan")

        story.append(self._makeTable([
            ["Report ID", summary["reportId"]],
            ["Generated on", summary["reportDate"]],
            ["Destination", summary["destination"]],
            ["Departure city", summary["departureCity"]],
            ["Travellers", summary["travellers"]],
            ["Days / Nights", f"{summary['days']} days / {summary['nights']} nights"],
            ["Travel category", summary.get("travelCategory", "-")],
            ["Transportation preference", summary.get("transportPreference", "-")],
            ["Accommodation preference", summary.get("accommodationPreference", "-")],
        ], [6 * cm, 11 * cm], hasHeader=False))

        story.append(Paragraph("Cost Breakdown", self.styles["heading"]))
        story.append(self._makeTable([
            ["Item", "Amount"],
            ["Transportation", formatPkr(costs["transportation"])],
            [f"Accommodation ({costs['roomsRequired']} room(s))", formatPkr(costs["accommodation"])],
            ["Food", formatPkr(costs["food"])],
            ["Activities", formatPkr(costs["activities"])],
            ["Miscellaneous", formatPkr(costs["miscellaneous"])],
            ["Subtotal", formatPkr(costs["subtotal"])],
            ["Emergency allowance", formatPkr(costs["emergencyAllowance"])],
            ["Total estimated cost", formatPkr(costs["totalCost"])],
            ["Cost per person", formatPkr(costs["costPerPerson"])],
        ], [11 * cm, 6 * cm]))

        story.append(Paragraph("Budget Status", self.styles["heading"]))
        isShort = summary["difference"] < 0
        balanceLabel = "Shortage" if isShort else "Remaining balance"
        story.append(self._makeTable([
            ["Available budget", formatPkr(summary["budget"])],
            [balanceLabel, formatPkr(abs(summary["difference"]))],
            ["Feasibility status", summary["feasibilityStatus"]],
        ], [6 * cm, 11 * cm], hasHeader=False))

        story.append(Paragraph("Day-wise Itinerary", self.styles["heading"]))
        for dayEntry in summary["itinerary"]:
            dayStory = [Paragraph(
                f"<b>Day {dayEntry['day']}: {escape(dayEntry['title'])}</b>", self.styles["body"])]
            for itemText in dayEntry["items"]:
                dayStory.append(Paragraph(f"- {escape(itemText)}", self.styles["body"]))
            dayStory.append(Spacer(1, 4))
            story.append(KeepTogether(dayStory))

        story.append(Spacer(1, 8))
        story.append(Paragraph(
            "Note: all costs are estimates for planning only, not guaranteed market prices.",
            self.styles["note"]))

        filePath = self.getUniqueFilePath(f"trip_report_{summary['reportId']}")
        return self._buildDocument(filePath, story, "Pakistan Trip Plan")

    # ---------- Budget report ----------
    def generateBudgetReport(self, summary, isConfirmed):
        """Create the Monthly Financial Report PDF and return its file path."""
        self._checkSummary(summary, BUDGET_KEYS, isConfirmed)
        story = self._headerBlock("Monthly Financial Report")

        story.append(self._makeTable([
            ["Report ID", summary["reportId"]],
            ["Report date", summary["reportDate"]],
            ["Budget month", summary["month"]],
            ["Budget type", summary["budgetType"]],
            ["Total available amount", formatPkr(summary["totalAmount"])],
        ], [6 * cm, 11 * cm], hasHeader=False))

        story.append(Paragraph("Category-wise Planned vs Actual", self.styles["heading"]))
        tableRows = [["Category", "Planned", "Actual", "Difference"]]
        for row in summary["rows"]:
            tableRows.append([row["category"], formatPkr(row["planned"]),
                              formatPkr(row["actual"]), formatPkr(row["difference"])])
        tableRows.append(["TOTAL", formatPkr(summary["totalPlanned"]),
                          formatPkr(summary["totalActual"]),
                          formatPkr(summary["totalPlanned"] - summary["totalActual"])])
        story.append(self._makeTable(tableRows, [6 * cm, 3.7 * cm, 3.7 * cm, 3.6 * cm]))

        story.append(Paragraph("Financial Summary", self.styles["heading"]))
        story.append(self._makeTable([
            ["Total planned expenses", formatPkr(summary["totalPlanned"])],
            ["Total actual expenses", formatPkr(summary["totalActual"])],
            ["Remaining balance", formatPkr(summary["remainingBalance"])],
            ["Savings", f"{formatPkr(summary['savings'])} ({summary['savingsPercent']}%)"],
            ["Unallocated amount", formatPkr(summary["unallocated"])],
        ], [8 * cm, 9 * cm], hasHeader=False))

        story.append(Paragraph("Overspending", self.styles["heading"]))
        if summary["overspentCategories"]:
            overspendRows = [["Category", "Planned", "Actual", "Excess"]]
            for item in summary["overspentCategories"]:
                overspendRows.append([item["category"], formatPkr(item["planned"]),
                                      formatPkr(item["actual"]), formatPkr(item["excess"])])
            story.append(self._makeTable(overspendRows, [6 * cm, 3.7 * cm, 3.7 * cm, 3.6 * cm]))
        else:
            story.append(Paragraph("No category is overspent.", self.styles["body"]))
        if summary.get("overallOverspent"):
            story.append(Paragraph("Warning: total spending is higher than the monthly amount.",
                                   self.styles["warning"]))

        filePath = self.getUniqueFilePath(f"budget_report_{summary['reportId']}")
        return self._buildDocument(filePath, story, "Monthly Financial Report")
