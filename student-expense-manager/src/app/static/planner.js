import {connectCoach} from "./mentor.js";
(() => {
  const el = id => document.getElementById(id);
  const {day, spent, rent} = el("coach").dataset;
  const key = "campus-plan-" + day.slice(0, 7);
  const cents = value => Math.round(Number(value) * 100);
  const money = amount => (amount / 100).toLocaleString("en-IN", {
    style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2
  });
  const [year, month, date] = day.split("-").map(Number);
  const days = new Date(year, month, 0).getDate() - date + 1;
  const form = el("planner");
  const fields = form.elements;
  const dialog = el("plan");
  const review = el("review");
  const state = JSON.parse(localStorage.getItem(key) || '{"visits":[]}');
  state.bonus ??= [];
  const legacy = cents(localStorage.getItem("sem-monthly-budget"));
  if (!state.plan && legacy > 0) {
    state.plan = {funds: legacy, rent: 0, savings: 0};
    localStorage.setItem(key, JSON.stringify(state));
    localStorage.removeItem("sem-monthly-budget");
  }

  function calculate(plan, extra = 0, housing = false) {
    const limit = plan.funds - plan.savings;
    const remaining = limit - cents(spent) - extra;
    const unpaid = Math.max(0, plan.rent - cents(rent) - (housing ? extra : 0));
    const available = remaining - unpaid;
    const daily = Math.max(0, Math.floor(available / days));
    const advice = available < 0
      ? "Your plan is short by " + money(-available) + ". Review spending and adjust your target before making optional purchases."
      : money(unpaid) + " reserved for housing. You have " + money(available) + " for other costs across " + days + (days === 1 ? " day." : " days.");
    return {limit, remaining, available, daily, advice};
  }

  const expense = el("add-expense-form");
  function previewExpense() {
    const amount = cents(expense.elements.amount.value);
    const entryDay = expense.elements.spent_on.value || day;
    const output = el("impact");
    output.hidden = !state.plan || amount <= 0 || entryDay.slice(0, 7) !== day.slice(0, 7);
    if (output.hidden) return;
    const result = calculate(state.plan, amount, expense.elements.category.value === "Rent & Utilities");
    output.textContent = result.available < 0
      ? "This would leave a shortfall of " + money(-result.available) + " after housing and planned savings."
      : "After this expense, your daily allowance would be " + money(result.daily) + ".";
  }
  expense.addEventListener("input", previewExpense);
  // Presets and split bills set input values programmatically.
  document.addEventListener("click", previewExpense);

  function render() {
    previewExpense();
    const plan = state.plan;
    const count = state.visits.length;
    const points = 20 * state.bonus.length + (plan ? 40 : 0) + (count ? 20 : 0) + (count >= 3 ? 40 : 0);
    el("xp").textContent = points + " / 200 XP";
    el("rank").textContent = points === 200 ? "Level 4 · Expert" : points >= 100 ? "Level 3 · Strategist" : points >= 40 ? "Level 2 · Planner" : "Level 1 · Rookie";
    el("progress").value = points;
    el("badge").textContent = points + " XP";
    for (const name of state.bonus) el("mission-" + name).classList.add("complete");
    if (el("weekly-review") && state.bonus.includes("insight")) {
      el("weekly-review").textContent = "Week reviewed ✓";
      el("weekly-review").disabled = true;
    }
    ["plan", "review", "streak"].forEach((name, i) => {
      el("mission-" + name).classList.toggle("complete", Boolean([plan, count, count >= 3][i]));
    });
    el("mission-review").firstChild.textContent = state.visits.includes(day)
      ? "Today reviewed " : count ? "Daily check-in " : "Review today’s spending ";
    el("mission-review").lastElementChild.textContent = count ? "20 XP" : "+20 XP";
    el("mission-streak").firstChild.textContent = "Check in on 3 days (" + Math.min(count, 3) + "/3) ";
    el("visits").textContent = count + " distinct days reviewed this month. Your first check-in earns 20 XP. Three days earn another 40 XP.";
    el("days").textContent = days + (days === 1 ? " day left" : " days left") + " including today";
    el("review-help").textContent = "Check that your ledger is complete. A day without purchases counts too.";
    if (!plan) return;
    const result = calculate(plan);
    el("left-label").textContent = result.remaining < 0 ? "Over budget" : "Budget remaining";
    el("left").textContent = money(Math.abs(result.remaining));
    el("limit").textContent = "Of " + money(result.limit) + " spending limit";
    el("daily").textContent = money(result.daily);
    el("reserve").textContent = money(plan.savings);
    el("savings-note").textContent = "Target for " + money(plan.funds) + " in funds";
    el("headline").textContent = result.available < 0 ? "Time to adjust." : money(result.daily) + " per day";
    el("advice").textContent = result.advice;
    el("review-help").textContent += " " + result.advice;
    el("plan-open").textContent = "Edit budget →";
  }

  function preview() {
    const plan = {};
    for (const name of ["funds", "rent", "savings"]) plan[name] = cents(fields[name].value);
    const invalid = plan.rent + plan.savings > plan.funds;
    fields.savings.setCustomValidity(invalid ? "Housing and savings exceed your funds." : "");
    const result = calculate(plan);
    el("preview").textContent = invalid ? "Housing and savings exceed your funds."
      : !plan.funds ? "Enter your monthly funds to see a daily allowance."
      : money(result.daily) + " per day. " + result.advice;
    return plan;
  }

  el("plan-open").onclick = el("mission-plan").onclick = () => {
    form.reset();
    if (state.plan) {
      for (const [name, value] of Object.entries(state.plan)) fields[name].value = value / 100;
    } else fields.rent.value = rent;
    el("clear-plan").hidden = !state.plan;
    preview();
    dialog.showModal();
  };
  form.oninput = preview;
  form.querySelector(".close-plan").onclick = () => dialog.close();
  el("suggest").onclick = () => {
    fields.savings.value = Math.max(0, Math.round((cents(fields.funds.value) - cents(fields.rent.value)) / 10)) / 100;
    preview();
  };
  form.onsubmit = event => {
    event.preventDefault();
    const plan = preview();
    if (!form.reportValidity()) return;
    state.plan = plan;
    localStorage.setItem(key, JSON.stringify(state));
    dialog.close();
    document.dispatchEvent(new Event("budget-saved"));
    render();
  };
  el("clear-plan").onclick = () => {
    if (!confirm("Remove this month’s budget? Your expenses and check-ins will stay.")) return;
    delete state.plan;
    localStorage.setItem(key, JSON.stringify(state));
    location.reload();
  };
  el("mission-review").onclick = el("mission-streak").onclick = () => {
    review.returnValue = "";
    review.showModal();
  };
  review.onclose = () => {
    if (review.returnValue !== "done" || state.visits.includes(day)) return;
    state.visits.push(day);
    localStorage.setItem(key, JSON.stringify(state));
    render();
  };
  el("utilities").addEventListener("click", event => {
    if (event.target.closest("button:not(.accent-dot)")) el("utilities").hidePopover();
  });
  connectCoach({el, state, calculate, money, cents, days, render, key});
  render();
})();
