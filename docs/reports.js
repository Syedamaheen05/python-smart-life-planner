"use strict";

function tripReport(plan) {
  const { request } = plan;
  return [
    { heading: "Trip details", headers: ["Detail", "Value"], rows: [
      ["Destination", request.destination], ["Departure city", request.city],
      ["Travellers", request.travellers], ["Duration", `${request.days} days / ${request.nights} nights`],
      ["Travel category", request.category], ["Transportation", request.transport],
      ["Accommodation", request.accommodation]
    ] },
    { heading: "Cost breakdown", headers: ["Expense", "Amount"], rows: [
      ...plan.items.map(([label, amount]) => [label, fmt(amount)]),
      ["Total estimated cost", fmt(plan.total)], ["Cost per person", fmt(plan.perPerson)]
    ] },
    { heading: "Budget status", headers: ["Detail", "Value"], rows: [
      ["Available budget", fmt(request.budget)],
      [plan.balance < 0 ? "Shortage" : "Remaining balance", fmt(Math.abs(plan.balance))],
      ["Feasibility", plan.status]
    ] },
    { heading: "Day-wise itinerary", blocks: tripItinerary(plan) },
    { heading: "Cost assumptions", blocks: [{ items: ["All prices are planning estimates."] }] }
  ];
}

function budgetReport(budget) {
  const summary = budgetSummary(budget);
  return [
    { heading: "Budget details", headers: ["Detail", "Value"], rows: [
      ["Budget month", budget.month], ["Budget type", budget.type], ["Available amount", fmt(budget.amount)]
    ] },
    { heading: "Planned and actual expenses", headers: ["Category", "Planned", "Actual", "Difference"], rows: [
      ...summary.rows.map(row => [row.name, fmt(row.planned), fmt(row.actual), fmt(row.difference)]),
      ["TOTAL", fmt(summary.planned), fmt(summary.actual), fmt(summary.planned - summary.actual)]
    ] },
    { heading: "Financial summary", headers: ["Detail", "Value"], rows: [
      ["Total planned expenses", fmt(summary.planned)], ["Total actual expenses", fmt(summary.actual)],
      ["Remaining balance", fmt(summary.remaining)], ["Savings", fmt(summary.saved) + ` (${summary.percent}%)`],
      ["Unallocated amount", fmt(summary.unallocated)],
      ["Overall overspending", fmt(Math.max(0, -summary.remaining))],
      ["Planned amount over budget", fmt(Math.max(0, -summary.unallocated))]
    ] },
    { heading: "Overspending categories", headers: ["Category", "Amount over plan"],
      rows: summary.overspent.length ? summary.overspent.map(row => [row.name, fmt(-row.difference)])
        : [["None", fmt(0)]] }
  ];
}

async function generateReport(button, title, subject, sections, notify) {
  const id = uniqueId(title === "Pakistan Trip Plan" ? "TRIP" : "BUDGET");
  const date = today();
  const filename = `${id.toLowerCase()}-${date}.pdf`;
  const entry = { id, date, filename, subject, title, sections };
  button.disabled = true;
  try {
    await downloadPdf(entry);
    commit("reports", [entry, ...state.reports]);
    renderHistory();
    notify("PDF generated. Check your browser downloads.");
  } catch (error) {
    notify(`Could not generate the PDF. ${error.message}`);
  } finally {
    button.disabled = false;
  }
}

$("trip-pdf").onclick = () => {
  const saved = activeTrip();
  if (!saved) return;
  const plan = saved.plan ?? priceTrip(saved.request);
  generateReport($("trip-pdf"), "Pakistan Trip Plan", saved.request.destination, tripReport(plan),
    message => { $("trip-status").textContent = message; });
};

function renderHistory() {
  $("history").innerHTML = `<article class="card"><h2>Previous reports</h2>
    ${state.reports.length ? table(["Report", "For", "Generated", "Report ID", "PDF"],
      state.reports.map((entry, index) => [esc(entry.title), esc(entry.subject), esc(entry.date), esc(entry.id),
        `<button class="ghost" data-report="${index}">Download again</button>`]))
      : "<p>Confirmed trips and budgets appear here after you generate their PDFs.</p>"}
    <p class="status" role="status" id="history-status"></p></article>`;
}

$("history").onclick = async event => {
  const button = event.target.closest("[data-report]");
  if (!button) return;
  button.disabled = true;
  try {
    await downloadPdf(state.reports[button.dataset.report]);
    $("history-status").textContent = "PDF generated again.";
  } catch (error) {
    $("history-status").textContent = `Could not generate the PDF. ${error.message}`;
  } finally {
    button.disabled = false;
  }
};
renderHistory();

for (const button of document.querySelectorAll("[data-panel]")) {
  button.onclick = () => {
    for (const item of document.querySelectorAll("[data-panel]")) {
      const selected = item === button;
      $(item.dataset.panel).hidden = !selected;
      item.classList.toggle("on", selected);
      item.setAttribute("aria-pressed", String(selected));
    }
  };
}
const developer = DATA.developer;
$("developer").innerHTML = `Developer: ${esc(developer.developer_name)} ·
  <a href="https://github.com/${encodeURIComponent(developer.github_username)}">@${esc(developer.github_username)}</a> ·
  <a href="mailto:${esc(developer.email)}">${esc(developer.email)}</a>`;
