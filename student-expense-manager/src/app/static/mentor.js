export function connectCoach({el, state, calculate, money, cents, days, render, key}) {
  const chat = el("conversation");
  const page = document.body.dataset.page;
  const speaker = window.speechSynthesis;
  let latest = "";
  const action = el("next-action");
  function message(text, user = false) {
    const bubble = document.createElement("p");
    bubble.textContent = text;
    if (user) bubble.className = "student";
    chat.append(bubble);
    if (chat.children.length > 12) chat.firstChild.remove();
    chat.scrollTop = chat.scrollHeight;
  }
  function say(text, label = "", callback = null) {
    latest = text;
    message(text);
    action.hidden = !callback;
    action.textContent = label;
    action.onclick = callback;
  }
  const click = id => () => el(id).click();
  const go = path => () => location.assign(path);
  const plan = click("plan-open");
  el("header-plan").onclick = document.querySelector(".rail-plan").onclick = plan;
  const tasks = {
    goal: ["Pick a goal", go("/goals#add-goal-btn")],
    bill: ["Plan a bill", go("/goals#add-rec-btn")],
    template: ["Fill in a regular expense, then choose Save template. You don’t need to submit it.", click("hero-add-btn")],
    split: ["Split a bill", click("hero-split-btn")],
    insight: ["Review your week", go("/analytics#weekly-review")]
  };
  for (const [name, [, run]] of Object.entries(tasks)) el("mission-" + name).onclick = run;
  function earn(name) {
    if (!Object.hasOwn(tasks, name) || state.bonus.includes(name)) return;
    state.bonus.push(name);
    localStorage.setItem(key, JSON.stringify(state));
    render();
    say("Nice work! You earned 20 XP. Want to see how far you’ve come?", "See my quests", go("/quests"));
  }
  document.addEventListener("quest", e => earn(e.detail));
  if (el("weekly-review")) el("weekly-review").onclick = () => earn("insight");
  function next() {
    if (!state.plan) return say("Let’s start with your allowance. I’ll help you protect rent and savings before we divide up the rest.", "Build my budget", plan);
    if (!state.visits.includes(el("coach").dataset.day)) return say("Let’s check your ledger. Even a day with no spending counts.", "Check in", click("mission-review"));
    for (const [name, [label, run]] of Object.entries(tasks)) {
      if (!state.bonus.includes(name)) return say("Here’s a way to earn 20 XP. " + label, "Try it now", run);
    }
    say("You’ve finished the feature quests. Keep checking in on different days to build the habit.", "See my progress", go("/quests"));
  }
  function answer(text) {
    const q = text.trim().toLowerCase();
    if (!q) return;
    message(text, true);
    const result = state.plan && calculate(state.plan);
    const amount = q.replaceAll(",", "").match(/\d+(?:\.\d{1,2})?/);
    if (/quest|level|xp|challenge/.test(q)) return next();
    if (/split|roommate/.test(q)) return say("I’ll divide the bill, including any tip. Check your share before adding it.", "Split it", click("hero-split-btn"));
    if (/bill|subscription|recurring/.test(q)) return say("List your subscriptions, then log each payment only when it’s paid.", ...tasks.bill);
    if (/save|saving|goal/.test(q)) return say(result
      ? "Try setting aside " + money(Math.floor(Math.max(0,result.available)/10)) + " more this month if your remaining bills allow it. Update your budget to reserve it."
      : "Start with a goal you can picture, like next semester’s books. Then set a monthly savings target in Budget.", ...tasks.goal);
    if (/trend|category|categories|week/.test(q)) return say("Compare your daily totals and look for a cost that repeats. Let’s review the last seven days.", ...tasks.insight);
    if (/log|add expense/.test(q)) return say("Tell me what you bought. You’ll see how it affects your allowance before saving.", "Add an expense", click("hero-add-btn"));
    if (!result) return next();
    if (amount && !/rent|housing/.test(q)) {
      const cost = cents(amount[0]);
      if (!Number.isSafeInteger(cost) || cost <= 0) return say("Try a positive purchase amount in rupees.");
      const left = result.available - cost;
      return say(left < 0 ? "I’d wait. That purchase would leave you short by " + money(-left) + " after rent and savings."
        : "It fits on paper. After " + money(cost) + ", you’d have " + money(Math.floor(left/days)) + " per day including today. Check upcoming bills first.", "Review budget", plan);
    }
    if (/rent|housing|plan|budget|left|spend|daily|allowance/.test(q)) return say(result.advice + " Your daily guide is " + money(result.daily) + ".", "Adjust my plan", plan);
    say("I can help with your budget, goals, weekly trends or quests. Try “Can I spend ₹350?”");
  }
  el("ask").onsubmit = event => {
    event.preventDefault();
    const input = event.target.querySelector("input");
    answer(input.value);
    input.value = "";
  };
  document.querySelectorAll(".questions button").forEach(btn => btn.onclick = () => answer(btn.textContent));
  el("voice").hidden = !speaker;
  el("voice").onclick = () => {
    if (speaker.speaking) return speaker.cancel();
    const voice = new SpeechSynthesisUtterance(latest.replaceAll("₹", "rupees "));
    voice.lang = "en-IN";
    voice.onstart = () => { el("voice").textContent = "■ Stop"; };
    voice.onend = voice.onerror = () => { el("voice").textContent = "▶ Listen"; };
    speaker.speak(voice);
  };
  window.addEventListener("pagehide", () => speaker?.cancel());
  document.addEventListener("budget-saved", () => say("I’ve updated your daily guide. " + calculate(state.plan).advice));
  const greetings = {
    home: state.plan ? "Welcome back! " + calculate(state.plan).advice : "Hey, I’m Mira! Let’s make your allowance last until the end of the month. What’s on your mind?",
    goals: "Saving for a trip or a laptop? Start with a target, then track what you actually put aside.",
    expenses: "Looking for something? Search your ledger or filter by date. We can check your budget together.",
    analytics: "Look for your biggest spending day this week. Was it a one-off or something to budget for?",
    quests: "Pick a quest and I’ll take you there. Practice with the calculator or a template without spending anything."
  };
  say(greetings[page], "Guide me →", next);
}
