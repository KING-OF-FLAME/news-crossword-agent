/* The system as it is in the code. The "in this run" lines and every tick come from the run's own data. */
(() => {
  "use strict";
  const D = window.NEWSCROSS || window.NEWSCROSS_DEMO, M = D.setup || { creator_model: "gpt-6-luna", checker_model: "gpt-6-luna", player_model: "gpt-6-luna" }, $ = s => document.querySelector(s);
  const role = { writer: M.creator_model, editor: M.editor_model || M.creator_model, checker: M.checker_model, player: M.player_model };
  document.querySelectorAll("[data-model]").forEach(t => { t.textContent = role[t.dataset.model]; });
  const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids.flat().filter(k => k !== null && k !== undefined)); return n; };
  const day = d => new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
  const NAME = { sports_fan: "Sports fan", entertainment_fan: "Film and music fan", current_affairs_fan: "Current affairs fan" }, WHO = Object.keys(NAME);
  const pct = x => Math.round(x * 100) + "%", plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
  if (D.demo) { $("#demoNote").hidden = false; $("#demoNote").textContent = "Demo data: the examples below come from a trial with made-up news and stand-in readers. The steps are the real ones."; }

  const x = D.rounds[0] || D.finals[0], p = x.puzzle, log = D.log[0], w = p.words[0], k = x.why.words[w.id], c = x.why.candidates || { offered: 0, kept: 0 };
  const play = x.plays[0], m = play.moves.find(q => !q.right) || play.moves[0], moved = log && Object.keys(log.beliefs_after).sort((a, b) => Math.abs(log.beliefs_after[b] - log.beliefs_before[b]) - Math.abs(log.beliefs_after[a] - log.beliefs_before[a]))[0];
  const better = Object.entries(x.why.words).find(([id, q]) => q.draft && q.draft !== p.words.find(r => r.id === id).clue);
  const STEPS = [
    ["One command starts it", "Code", [], ["reader"], "The author types one line and leaves it alone. It runs five rounds, each on a different day's news, and nobody edits a prompt, a setting or a line of code in between.", "python run.py train", D.log.length ? `${plural(D.log.length, "round")}, from ${day(D.log[0].news_date)} to ${day(D.log[D.log.length - 1].news_date)}.` : ""],
    ["Fetch the day's paper", "Code", [["papers", "reader"]], ["papers", "reader"], "It opens the papers' public list of stories for that day, respects their robots.txt, and reads the bigger stories. A story counts only if its own page says it was published on that day, Indian time. Grim news is left out: this is a game.", "news.py, Python's own web tools", `The news of ${day(p.news_date)}.`],
    ["Offer words and clues", "AI", [["reader", "creator"], ["creator", "openai"]], ["reader", "creator", "openai"], "The creator reads the stories and offers words. For each it writes an easy, a medium and a hard clue, and copies the sentence that proves the answer. Its own house rules from earlier rounds go in with the request.", `creator.py, ${M.creator_model}`, `${plural(c.offered, "word")} offered.`],
    ["Throw out what can't be proved", "Code", [], ["creator"], "Code drops any word that isn't literally in its story, any proof that isn't an exact copy, and any clue that gives its answer away or only blanks out half of a name.", "creator.py", `${c.kept} of ${c.offered} words kept.`],
    ["Plan the puzzle", "Code", [["creator", "planner"]], ["creator", "planner"], "Code builds up to 500 legal grids. For each it works out how likely every reader is to solve 5 or 6 words, using what it believes about them so far, and keeps the best one. This is where the difficulty is set.", "grid.py, beliefs.py: random fill, Bayesian logistic regression", `Expected ${WHO.map(q => `${NAME[q]} ${x.why.expected_solved[q]}`).join(", ")} words.`],
    ["Make the clues worth reading", "AI", [["planner", "creator"], ["creator", "openai"]], ["planner", "creator", "openai"], "A correct clue can still be dull. So the AI reads each chosen clue again as an editor, looks for the liveliest true detail in the story, tries three versions and keeps the best. The difficulty stays the same.", `creator.py, ${M.editor_model || M.creator_model}`, better ? `“${better[1].draft}” became “${p.words.find(q => q.id === better[0]).clue}”.` : "The first drafts were kept."],
    ["Check the facts", "AI, then code", [["creator", "openai"]], ["creator", "openai"], "For every fact in every clue the AI must quote the words of the story that say it, and code looks up the quote. It also asks whether another word could fit and whether the clue gives the answer away. An edited clue that fails gets its first draft back. If that fails too, the clue is banned and the plan is made again.", `creator.py, ${M.checker_model}`, `${plural((x.why.rejected || []).length, "clue")} sent back.`],
    ["Read, then put the paper away", "AI", [["player", "openai"]], ["player", "openai"], "A small AI becomes each reader in turn. It reads full stories on its own topic and headlines for the rest, writes down what it would remember, and then loses the paper.", `player.py, ${M.player_model}`, "Same reader text in every round. The log keeps its fingerprint" + (log && log.player_fingerprint ? `: ${log.player_fingerprint}.` : ".")],
    ["Play, one guess at a time", "AI and code", [["player", "referee"]], ["player", "referee"], "The player gets clues, word lengths and the letters it has earned. The referee, which is plain code, holds the answers and says only right or wrong. It stops the sports fan after 3 misses in a row, the film and music fan after 4, the current affairs fan after 6.", "player.py", `${NAME[play.persona]} tried ${m.word}: ${m.guess ? `“${m.guess}”` : "no answer"}, ${m.right ? "right" : "wrong"}. Final score ${play.words_solved} of 8.`],
    ["Learn from it", "Code, then AI", [["referee", "coach"], ["coach", "openai"]], ["referee", "coach", "openai"], "Code fits the beliefs again on every hit and miss so far. Then the AI looks at the wrong guesses and may suggest up to two rules for better clues. Code takes one only if the scores call for it.", `coach.py, ${M.creator_model}`, moved ? `“${moved}” went from ${pct(log.beliefs_before[moved])} to ${pct(log.beliefs_after[moved])}.` : ""],
    ["Change itself and go again", "Code", [["coach", "planner"], ["coach", "creator"]], ["coach", "planner", "creator"], "The new beliefs go to the planner and the new rules to the creator. Later rounds test both. Code drops a rule that doesn't hold up and takes back a change that made things worse. Then the next day's paper is opened, back at step two.", "coach.py", D.log.length > 1 ? `The creator went from version 0 to version ${D.log.length}. ${plural(D.rules.length, "rule")} kept, ${D.retired.length} dropped.` : ""],
    ["Check and write it down", "Code", [["referee", "files"]], ["referee", "files"], "Every puzzle passes a format check. Code writes the puzzle files and the improvement log, with one entry a round. The learned creator then makes the final puzzles from days it has not seen, one try each.", "checker.py, loop.py, report.py", D.finals.length ? `${plural(D.finals.length, "final puzzle")}: ${D.finals.map(q => day(q.puzzle.news_date)).join(", ")}.` : (D.final_days || []).length ? `The final puzzles are still to come, from the news of ${D.final_days.map(day).join(", ")}.` : ""],
    ["Put it on this site", "Code", [["files", "page"]], ["files", "page"], "One command packs the results into finished web pages. Only those pages are uploaded. The key, the articles and the Python code stay behind.", "report.py: plain HTML, CSS and JavaScript", ""],
    ["You play", "You", [["page", "you"]], ["page", "you"], "Everything happens in your browser. Your letters, your time and your score are not sent anywhere and are gone when you close the page.", "app.js, checks.js", ""],
  ];
  const items = STEPS.map(([title, who, , , text, uses, live], i) => el("li", { className: "glass stop", onclick: () => go(i) },
    el("button", { type: "button", className: "btnless", textContent: title }), el("em", { className: /AI/.test(who) ? "ai" : "", textContent: who }), el("p", { textContent: text }),
    live ? el("p", { className: "live" }, el("b", { textContent: D.demo ? "In the demo" : "In this run" }), live) : null, el("p", { className: "uses", textContent: "Uses: " + uses })));
  $("#stops").append(...items);

  let at = 0;
  const NS = "http://www.w3.org/2000/svg", node = n => document.querySelector(`[data-n="${n}"]`);
  function wires() {
    const box = $("#map").getBoundingClientRect(), svg = $("#wires");
    svg.replaceChildren();
    STEPS[at][2].forEach(([a, b]) => {
      const A = node(a).getBoundingClientRect(), B = node(b).getBoundingClientRect(), mid = r => [r.left - box.left + r.width / 2, r.top - box.top + r.height / 2];
      const [ax, ay] = mid(A), [bx, by] = mid(B), dx = bx - ax, dy = by - ay, bend = Math.abs(dx) > 8 && Math.abs(dy) > 8 ? .16 : 0;
      const d = `M${ax},${ay}Q${(ax + bx) / 2 - dy * bend},${(ay + by) / 2 + dx * bend} ${bx},${by}`;
      ["edge", "core"].forEach(cls => { const q = document.createElementNS(NS, "path"); q.setAttribute("d", d); q.setAttribute("class", cls); svg.append(q); });
    });
  }
  function go(i, scroll) {
    at = Math.max(0, Math.min(STEPS.length - 1, i));
    items.forEach((n, j) => { n.classList.toggle("on", j === at); n.firstChild.setAttribute("aria-current", j === at ? "step" : "false"); });
    document.querySelectorAll(".node").forEach(n => n.classList.toggle("on", STEPS[at][3].includes(n.dataset.n)));
    $("#where").textContent = `Step ${at + 1} of ${STEPS.length}: ${STEPS[at][0]}`;
    $("#prev").disabled = at === 0; $("#next").textContent = at === STEPS.length - 1 ? "Start again" : "Next step";
    wires();
    if (scroll && innerWidth > 1000) { quiet = Date.now() + 900; items[at].scrollIntoView({ block: "center", behavior: "smooth" }); }
  }
  let quiet = 0;
  $("#prev").onclick = () => go(at - 1, true);
  $("#next").onclick = () => go(at === STEPS.length - 1 ? 0 : at + 1, true);
  addEventListener("resize", wires);
  addEventListener("load", wires);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(wires);
  addEventListener("scroll", () => { // on a wide screen the step nearest the middle leads the map
    if (innerWidth <= 1000 || Date.now() < quiet) return;
    const far = n => { const r = n.getBoundingClientRect(); return Math.abs(r.top + r.height / 2 - innerHeight / 2); };
    const near = items.reduce((a, b, i) => far(b) < far(items[a]) ? i : a, 0);
    if (near !== at && $("#steps").getBoundingClientRect().bottom > innerHeight * .4) go(near);
  }, { passive: true });
  go(0);

  /* ---------- when something fails ---------- */
  const every = [...D.rounds, ...D.finals], notes = [...D.log.flatMap(e => e.safety_nets || []), ...D.finals.flatMap(q => [...(q.why.safety_nets || []), ...q.plays.flatMap(y => y.safety_nets || [])])];
  const used = re => re ? notes.filter(n => re.test(n)).length : 0, banned = every.reduce((n, q) => n + (q.why.rejected || []).length, 0), back = D.log.filter(e => e.last_change && e.last_change.verdict === "worse").length;
  const NETS = [
    ["A newspaper is down or says no", ["Use the other papers", "Too few stories? Stop and say so"], "The run counts the stories it left out and says why.", null],
    ["The AI doesn't answer", ["Wait and try again, 6 times", "Ask once more", "Stop, and go on later from the same spot"], "A backup model for the writer can be switched on. It is off here.", used(/asked again|stepped in/)],
    ["A clue isn't true or not fair", ["Go back to its first draft", "Ban that clue", "Plan the puzzle again, up to 6 times"], "The AI must quote the story for every fact in a clue.", banned],
    ["The words don't make a fair puzzle", ["Read more stories", "Allow a looser mix of topics", "Stop. No puzzle is better than a bad one"], "The brief's own rules are never loosened.", used(/read more stories|allowed 2 words/)],
    ["The finished puzzle breaks a rule", ["Throw it away before anyone plays", "Build a new one"], "Plain code checks the grid, the words and the sources.", used(/threw a finished/)],
    ["The player's AI fails", ["Ask once more", "Stop and wait"], "Another AI never takes its place, because that would be a different player.", used(/did not fit the squares/)],
    ["The AI can't explain a bad round", ["Learn from the numbers alone", "Write no new rule"], "The hits and misses are still counted.", used(/numbers only/)],
    ["The spending limit is reached", ["Stop at once", "Go on later without paying twice"], "Every answer is kept on disk.", null],
  ];
  $("#netList").append(...NETS.map(([t, path, note, n]) => el("li", { className: "glass" }, el("h3", { textContent: t }), el("ol", {}, path.map(q => el("li", { textContent: q }))), el("p", { textContent: note }),
    n === null ? null : el("small", { textContent: `${D.demo ? "In the demo" : "In this run"}: ${n ? `needed ${n === 1 ? "once" : n + " times"}` : "never needed"}` }))));

  /* ---------- good and bad results: mirrors newscross/policy.py ---------- */
  const pips = Array.from({ length: 8 }, () => el("i"));
  $("#scorePips").append(...pips);
  function says() {
    const n = +$("#score").value, hard = n < 5, easy = n > 6;
    $("#scoreOut").textContent = n; pips.forEach((q, i) => q.className = i < n ? "x" : "");
    $("#scoreSays").replaceChildren(el("h3", { textContent: hard ? "Too hard" : easy ? "Too easy" : "Just right" }), el("ul", {}, (hard || easy ? [
      `Beliefs: every hit and miss moves them, so the planner picks ${hard ? "easier" : "harder"} words and clues for this reader next time.`,
      `Clue rules: a new rule is taken only if it makes words ${hard ? "easier" : "harder"} for this reader. A rule that pushes the other way is refused.`,
      "Old rules: one whose readers clearly did the opposite of what it promised is dropped at once."] : [
      "Beliefs: the hits and misses confirm them, so they get more certain and move little.",
      "Clue rules: none is taken for this reader. If all three readers are here, none is taken at all.",
      "Old rules: one that promised this gets credit, and stays."]).map(t => el("li", { textContent: t }))));
  }
  $("#score").oninput = says; says();
  const ex = D.log.filter(e => e.last_change);
  $("#examRun").textContent = ex.length ? `${D.demo ? "In the demo" : "In this run"}: ${ex.map(e => `the change after round ${e.round - 1} was ${{ better: "better", worse: "worse, so it went back", "too close to call": "too close to call" }[e.last_change.verdict]}`).join(", ")}.` : "";

  /* ---------- what was picked, and from where ---------- */
  const paper = (t, href) => el("a", { href, target: "_blank", rel: "noopener", textContent: t });
  const rows = (id, list) => $(id).append(el("tbody", {}, list.map(([a, b, src]) => el("tr", {}, el("th", {}, a), el("td", {}, b), el("td", {}, src)))));
  rows("#taken", [
    ["Readers and statistics judge difficulty, not the AI's opinion", "Researchers found that asking an AI how hard a question is works poorly. Letting simulated students answer it, then fitting a statistical model, came close to how real students did.", paper("Take Out Your Calculators, 2026", "https://arxiv.org/abs/2601.09953")],
    ["Small rules, each with its own score", "Rewriting one long prompt again and again loses details. Short separate rules, counted and removed by code, don't.", paper("Agentic Context Engineering", "https://arxiv.org/abs/2510.04618")],
    ["Keep a change only if it holds up", "A change must earn its place, and the older version comes back if it doesn't.", paper("RACE, 2026", "https://arxiv.org/abs/2612.03366")],
  ]);
  rows("#left", [
    ["GEPA and MIPROv2, which rewrite prompts by themselves", "Strong, but they need many scored trial runs. Their own guide says one run can cost hundreds of dollars. Here there are five rounds.", paper("DSPy guide", "https://dspy.ai/current/diving-deeper/choosing-an-optimizer/")],
    ["LangGraph and the Agents SDK", "Good for agents that choose their own next step, or must survive a crash. These steps have a fixed order, and answers kept on disk already let a stopped run go on.", paper("LangGraph docs", "https://docs.langchain.com/oss/python/langgraph/durable-execution")],
    ["Lessons in words only", "An AI can write itself a wrong lesson and believe it. So here a written lesson is only a suggestion until the numbers agree.", paper("Reflexion, 2023", "https://arxiv.org/abs/2303.11366")],
    ["OpenAI's prompt optimizer", "OpenAI closed the evaluation tool behind it in November 2026.", paper("OpenAI docs", "https://developers.openai.com/api/docs/guides/prompt-optimizer")],
  ]);
  const T = D.models, box = $("#models");
  box.append(el("p", { textContent: "The cheapest model is tried first. It makes puzzles from spare days, and a strong model that isn't told who wrote them marks every clue. Only if the marks are too low does the next model get its turn." }));
  if (T && !T.use) box.append(el("p", { textContent: "No model cleared the bar, which was set before the first test and never lowered. The one that came closest was used." }));
  if (T && T.earlier && T.earlier.length) box.append(el("p", { textContent: "After the first test the way clues are written was changed, and the test was run again on the same days." }));
  if (T) box.append(el("div", { className: "scroll" }, el("table", { className: "marks" }, el("thead", {}, el("tr", {}, ["Tried", "Cost of a puzzle", "True to the story", "Fair", "Nice, of 5", ""].map(t => el("th", { textContent: t })))),
    el("tbody", {}, [...(T.earlier || []).map(q => [q, "First test: "]), ...T.steps.map(q => [q, T.earlier && T.earlier.length ? "New clues: " : ""])].map(([q, when]) => el("tr", {}, [when + q.about, "$" + q.usd_per_puzzle.toFixed(3), ...("fair" in q ? [pct(q.true_to_story), pct(q.fair), q.nice] : ["no puzzle", "", ""]), T.steps.includes(q) && q.creator === (T.use || M.creator) ? "Used" : "Not enough"].map(t => el("td", { textContent: t }))))))));
  else box.append(el("p", { textContent: "The marks appear here once that test has been run." }));

  const dl = (id, rows) => $(id).append(...rows.flatMap(([a, b]) => [el("dt", { textContent: a }), el("dd", { textContent: b })]));
  dl("#front", [["Built with", "Plain HTML, CSS and JavaScript. No framework, so any web host can serve it."], ["Server and database", "None. The host only hands over finished files."], ["What it loads", "Its own files, and three typefaces from Google Fonts."],
    ["What it keeps about you", "Nothing. No login, no cookies, no tracking."], ["Admin panel", "There isn't one, because there is nothing on the server to manage. New puzzles arrive as new files."]]);
  dl("#back", [["Built with", "Python 3.10 or newer, standard library only. Nothing to install."], ["Creator", M.creator_model === M.checker_model ? `${M.creator_model} writes, edits, checks and reflects.` : `${M.creator_model} writes and reflects, ${M.editor_model || M.creator_model} edits, ${M.checker_model} checks the facts.`], ["Player", `${M.player_model}, a small and cheap model. It should not know everything.`],
    ["Learning", "Bayesian logistic regression in plain code, with rules written by the AI and tested by code."], ["The key and the bill", "The OpenAI key sits in one file on that computer, never in the code or on this site. Each command stops at a spending limit."]]);

  const SEE = [["Full stories", "yes", "own topic, then taken away", "no", "no"], ["Headlines", "yes", "yes", "no", "only the 8 sources"], ["Clues", "yes", "yes", "yes", "yes"], ["Answers", "yes", "never", "yes", "yes, after you solve"],
    ["How sure the creator was", "yes", "never", "no", "yes"], ["Earlier puzzles", "scores and guesses", "never", "no", "yes"], ["OpenAI key", "to call the API", "to call the API", "no", "never"]];
  $("#see").append(el("thead", {}, el("tr", {}, ["", "Creator", "Player", "Referee", "This website"].map(t => el("th", { textContent: t })))),
    el("tbody", {}, SEE.map(([h, ...r]) => el("tr", {}, el("th", { textContent: h }), r.map(t => el("td", { className: /^(no|never)$/.test(t) ? "no" : "y", textContent: t }))))));

  const all = [...D.finals.map((q, i) => [`Final ${i + 1}`, q]), ...D.rounds.map((q, i) => [`Round ${i + 1}`, q])], COLS = [["grid", "9 by 9"], ["words", "8 words"], ["listed", "No stray words"], ["connected", "All joined"], ["source", "Same-day news"], ["clue", "Clue hides answer"], ["readers", "3 readers"], ["limits", "Miss limits kept"]];
  const tick = v => el("td", { className: v ? "y" : "n", textContent: v ? "✓" : "✕", ariaLabel: v ? "yes" : "no" }), res = all.map(([n, q]) => [n, window.checkPuzzle(q)]);
  $("#ticks").append(el("thead", {}, el("tr", {}, el("th"), COLS.map(([, t]) => el("th", { textContent: t })))), el("tbody", {}, res.map(([n, r]) => el("tr", {}, el("th", { textContent: n }), COLS.map(([c2]) => tick(r[c2]))))));
  const days = D.rounds.map(q => q.puzzle.news_date), fdays = D.finals.map(q => q.puzzle.news_date), prints = new Set(D.log.map(e => e.player_fingerprint));
  const later = !D.finals.length && D.final_days && D.final_days.length ? "later" : false; // their news is not out yet
  const RUN = [["Five rounds were played", D.rounds.length === 5], ["Each round used a different day's news", new Set(days).size === days.length && days.length > 0], ["The log has one entry for every round", D.log.length === D.rounds.length && D.log.every(e => e.changes.length && WHO.every(q => q in e.solved))],
    ["Scores in the log match the recorded plays", D.log.every((e, i) => D.rounds[i].plays.every(q => q.words_solved === e.solved[q.persona]))], ["The player was the same in every round", prints.size === 1], ["There are three final puzzles", D.finals.length === 3 || later],
    ["The final days were not used for learning", later || D.finals.length > 0 && fdays.every(d => !days.includes(d))], ["The final creator was the one after the last round", later || D.finals.length > 0 && D.finals.every(q => q.why.creator_version === D.log.length)]];
  $("#runs").append(...RUN.map(([t, v]) => el("li", {}, el("span", { className: v === "later" ? "" : v ? "y" : "n", textContent: v === "later" ? "…" : v ? "✓" : "✕" }), v === "later" ? t + ": still to come" : t)));
  const marks = [...res.flatMap(([, r]) => COLS.map(([c2]) => r[c2])), ...RUN.map(r => r[1]).filter(v => v !== "later")], bad = marks.filter(v => !v).length;
  $("#checkSum").textContent = `Your browser has just run ${marks.length} checks on the ${plural(all.length, "puzzle")} of this ${D.demo ? "demo " : ""}run. ${bad ? `${bad} failed, marked below.` : "All of them passed."}`;
})();
