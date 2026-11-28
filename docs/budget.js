"use strict";

const budgetTypes = Object.keys(DATA.DEFAULT_CATEGORIES);
const savingsNames = new Set(DATA.SAVINGS_CATEGORIES);
let selectedBudgetId = state.budgets.at(-1)?.id;
let expenseFilter = "";
const currentBudget = () => state.budgets.find(budget => budget.id === selectedBudgetId);
const budgetStatus = message => { $("budget-status").textContent = message; };

function budgetSummary(budget) {
  const totals = new Map();
  for (const expense of budget.expenses) {
    totals.set(expense.category, (totals.get(expense.category) ?? 0) + expense.amount);
  }
  const rows = budget.categories.map(({ name, planned }) => {
    const actual = totals.get(name) ?? 0;
    const isSavings = savingsNames.has(name);
    return { name, planned, actual, difference: planned - actual,
      status: isSavings && actual > 0 ? "Saved" : !isSavings && actual > planned ? "Overspent" : "OK" };
  });
  const planned = rows.reduce((sum, row) => sum + row.planned, 0);
  const actual = rows.reduce((sum, row) => sum + row.actual, 0);
  const remaining = budget.amount - actual;
  const saved = Math.max(0, remaining) +
    rows.reduce((sum, row) => sum + (savingsNames.has(row.name) ? row.actual : 0), 0);
  return { rows, planned, actual, remaining, unallocated: budget.amount - planned, saved,
    percent: (100 * saved / budget.amount).toFixed(2),
    overspent: rows.filter(row => row.status === "Overspent") };
}

function saveBudget(budget, message) {
  const budgets = state.budgets.map(item => item.id === budget.id ? budget : item);
  if (!budgets.some(item => item.id === budget.id)) budgets.push(budget);
  commit("budgets", budgets);
  selectedBudgetId = budget.id;
  renderBudget();
  budgetStatus(message);
}

function makeBudget(month, type, amount, example = false) {
  const categories = DATA.DEFAULT_CATEGORIES[type].map(name => ({ name, planned: 0 }));
  const expenses = [];
  if (example) {
    for (const [index, planned, actual] of [[0, 20000, 25000], [1, 10000, 8000], [8, 5000, 5000], [9, 5000, 5000]]) {
      categories[index].planned = planned;
      expenses.push({ id: `EXP-00${expenses.length + 1}`, category: categories[index].name,
        amount: actual, description: "Example monthly record", date: month + "-01" });
    }
  }
  return { id: uniqueId("BUD"), month, type, amount, categories, expenses, confirmed: false };
}

$("bud").innerHTML = `<div class="stack">
  <article class="card">
    <div class="head"><h2>Monthly budgets</h2><button class="ghost" id="budget-example">Load example</button></div>
    <label class="narrow">Saved budgets<select id="budget-select"></select></label>
    <details id="budget-create"><summary>Create a budget</summary>
      <form id="budget-create-form" class="form-area">
        <div class="fields"><label>Budget month<input name="month" type="month" required value="${today().slice(0, 7)}"></label>
        <label>Budget type<select name="type">${options(budgetTypes)}</select></label>
        <label>Available amount (PKR)<input name="amount" type="number" min="1" max="${DATA.MAX_AMOUNT}" required></label></div>
        <button class="primary">Create budget</button>
      </form>
    </details>
    <p id="budget-status" class="status" role="status"></p>
  </article>
  <div id="budget-content" class="stack"></div></div>`;

function renderBudget() {
  const budget = currentBudget();
  $("budget-select").innerHTML = budget
    ? state.budgets.map(item => `<option value="${esc(item.id)}"${item.id === budget.id ? " selected" : ""}>
      ${esc(item.month)} · ${esc(item.type)} · ${fmt(item.amount)}</option>`).join("")
    : '<option>No saved budgets</option>';
  $("budget-select").disabled = !budget;
  if (!budget) {
    $("budget-create").open = true;
    $("budget-content").innerHTML = "";
    return;
  }
  const summary = budgetSummary(budget);
  const categories = budget.categories.map(item => item.name);
  if (!categories.includes(expenseFilter)) expenseFilter = "";
  const filtered = budget.expenses.filter(item => !expenseFilter || item.category === expenseFilter)
    .sort((a, b) => b.date.localeCompare(a.date) || a.id.localeCompare(b.id));
  $("budget-content").innerHTML = `
    <article class="card"><div class="head"><h2>${esc(budget.month)} · ${esc(budget.type)}</h2>
    <span class="chip ${budget.confirmed ? "ok" : "warn"}">${budget.confirmed ? "Confirmed" : "Draft"}</span></div>
    <div class="tiles">${tile("Available", fmt(budget.amount))}${tile("Total planned", fmt(summary.planned))}
    ${tile("Total actual", fmt(summary.actual))}${tile("Remaining balance", fmt(summary.remaining))}
    ${tile(`Savings (${summary.percent}%)`, fmt(summary.saved))}${tile("Unallocated", fmt(summary.unallocated))}</div>
    ${summary.remaining < 0 ? `<p class="bad">Overall overspending: ${fmt(-summary.remaining)}.</p>` : ""}
    ${summary.unallocated < 0 ? `<p class="bad">Planned amounts exceed the available budget by ${fmt(-summary.unallocated)}.</p>` : ""}
    <p>${summary.overspent.length ? `Overspent categories: ${summary.overspent.map(row =>
      `${esc(row.name)} (${fmt(-row.difference)} over)`).join(", ")}.` : "No category is overspent."}</p>
    <div class="actions"><button class="primary" id="budget-confirm"${budget.confirmed ? " disabled" : ""}>Confirm budget</button>
    <button class="ghost" id="budget-pdf"${budget.confirmed ? "" : " disabled"}>Download confirmed PDF</button></div></article>
    <article class="card"><h2>Categories and planned amounts</h2>
    ${table(["Category", "Planned", "Actual", "Difference", "Status", "Actions"],
      summary.rows.map((row, index) => [esc(row.name), fmt(row.planned), fmt(row.actual), fmt(row.difference),
        `<span class="${row.status === "Overspent" ? "bad" : ""}">${row.status}</span>`,
        `<button class="ghost" data-category-edit="${index}" aria-label="Edit ${esc(row.name)}">Edit</button>
         <button class="ghost" data-category-delete="${index}" aria-label="Remove ${esc(row.name)}">Remove</button>`]))}
    <div class="actions"><button class="ghost" id="category-add">Add category</button></div>
    <div id="category-editor"></div></article>
    <article class="card"><div class="head"><h2>Expenses</h2>
    <button class="ghost" id="expense-add"${categories.length ? "" : " disabled"}>Record expense</button></div>
    <div id="expense-editor"></div>
    <label class="narrow">Filter by category<select id="expense-filter">
    <option value="">All categories</option>${options(categories, expenseFilter)}</select></label>
    ${filtered.length ? table(["ID", "Date", "Category", "Description", "Amount", "Actions"], filtered.map(item => [
      esc(item.id), esc(item.date), esc(item.category), esc(item.description), fmt(item.amount),
      `<button class="ghost" data-expense-edit="${esc(item.id)}" aria-label="Edit ${esc(item.id)}">Edit</button>
      <button class="ghost" data-expense-delete="${esc(item.id)}" aria-label="Delete ${esc(item.id)}">Delete</button>`
    ])) : "<p>No expenses to show.</p>"}</article>`;
}

function editorError(container, error) {
  container.querySelector(".status").textContent = error.message;
}

function openCategoryEditor(budget, index) {
  const category = budget.categories[index];
  const container = $("category-editor");
  container.innerHTML = `<form class="form-area">
    <div class="fields"><label>Category name<input name="name" maxlength="40" required value="${esc(category?.name ?? "")}"></label>
    <label>Planned amount (PKR)<input name="planned" type="number" min="0" max="${DATA.MAX_AMOUNT}" required value="${category?.planned ?? 0}"></label></div>
    <div class="actions"><button class="primary">Save category</button><button type="button" class="ghost" data-close="category-editor">Cancel</button></div>
    <p class="status" role="status"></p></form>`;
  const form = container.querySelector("form");
  form.elements.name.focus();
  form.onsubmit = event => {
    event.preventDefault();
    try {
      const name = form.elements.name.value.trim().replace(/\s+/g, " ");
      if (!/^[a-z0-9 &'/-]{2,40}$/i.test(name) || !/[a-z]/i.test(name)) {
        throw new Error("Use 2–40 characters, including a letter. Spaces, numbers and & ' / - are allowed.");
      }
      if (budget.categories.some((item, position) => position !== index &&
          item.name.toLowerCase() === name.toLowerCase())) throw new Error("This category already exists.");
      const planned = whole(form.elements.planned.value, "Planned amount");
      const categories = [...budget.categories];
      if (category) categories[index] = { name, planned };
      else categories.push({ name, planned });
      const expenses = budget.expenses.map(item => item.category === category?.name
        ? { ...item, category: name } : item);
      if (expenseFilter === category?.name) expenseFilter = name;
      saveBudget({ ...budget, categories, expenses, confirmed: false }, "Category saved.");
    } catch (error) {
      editorError(container, error);
    }
  };
}

function openExpenseEditor(budget, entry) {
  const container = $("expense-editor");
  const defaultDate = today().startsWith(budget.month) ? today() : budget.month + "-01";
  container.innerHTML = `<form class="form-area">
    <div class="fields">
    <label>Expense ID ${entry ? "" : "(optional)"}<input name="expenseId" maxlength="20" value="${esc(entry?.id ?? "")}" ${entry ? "readonly" : ""}></label>
    <label>Category<select name="category">${options(budget.categories.map(item => item.name), entry?.category ?? expenseFilter)}</select></label>
    <label>Amount (PKR)<input name="amount" type="number" min="1" max="${DATA.MAX_AMOUNT}" required value="${entry?.amount ?? ""}"></label>
    <label>Date<input name="date" type="date" required value="${esc(entry?.date ?? defaultDate)}"></label>
    <label>Description<input name="description" maxlength="100" required value="${esc(entry?.description ?? "")}"></label>
    </div>
    <div class="actions"><button class="primary">Save expense</button><button class="ghost" type="button" data-close="expense-editor">Cancel</button></div>
    <p class="status" role="status"></p></form>`;
  const form = container.querySelector("form");
  form.elements.amount.focus();
  form.onsubmit = event => {
    event.preventDefault();
    try {
      const fields = Object.fromEntries(new FormData(form));
      const amount = whole(fields.amount, "Expense amount", 1);
      const description = fields.description.trim().replace(/\s+/g, " ");
      if (!description || description.length > 100) throw new Error("Enter a description of up to 100 characters.");
      if (!fields.date.startsWith(budget.month + "-")) {
        throw new Error(`The expense date must fall in ${budget.month}.`);
      }
      let id = fields.expenseId.trim();
      if (!id) {
        let number = budget.expenses.length + 1;
        do { id = "EXP-" + String(number++).padStart(3, "0"); }
        while (budget.expenses.some(item => item.id === id));
      }
      if (!/^[a-z0-9_-]{1,20}$/i.test(id)) throw new Error("Use a short ID with letters, numbers, - or _.");
      if (!entry && budget.expenses.some(item => item.id === id)) throw new Error("This expense ID already exists.");
      const expense = { id, amount, description, date: fields.date, category: fields.category };
      const expenses = entry ? budget.expenses.map(item => item.id === entry.id ? expense : item)
        : [...budget.expenses, expense];
      saveBudget({ ...budget, expenses, confirmed: false }, "Expense saved.");
    } catch (error) {
      editorError(container, error);
    }
  };
}

$("budget-create-form").onsubmit = event => {
  event.preventDefault();
  const fields = Object.fromEntries(new FormData(event.currentTarget));
  try {
    if (!/^(?!0000)\d{4}-(0[1-9]|1[0-2])$/.test(fields.month)) throw new Error("Enter a valid budget month.");
    const amount = whole(fields.amount, "Available amount", 1);
    const budget = makeBudget(fields.month, fields.type, amount);
    expenseFilter = "";
    saveBudget(budget, "Budget created.");
    $("budget-create").open = false;
  } catch (error) {
    budgetStatus(error.message);
  }
};
$("budget-example").onclick = () => {
  expenseFilter = "";
  saveBudget(makeBudget(today().slice(0, 7), budgetTypes[0], 60000, true), "Example budget created.");
  $("budget-create").open = false;
};
$("budget-select").onchange = event => {
  selectedBudgetId = event.target.value;
  expenseFilter = "";
  renderBudget();
  budgetStatus("");
};
$("budget-content").onchange = event => {
  if (event.target.id === "expense-filter") {
    expenseFilter = event.target.value;
    renderBudget();
    $("expense-filter").focus();
  }
};
$("budget-content").onclick = event => {
  const button = event.target.closest("button");
  const budget = currentBudget();
  if (!button || !budget || button.type === "submit" && button.closest("form")) return;
  const { categoryEdit, categoryDelete, expenseEdit, expenseDelete, close } = button.dataset;
  if (close) $(close).innerHTML = "";
  if (button.id === "category-add") openCategoryEditor(budget, -1);
  if (categoryEdit !== undefined) openCategoryEditor(budget, Number(categoryEdit));
  if (categoryDelete !== undefined) {
    const name = budget.categories[categoryDelete].name;
    if (budget.expenses.some(item => item.category === name)) {
      budgetStatus(`Move or delete expenses in ${name} before removing it.`);
      button.closest("article").querySelector("#category-editor").innerHTML =
        `<p class="hint" role="status">Move or delete expenses in ${esc(name)} before removing it.</p>`;
    } else if (confirm(`Remove the category "${name}"?`)) {
      const categories = budget.categories.filter(item => item.name !== name);
      saveBudget({ ...budget, categories, confirmed: false }, "Category removed.");
    }
  }
  if (button.id === "expense-add") openExpenseEditor(budget);
  if (expenseEdit !== undefined) openExpenseEditor(budget, budget.expenses.find(item => item.id === expenseEdit));
  if (expenseDelete !== undefined && confirm(`Delete expense ${expenseDelete}?`)) {
    const expenses = budget.expenses.filter(item => item.id !== expenseDelete);
    saveBudget({ ...budget, expenses, confirmed: false }, "Expense deleted.");
  }
  if (button.id === "budget-confirm") saveBudget({ ...budget, confirmed: true }, "Budget confirmed.");
  if (button.id === "budget-pdf" && budget.confirmed) {
    generateReport(button, "Monthly Financial Report", budget.month, budgetReport(budget), budgetStatus);
  }
};
renderBudget();
