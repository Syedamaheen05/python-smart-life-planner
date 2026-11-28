"use strict";

const $ = id => document.getElementById(id);
const fmt = amount => (amount < 0 ? "-" : "") + "PKR " + Math.abs(amount).toLocaleString("en-US");
const esc = value => String(value).replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[char]);
const options = (items, selected) => items.map(item =>
  `<option${item === selected ? " selected" : ""}>${esc(item)}</option>`).join("");
const table = (headers, rows) => `<div class="scroll"><table>
  <thead><tr>${headers.map(header => `<th scope="col">${esc(header)}</th>`).join("")}</tr></thead>
  <tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody>
  </table></div>`;
const tile = (label, value) => `<div class="tile"><b>${esc(value)}</b><span>${esc(label)}</span></div>`;
const today = () => {
  const date = new Date();
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map(value => String(value).padStart(2, "0")).join("-");
};
const uniqueId = prefix => `${prefix}-${Array.from(crypto.getRandomValues(new Uint8Array(8)),
  byte => byte.toString(16).padStart(2, "0")).join("")}`;
const storageKey = "smart-life-planner.v1";
const emptyState = { trips: [], budgets: [], reports: [] };
let state = emptyState;

function storageWarning(message) {
  $("storage-warning").textContent = message;
  $("storage-warning").hidden = false;
}
try {
  const stored = JSON.parse(localStorage.getItem(storageKey));
  if (stored) {
    if (!Object.keys(emptyState).every(key => Array.isArray(stored[key]))) {
      throw new Error("Invalid storage format");
    }
    state = stored;
  }
} catch {
  storageWarning("Saved records could not be loaded. The planner is starting with an empty workspace.");
}

function commit(key, value) {
  state = { ...state, [key]: value };
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
  } catch {
    storageWarning("Browser storage is unavailable or full. New changes are available for this session only.");
  }
}

function whole(value, label, min = 0, max = DATA.MAX_AMOUNT) {
  const text = String(value).trim();
  if (!text) throw new Error(`${label} is required.`);
  if (!/^-?\d+$/.test(text)) throw new Error(`${label} must be a whole number.`);
  const number = Number(text);
  if (number < min) throw new Error(`${label} must be at least ${min}.`);
  if (number > max) throw new Error(`${label} cannot exceed ${max.toLocaleString("en-US")}.`);
  return number;
}

const destinations = DATA.destinations;
const destinationByName = Object.fromEntries(destinations.map(item => [item.name, item]));
const cityRates = DATA.DEPARTURE_CITY_PERCENT;
const transportRates = DATA.TRANSPORT_PERCENT;
const roomRates = DATA.ACCOMMODATION_PERCENT;
const roundPercent = (amount, rate) => Math.floor((amount * rate + 50) / 100);
const exampleTrip = { budget: 60000, travellers: 2, city: "Rawalpindi", days: 3, nights: 2,
  destination: "Murree", category: "Standard", transport: "Bus", accommodation: "Hotel", filter: "Any" };

function priceTrip(request) {
  const place = destinationByName[request.destination];
  const rates = place?.costs[request.category];
  if (!rates || !place.transportOptions.includes(request.transport) ||
      !place.accommodationOptions.includes(request.accommodation)) return null;

  const cityRate = request.city === place.name ? DATA.LOCAL_TRIP_PERCENT : cityRates[request.city];
  const transport = roundPercent(roundPercent(rates.transportPerPerson, cityRate),
    transportRates[request.transport]) * request.travellers;
  const rooms = Math.ceil(request.travellers / place.roomCapacity);
  const accommodation = roundPercent(rates.roomPerNight, roomRates[request.accommodation]) *
    rooms * request.nights;
  const personDays = request.travellers * request.days;
  const food = rates.foodPerPersonPerDay * personDays;
  const activities = rates.activitiesPerPersonPerDay * personDays;
  const misc = rates.miscPerPersonPerDay * personDays;
  const subtotal = transport + accommodation + food + activities + misc;
  const emergency = Math.ceil(subtotal * DATA.EMERGENCY_PERCENT / 100);
  const total = subtotal + emergency;
  const balance = request.budget - total;
  const status = balance < 0 ? "Over Budget" : balance === 0 ? "Exactly Within Budget" : "Within Budget";
  return { request, place, total, balance, status, rooms, perPerson: Math.ceil(total / request.travellers),
    items: [["Transportation", transport], [`Accommodation (${rooms} rooms)`, accommodation],
      ["Food", food], ["Activities", activities], ["Miscellaneous", misc], ["Subtotal", subtotal],
      [`Emergency allowance (${DATA.EMERGENCY_PERCENT}%)`, emergency]] };
}

function compareTrips(request) {
  return destinations.filter(place => request.filter === "Any" || place.category === request.filter)
    .map(place => ({ place, plan: priceTrip({ ...request, destination: place.name }) }))
    .sort((a, b) => (a.plan?.total ?? Infinity) - (b.plan?.total ?? Infinity));
}

function tripAlternatives(plan, comparisons) {
  const { request, total } = plan;
  const ranked = [];
  function add(label, changes) {
    const other = priceTrip({ ...request, ...changes });
    if (!other || other.balance < 0) return false;
    const candidate = other.request;
    const preference = candidate.destination === request.destination ? 25 : 15;
    const score = preference + 25 * candidate.travellers / request.travellers +
      25 * candidate.days / request.days + 15 * (1 - other.total / total) +
      10 * other.balance / request.budget;
    ranked.push({ ...other, label, score: Number(score.toFixed(2)) });
    return true;
  }
  for (let travellers = request.travellers - 1; travellers >= 1; travellers--) {
    if (add(`Travel with ${travellers} people`, { travellers })) break;
  }
  const gap = request.days - request.nights;
  for (let days = request.days; days >= 1; days--) {
    let found = false;
    const maxNights = Math.min(request.nights, Math.max(0, days - gap));
    for (let nights = maxNights; nights >= 0; nights--) {
      if (days === request.days && nights === request.nights) continue;
      if (add(`Travel for ${days} days / ${nights} nights`, { days, nights })) {
        found = true;
        break;
      }
    }
    if (found) break;
  }
  for (const { place } of comparisons) {
    if (place.name !== request.destination) add(`Visit ${place.name}`, { destination: place.name });
  }
  const categories = DATA.TRAVEL_CATEGORIES.slice(0, DATA.TRAVEL_CATEGORIES.indexOf(request.category) + 1);
  for (const category of categories) {
    for (const transport of plan.place.transportOptions) {
      for (const accommodation of plan.place.accommodationOptions) {
        if (category === request.category && transport === request.transport &&
            accommodation === request.accommodation) continue;
        add(`${category} / ${transport} / ${accommodation}`, { category, transport, accommodation });
      }
    }
  }
  return ranked.sort((a, b) => b.score - a.score || b.balance - a.balance);
}

function tripItinerary(plan) {
  const { request, place, rooms } = plan;
  const sights = place.attractions.length ? place.attractions : ["local sights"];
  const activities = place.activities.length ? place.activities : ["leisure time"];
  return Array.from({ length: request.days }, (_, index) => {
    const items = [];
    const first = index === 0;
    const last = index === request.days - 1;
    if (first) items.push(`Depart ${request.city} by ${request.transport} and arrive in ${place.name}, ${place.region}.`);
    if (first && request.nights) items.push(`Check in at the ${request.accommodation} (${rooms} rooms).`);
    if (!first && index === request.nights) items.push("Check out of the accommodation.");
    items.push(`Sightseeing: ${sights[index % sights.length]}.`);
    items.push(`Activity: ${activities[index % activities.length]}.`);
    if (index < request.nights) items.push(`Overnight at the ${request.accommodation}.`);
    // When days and nights are equal, return after the last overnight stay.
    if (last && index >= request.nights) items.push(`Return to ${request.city} by ${request.transport}.`);
    if (last && index < request.nights) {
      items.push(`After the final night, check out and return to ${request.city} by ${request.transport}.`);
    }
    const title = first && last ? "Day trip" : first ? "Departure and arrival" :
      last ? "Final sightseeing and return" : "Exploration";
    return { title: `Day ${index + 1} — ${title}`, items };
  });
}

const tripFields = ["budget", "travellers", "city", "days", "nights", "destination",
  "category", "transport", "accommodation", "filter"];
const activeTrip = () => state.trips.at(-1);
const field = key => $("trip-" + key);
let currentPlan;
let tripChoices = [];
let rankedTrips = [];

$("trip").innerHTML = `<div class="layout"><aside class="card">
  <div class="head"><h2>Trip details</h2><div><button class="ghost" id="trip-example">Example</button>
  <button class="ghost" id="trip-clear">Clear</button></div></div>
  <p class="small" id="trip-saved"></p>
  <form id="trip-form" novalidate>
    <label>Budget (PKR)<input id="trip-budget" type="number" min="1"></label>
    <div class="two"><label>Travellers<input id="trip-travellers" type="number" min="1" max="${DATA.MAX_TRAVELLERS}"></label>
    <label>Departure city<select id="trip-city">${options(Object.keys(cityRates))}</select></label></div>
    <div class="two"><label>Days<input id="trip-days" type="number" min="1" max="${DATA.MAX_DAYS}"></label>
    <label>Nights<input id="trip-nights" type="number" min="0" max="${DATA.MAX_DAYS}"></label></div>
    <label>Destination type for comparison<select id="trip-filter">${options(DATA.DESTINATION_FILTERS, "Any")}</select></label>
    <label>Destination<select id="trip-destination">${options(Object.keys(destinationByName))}</select></label>
    <label>Travel category<select id="trip-category"></select></label>
    <label>Transportation<select id="trip-transport"></select></label>
    <label>Accommodation<select id="trip-accommodation"></select></label>
    <div class="actions"><button class="primary" id="trip-confirm">Confirm &amp; save</button>
    <button class="ghost" type="button" id="trip-cancel">Cancel changes</button></div>
  </form>
  <div class="actions"><button class="ghost" id="trip-pdf">Download confirmed PDF</button></div>
  <p class="status" id="trip-status" role="status"></p>
  </aside><div class="stack" id="trip-results"></div></div>`;

function syncTripOptions(preferred = {}) {
  const place = destinationByName[field("destination").value];
  for (const [key, list] of Object.entries({
    category: Object.keys(place.costs), transport: place.transportOptions, accommodation: place.accommodationOptions
  })) {
    field(key).innerHTML = options(list, preferred[key] ?? field(key).value);
  }
}

function fillTrip(request) {
  for (const key of tripFields) {
    if (!["category", "transport", "accommodation"].includes(key)) field(key).value = request[key];
  }
  syncTripOptions(request);
  renderTrip();
}

function readTrip() {
  const request = Object.fromEntries(tripFields.map(key => [key, field(key).value]));
  request.budget = whole(request.budget, "Budget", 1);
  request.travellers = whole(request.travellers, "Travellers", 1, DATA.MAX_TRAVELLERS);
  request.days = whole(request.days, "Days", 1, DATA.MAX_DAYS);
  request.nights = whole(request.nights, "Nights", 0, request.days);
  return request;
}

function renderTrip() {
  const saved = activeTrip();
  const results = $("trip-results");
  $("trip-confirm").disabled = true;
  $("trip-pdf").disabled = !saved;
  $("trip-saved").textContent = saved
    ? `Last confirmed: ${saved.request.destination} · ${fmt(saved.total)}`
    : "Review your estimate before confirming.";
  try {
    currentPlan = priceTrip(readTrip());
    const plan = currentPlan;
    const r = plan.request;
    const confirmed = saved && tripFields.every(key => saved.request[key] === r[key]);
    $("trip-confirm").disabled = Boolean(confirmed);
    const severity = plan.balance < 0 ? "bad" : plan.balance === 0 ? "warn" : "ok";
    const comparisonOpen = $("trip-comparison")?.open ?? false;
    tripChoices = compareTrips(r);
    rankedTrips = plan.balance < 0 ? tripAlternatives(plan, tripChoices) : [];
    const itinerary = tripItinerary(plan);
    const compareRows = tripChoices.map(({ place, plan: candidate }, index) => [
      esc(place.name), esc(place.category), esc(place.region), place.roomCapacity,
      candidate ? fmt(candidate.total) : "—", candidate ? fmt(candidate.balance) : "—",
      candidate ? esc(candidate.status) : "Preferences unavailable",
      candidate && place.name !== r.destination ? `<button class="ghost" data-compare="${index}">Review</button>` : ""
    ]);
    results.innerHTML = `<article class="card">
      <div class="head"><h2>${esc(r.destination)} · ${r.travellers} travellers · ${r.days} days / ${r.nights} nights</h2>
      <span class="chip ${severity}">${plan.status}</span></div>
      <p class="small">${confirmed ? "Confirmed plan" : "Draft estimate"} · From ${esc(r.city)} · ${esc(r.category)} · ${esc(r.transport)} · ${esc(r.accommodation)}</p>
      <div class="tiles">${tile("Estimated cost", fmt(plan.total))}${tile("Per person", fmt(plan.perPerson))}
      ${tile("Available budget", fmt(r.budget))}${tile(plan.balance < 0 ? "Shortage" : "Remaining", fmt(Math.abs(plan.balance)))}</div>
      ${table(["Expense", "Amount"], plan.items.map(([label, amount]) => [esc(label), fmt(amount)]))}
      </article>
      ${plan.balance < 0 ? `<article class="card"><h2>Make this trip affordable</h2>
      <p>Minimum budget ${fmt(plan.total)}. Additional amount needed ${fmt(-plan.balance)}.</p>
      <button class="ghost" id="trip-increase">Use minimum budget</button>
      <h3>Ranked alternatives within your current budget</h3>
      ${rankedTrips.length ? table(["Change", "Cost", "Remaining", "Score", "Action"],
        rankedTrips.map((item, index) => [esc(item.label), fmt(item.total), fmt(item.balance), item.score,
          `<button class="ghost" data-alternative="${index}">Review</button>`]))
        : "<p>No destination, group size, duration or preference change fits these settings.</p>"}</article>` : ""}
      <article class="card"><h2>Day-wise itinerary</h2>
      <ol class="itinerary">${itinerary.map(day => `<li><strong>${esc(day.title.split(" — ")[1])}</strong>
      <ul>${day.items.map(item => `<li>${esc(item)}</li>`).join("")}</ul></li>`).join("")}</ol></article>
      <article class="card"><details id="trip-comparison"${comparisonOpen ? " open" : ""}><summary>Browse and compare destinations</summary>
      ${table(["Destination", "Type", "Region", "Room capacity", "Cost", "Balance", "Status", "Action"], compareRows)}
      ${tripChoices.some(item => item.plan?.balance >= 0) ? "" : "<p>No destination fits this budget and these preferences.</p>"}
      </details></article>`;
  } catch (error) {
    currentPlan = null;
    results.innerHTML = `<p class="hint" role="status">${esc(error.message)}</p>`;
  }
}

$("trip-form").addEventListener("input", event => {
  if (event.target === field("destination")) syncTripOptions();
  $("trip-status").textContent = "";
  renderTrip();
});
$("trip-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!currentPlan || $("trip-confirm").disabled) return;
  const { request, total } = currentPlan;
  commit("trips", [...state.trips, { request, total, plan: currentPlan }]);
  renderTrip();
  $("trip-status").textContent = "Trip confirmed and saved.";
});
$("trip-example").onclick = () => fillTrip(exampleTrip);
$("trip-clear").onclick = () => {
  for (const key of ["budget", "travellers", "days", "nights"]) field(key).value = "";
  $("trip-status").textContent = "";
  renderTrip();
};
$("trip-cancel").onclick = () => {
  fillTrip(activeTrip()?.request ?? exampleTrip);
  $("trip-status").textContent = "Draft changes discarded.";
};
$("trip-results").onclick = event => {
  const button = event.target.closest("button");
  if (!button) return;
  const { compare, alternative } = button.dataset;
  if (compare !== undefined) fillTrip(tripChoices[compare].plan.request);
  if (alternative !== undefined) fillTrip(rankedTrips[alternative].request);
  if (button.id === "trip-increase") fillTrip({ ...currentPlan.request, budget: currentPlan.total });
};
fillTrip(activeTrip()?.request ?? exampleTrip);

