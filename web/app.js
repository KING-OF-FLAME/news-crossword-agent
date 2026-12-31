/* Reads one bundled run (data.js, or demo.js before a real run exists). No server, no key, no tracking. */
(() => {
  "use strict";
  const D = window.NEWSCROSS || window.NEWSCROSS_DEMO;
  const $ = s => document.querySelector(s);
  const el = (tag, props = {}, ...kids) => {
    const n = Object.assign(document.createElement(tag), props);
    n.append(...kids.flat().filter(k => k !== null && k !== undefined));
    return n;
  };
  const SVG = (t, a = {}, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", t);
    for (const k in a) n.setAttribute(k, a[k]);
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const picture = id => { const s = SVG("svg", { viewBox: "0 0 160 90", preserveAspectRatio: "xMidYMid slice", "aria-hidden": "true" }); s.append(SVG("use", { href: "#pic-" + id })); return s; };
  const P = {
    sports_fan: { name: "Sports fan", color: "var(--sports)", rule: "Reads the sports pages in full and only headlines elsewhere. Quits after 3 misses in a row.", limit: 3 },
    entertainment_fan: { name: "Film and music fan", color: "var(--ent)", rule: "Reads films and music in full and only headlines elsewhere. Quits after 4 misses in a row.", limit: 4 },
    current_affairs_fan: { name: "Current affairs fan", color: "var(--news)", rule: "Reads politics, business and tech in full, headlines elsewhere. Quits after 6 misses in a row.", limit: 6 },
  };
  const WHO = Object.keys(P);
  const BASIS = { memory: "remembered it from a story", headline: "remembered a headline", letters: "worked it out from crossing letters", general: "used general knowledge", none: "had no idea" };
  const day = d => /^\d{4}-/.test(d) ? new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" }) : d;
  const short = d => /^\d{4}-/.test(d) ? new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : d;
  const pct = x => Math.round(x * 100) + "%";
  const calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cellsOf = w => [...w.answer].map((_, i) => w.direction === "across" ? [w.row - 1, w.col - 1 + i] : [w.row - 1 + i, w.col - 1]);
  const key = (r, c) => r * 9 + c;
  const keysOf = w => cellsOf(w).map(([r, c]) => key(r, c));
  const verdict = n => n > 6 ? "too easy" : n < 5 ? "too hard" : "just right";
  const KINDS = { "own topic, in a headline": "Their topic, in a headline", "own topic": "Their topic, inside a story", "other topic, in a headline": "Another topic, in a headline", "other topic, article only": "Another topic, inside a story" };
  const human = t => t.replace(/^Belief changed, (.+), (easy|medium|hard) clue: /, (_, k, l) => `${KINDS[k] || k}, ${l} clue: `).replace(/\b(sports_fan|entertainment_fan|current_affairs_fan)\b/g, k => P[k].name).replace(/->/g, "to");

  const puzzles = [
    ...D.finals.map((x, i) => ({ ...x, label: `Final ${i + 1}, news of ${short(x.puzzle.news_date)}` })),
    ...D.rounds.map((x, i) => ({ ...x, label: `Round ${i + 1}, news of ${short(x.puzzle.news_date)}` })),
  ];
  if (!D.finals.length) puzzles.reverse(); // until the finals are there, open with what it made last
  if (!puzzles.length) return;
  if (D.demo) { $("#demoNote").hidden = false; $("#demoNote").textContent = "Demo data: the news here is made up and the readers are simple stand-ins. Real results come next."; }

  /* ---------- final puzzles that are still to come: their news has not been printed yet ---------- */
  const soon = D.final_days || [];
  if (soon.length) {
    const ready = new Date(soon[soon.length - 1] + "T00:00:00"); ready.setDate(ready.getDate() + 1);
    const when = ready.toLocaleDateString("en-IN", { day: "numeric", month: "long" }), list = soon.map(short), last = list.pop();
    $("#soon").hidden = false;
    $("#soon").append(el("b", { textContent: `${D.finals.length ? "More" : "The"} final puzzles come on ${when}. ` }), `They are made from the news of ${list.length ? list.join(", ") + " and " + last : last}, days the creator has not seen. It has stopped learning and gets one try at each.`);
  }

  /* ---------- opening scene: one real round, told in four steps ---------- */
  (() => {
    const x = D.rounds[0] || D.finals[0], p = x.puzzle, log = D.log.find(e => e.round === 1) || D.log[0];
    const byId = Object.fromEntries(p.words.map(w => [w.id, w])), cells = {}, first = {};
    const story = (w, i) => first[w.id] = el("section", { className: "story" }, i === 1 || i === 6 ? picture(["sports", "entertainment", "current_affairs"].includes(w.topic) ? w.topic : "current_affairs") : null,
      el("h3", {}, el("span", { textContent: w.source.title })), el("div", { className: "lines" }));
    const all = p.words.map(story);
    $("#paper").append(el("div", { className: "mast" }, el("b", { textContent: "Morning Paper" }), el("span", { textContent: day(p.news_date) })),
      el("div", { className: "front" }, el("div", { className: "col" }, all.slice(0, 4)), el("div", { className: "col" }, all.slice(4)), el("div", { className: "plates" }, ["sports", "entertainment", "current_affairs"].map(picture))));
    p.grid.forEach((row, r) => [...row].forEach((ch, c) => {
      const n = el("div", { className: ch === "#" ? "cell" : "cell on" });
      if (ch !== "#") { const b = el("b", { textContent: ch }); n.append(b); cells[key(r, c)] = { n, b }; }
      $("#heroBoard").append(n);
    }));
    const tally = {};
    WHO.forEach(k => { const out = el("output", { textContent: "" }), pips = Array.from({ length: 8 }, () => el("i")); tally[k] = { out, pips };
      $("#heroTally").append(el("div", { className: "lit-" + k }, el("span", { textContent: P[k].name.replace(" fan", "") }), el("div", { className: "pips" }, pips), out)); });

    const lines = [];
    if (log) {
      WHO.forEach(k => lines.push(el("p", {}, el("b", { textContent: `${P[k].name}: ${log.solved[k]}. ` }), verdict(log.solved[k])[0].toUpperCase() + verdict(log.solved[k]).slice(1) + ".")));
      const moved = Object.keys(log.beliefs_after).map(k => [k, log.beliefs_after[k] - log.beliefs_before[k]]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
      if (moved && Math.abs(moved[1]) >= .01) {
        const lv = moved[0].match(/(easy|medium|hard) clue/)[1];
        lines.push(el("p", {}, `${moved[1] > 0 ? "Readers did better" : "Readers did worse"} on ${lv} clues than I thought. I expected ${pct(log.beliefs_before[moved[0]])}, now I say ${pct(log.beliefs_after[moved[0]])}.`));
      }
      lines.push(el("p", {}, el("b", { textContent: "Next puzzle: " }), WHO.reduce((s, k) => s + log.solved[k], 0) > 18 ? "make it harder." : WHO.reduce((s, k) => s + log.solved[k], 0) < 15 ? "make it easier." : "keep it about here."));
    }
    $("#note").append(...lines);

    const STEPS = [
      ["It reads one day's news", "Only stories dated to that day. Each one could give a word."],
      ["It builds the puzzle", "Eight words that cross, each with a clue, each taken from a story it read."],
      ["Three readers try it", "All AI, each with their own taste and patience. The yellow boxes are the goal: 5 or 6 words of 8."],
      ["It learns from them", "It compares the scores with what it expected, corrects itself and writes the next puzzle."],
    ];
    const btns = STEPS.map(([t, s], i) => el("button", { type: "button", onclick: () => { stop(); go(i, false); label(); } }, el("b", { textContent: t }), el("span", { textContent: s })));
    $("#steps").append(...btns.map(b => el("li", {}, b)));

    let timers = [], at = -1, playing = false;
    const later = (f, ms) => timers.push(setTimeout(f, ms));
    const clear = () => { timers.forEach(clearTimeout); timers = []; };
    function paint(k, ids) {
      for (const c in cells) cells[c].n.className = "cell on";
      ids.forEach(id => keysOf(byId[id]).forEach(c => cells[c].n.className = "cell on lit lit-" + k));
    }
    function score(k, n) { tally[k].pips.forEach((q, i) => q.className = i < n ? "x" : ""); tally[k].out.textContent = n; }
    function letters(on, fly) {
      const taken = {};
      p.words.forEach((w, i) => {
        const h = first[w.id].getBoundingClientRect();
        keysOf(w).forEach((c, j) => {
          if (taken[c]) return; taken[c] = 1;
          const { n, b } = cells[c], r = n.getBoundingClientRect();
          b.style.setProperty("--d", on && fly ? i * 260 + j * 45 + "ms" : "0ms");
          b.style.opacity = on ? 1 : 0;
          b.style.transform = on ? "none" : `translate(${h.left + 20 + j * 12 - r.left}px,${h.top + 14 - r.top}px) scale(.7)`;
        });
      });
    }
    function go(i, auto) {
      clear(); at = i;
      btns.forEach((b, j) => { b.parentNode.className = i === j ? "on" : ""; b.setAttribute("aria-current", i === j ? "step" : "false"); });
      $("#note").className = "note" + (i === 3 ? " on" : "");
      const full = i > 2;
      WHO.forEach(k => { const y = x.plays.find(q => q.persona === k); if (full) score(k, y.words_solved); else { score(k, 0); tally[k].out.textContent = ""; } });
      paint("", []);
      const live = !calm;
      p.words.forEach((w, j) => { if (i === 0 && live) { first[w.id].className = "story"; later(() => first[w.id].className = "story hit", 250 + j * 230); } else first[w.id].className = "story" + (i < 2 ? " hit" : ""); });
      let len = 2600;
      if (i === 0) letters(false);
      if (i === 1) { if (live) { letters(false); void $("#slab").offsetWidth; later(() => letters(true, true), 60); } else letters(true); len = 4300; }
      if (i > 1) letters(true);
      if (i === 2) {
        let t = 300;
        WHO.forEach(k => {
          const y = x.plays.find(q => q.persona === k), got = [];
          if (!live) return score(k, y.words_solved);
          later(() => { paint(k, []); score(k, 0); }, t); t += 250;
          y.moves.forEach(m => { later(() => { if (m.right) { got.push(m.word); paint(k, got); score(k, got.length); } else { paint(k, got); keysOf(byId[m.word]).forEach(c => { if (!cells[c].n.classList.contains("lit")) cells[c].n.className = "cell on bad"; }); } }, t); t += 330; });
          t += 500;
        });
        later(() => paint("", []), t); len = t + 300;
      }
      if (auto) later(() => { if (i < 3) go(i + 1, true); else stop(); }, i === 3 ? 400 : len);
    }
    function start() { playing = true; label(); go(at >= 3 || at < 0 ? 0 : at, true); }
    const label = () => $("#heroPlay").textContent = playing ? "Pause" : at === 3 ? "Show me again" : "Continue";
    function stop() { playing = false; clear(); label(); }
    $("#heroPlay").onclick = () => playing ? stop() : start();
    addEventListener("resize", () => { if (at === 0) letters(false); });
    if (calm) { go(1, false); stop(); } else start();
  })();

  /* ---------- play ---------- */
  const G = {};
  const options = (sel, f) => { sel.append(...puzzles.map((p, i) => el("option", { value: i, textContent: p.label }))); sel.onchange = () => f(+sel.value); f(0); };
  function startPuzzle(i) {
    const p = puzzles[i].puzzle;
    Object.assign(G, { i, p, plays: puzzles[i].plays, letters: {}, solved: new Set(), shown: new Set(), given: new Set(), word: p.words[0], pos: 0, cells: {} });
    Object.assign(G, { helped: new Set(), turns: 0, time: 0, running: false, over: false });
    $("#clock").textContent = "0:00"; $("#toolStatus").textContent = "";
    const nums = Object.fromEntries(p.words.map(w => [key(w.row - 1, w.col - 1), parseInt(w.id)])), board = $("#board");
    board.replaceChildren(...p.grid.flatMap((row, r) => [...row].map((ch, c) => {
      if (ch === "#") return el("div", { className: "cell" });
      const n = el("button", { type: "button", className: "cell on", onclick: () => tap(r, c), tabIndex: -1 });
      n.dataset.n = nums[key(r, c)] || "";
      return G.cells[key(r, c)] = n;
    })));
    $("#playStatus").textContent = "Tap a clue or a square and type.";
    draw(); drawRace();
  }
  const done = w => G.solved.has(w.id) || G.shown.has(w.id);
  const isLocked = k => G.given.has(k) || G.p.words.some(w => done(w) && keysOf(w).includes(k));
  const wordsAt = k => G.p.words.filter(w => keysOf(w).includes(k));
  const focus = () => $("#kb").focus({ preventScroll: true });
  function tap(r, c) {
    const k = key(r, c), here = wordsAt(k);
    if (here.includes(G.word) && here.length > 1 && keysOf(G.word)[G.pos] === k) G.word = here.find(w => w !== G.word);
    else if (!here.includes(G.word)) G.word = here[0];
    G.pos = keysOf(G.word).indexOf(k);
    draw(); focus();
  }
  const firstGap = w => Math.max(0, keysOf(w).findIndex(k => !G.letters[k]));
  function choose(w) { G.word = w; G.pos = firstGap(w); draw(); focus(); }
  function draw() {
    const ks = keysOf(G.word), cur = ks[G.pos];
    for (const k in G.cells) {
      const n = G.cells[k], ch = G.letters[k] || "";
      n.className = "cell on" + (isLocked(+k) ? " ok" : ks.includes(+k) ? " word" : "") + (+k === cur ? " cur" : "");
      n.replaceChildren(...(n.dataset.n ? [el("small", { textContent: n.dataset.n })] : []), ch);
      n.setAttribute("aria-label", ch || "empty square");
    }
    $("#now").replaceChildren(el("b", { textContent: G.word.id }), el("span", { textContent: `${G.word.clue} (${G.word.answer.length})` }));
    $("#clues").replaceChildren(...["across", "down"].map(d => el("div", {}, el("h3", { textContent: d === "across" ? "Across" : "Down" }),
      G.p.words.filter(w => w.direction === d).flatMap(w => {
        const b = el("button", { type: "button", className: "clue" + (done(w) ? " done" : ""), onclick: () => choose(w) },
          el("b", { textContent: parseInt(w.id) }), el("span", {}, w.clue + " ", el("i", { textContent: `(${w.answer.length})` })));
        b.setAttribute("aria-pressed", w === G.word);
        if (!done(w)) return [b];
        const got = G.plays.filter(x => x.moves.some(m => m.word === w.id && m.right)).map(x => x.persona);
        return [b, el("div", { className: "cut" }, D.demo ? el("b", { textContent: w.source.title }) : el("a", { href: w.source.url, target: "_blank", rel: "noopener", textContent: w.source.title }),
          why(w), el("p", {}, got.length ? got.map(k => el("span", { className: "lit-" + k }, el("i", { className: "dot" }), P[k].name + " got it")) : "None of the three readers got this one."))];
      }))));
  }
  /* why the creator chose this clue, and whether its bet on each reader came true */
  function why(w) {
    const k = puzzles[G.i].why.words[w.id];
    const lines = WHO.map(p => { const hit = G.plays.find(x => x.persona === p).moves.some(m => m.word === w.id && m.right); return el("li", { className: "lit-" + p }, el("i", { className: "dot" }), `${P[p].name}: ${pct(k.expected[p])} likely, ${hit ? "got it" : "missed it"}`); });
    return el("details", { open: G.openWhy === w.id, ontoggle: e => { if (e.target.open) G.openWhy = w.id; else if (G.openWhy === w.id) G.openWhy = null; } }, el("summary", { textContent: "Why this clue?" }),
      el("div", { textContent: `The creator picked its ${k.level} clue. The word was ${k.in_headline ? "in a headline that day" : "only inside the story"} and crosses ${k.crossings} other ${k.crossings === 1 ? "word" : "words"}. Its bet before anyone played:` }), el("ul", {}, lines), k.draft && k.draft !== w.clue ? el("div", { textContent: `Its first draft was “${k.draft}”.` }) : "");
  }

  /* race: every time you finish or miss a word, the reader makes their next real move from the recorded play */
  const rival = () => G.plays.find(x => x.persona === $("#rival").value);
  function drawRace(note) {
    const r = rival(), box = $("#race");
    if (!r) return box.replaceChildren(el("span", { textContent: "Pick a reader to play against. They move when you do." }));
    const past = r.moves.slice(0, G.turns), n = past.filter(m => m.right).length, last = past[past.length - 1];
    const row = (name, k, cls) => { const d = el("div", { className: cls }, el("span", { textContent: name }), el("div", { className: "pips" }, Array.from({ length: 8 }, (_, i) => el("i", { className: i < k ? "x" : "" }))), el("b", { textContent: k })); return d; };
    box.replaceChildren(row("You", G.solved.size, "you"), row(P[r.persona].name, n, "lit-" + r.persona),
      el("span", { textContent: G.over ? (G.solved.size > r.words_solved ? "You won." : G.solved.size < r.words_solved ? `${P[r.persona].name} won.` : "A draw.") : !last ? "Your move." : G.turns >= r.moves.length ? (r.gave_up ? "They gave up." : "They are done.") : `${last.word}: they ${last.right ? "got it" : "missed"}.` }));
  }
  const clock = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  setInterval(() => { if (G.running && !document.hidden) $("#clock").textContent = clock(++G.time); }, 1000);
  function turn() {
    G.turns++;
    if (G.p.words.every(done)) { G.over = true; G.running = false; const r = rival(); if (r) G.turns = r.moves.length; }
    drawRace();
  }

  function type(ch) {
    if (!G.over) G.running = true;
    const ks = keysOf(G.word);
    if (!isLocked(ks[G.pos])) G.letters[ks[G.pos]] = ch;
    if (G.pos < ks.length - 1) G.pos++;
    draw();
    if (ks.every(k => G.letters[k])) checkWord(true);
  }
  function back() {
    const ks = keysOf(G.word);
    if ((!G.letters[ks[G.pos]] || isLocked(ks[G.pos])) && G.pos > 0) G.pos--;
    if (!isLocked(ks[G.pos])) delete G.letters[ks[G.pos]];
    draw();
  }
  function checkWord(quiet) {
    const w = G.word, ks = keysOf(w), got = ks.map(k => G.letters[k] || "").join("");
    if (got === w.answer) { if (!done(w)) G.solved.add(w.id); finishWord(`${w.answer} is right.`); }
    else if (!quiet) {
      $("#playStatus").textContent = got.length < w.answer.length ? "Some letters are still missing." : "Not this one. Look at the clue again.";
      if (got.length === w.answer.length) turn();
      ks.forEach(k => { const n = G.cells[k]; if (!isLocked(k)) { n.classList.add("no"); setTimeout(() => n.classList.remove("no"), 500); } });
    } else $("#playStatus").textContent = "All filled in, but it is not the answer yet.";
  }
  function finishWord(msg) {
    G.p.words.forEach(w => { if (!done(w) && keysOf(w).every((k, i) => G.letters[k] === w.answer[i])) G.solved.add(w.id); }); // crossings can complete a word
    turn();
    const left = G.p.words.filter(w => !done(w));
    if (left.length) { $("#playStatus").textContent = `${msg} ${left.length} to go.`; G.word = left[0]; G.pos = firstGap(left[0]); }
    else $("#playStatus").textContent = `Finished. You solved ${G.solved.size} of 8. ` + G.plays.map(x => `${P[x.persona].name}: ${x.words_solved}`).join(", ") + ".";
    draw();
  }
  $("#kb").addEventListener("input", e => { const s = e.target.value.toUpperCase().replace(/[^A-Z]/g, ""); e.target.value = ""; [...s].forEach(type); });
  $("#kb").addEventListener("keydown", e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const ks = keysOf(G.word), step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (e.key === "Backspace") back();
    else if (e.key === "Enter") checkWord();
    else if (step) {
      if ((e.key === "ArrowLeft" || e.key === "ArrowRight") !== (G.word.direction === "across")) {
        const k = ks[G.pos], o = wordsAt(k).find(w => w !== G.word);
        if (o) { G.word = o; G.pos = keysOf(o).indexOf(k); }
      } else G.pos = Math.min(ks.length - 1, Math.max(0, G.pos + step));
      draw();
    } else return;
    e.preventDefault();
  });
  $("#check").onclick = () => { checkWord(); focus(); };
  $("#hint").onclick = () => {
    const w = G.word, ks = keysOf(w), i = ks.findIndex((k, j) => G.letters[k] !== w.answer[j]);
    if (i < 0) return;
    G.letters[ks[i]] = w.answer[i]; G.given.add(ks[i]); G.helped.add(w.id); if (!G.over) G.running = true; G.pos = Math.min(ks.length - 1, i + 1); draw();
    $("#playStatus").textContent = `Letter ${i + 1} is ${w.answer[i]}.`;
    if (ks.every((k, j) => G.letters[k] === w.answer[j])) checkWord(true);
    focus();
  };
  $("#reveal").onclick = () => { const w = G.word; if (done(w)) return; G.shown.add(w.id); keysOf(w).forEach((k, i) => G.letters[k] = w.answer[i]); finishWord(`The answer was ${w.answer}.`); };
  $("#clear").onclick = () => startPuzzle(G.i);
  $("#rival").append(el("option", { value: "", textContent: "nobody" }), ...WHO.map(k => el("option", { value: k, textContent: P[k].name })));
  $("#rival").onchange = () => startPuzzle(G.i);

  const say = t => $("#toolStatus").textContent = t;
  $("#share").onclick = async () => {
    const left = G.p.words.filter(w => !done(w)).length;
    if (left) return say(`Finish the puzzle first. ${left} to go.`);
    const marks = G.p.words.map(w => G.shown.has(w.id) ? "⬜" : G.helped.has(w.id) ? "🟨" : "🟩").join(""), site = /^https?:/.test(location.href) ? "\n" + location.origin + location.pathname : "";
    const text = `News crossword, ${day(G.p.news_date)}\n${marks} ${G.solved.size} of 8 in ${clock(G.time)}\n${G.plays.map(x => `${P[x.persona].name} ${x.words_solved}`).join(", ")}${site}`;
    try {
      if (navigator.share && matchMedia("(pointer: coarse)").matches) { await navigator.share({ text }); return say("Shared."); }
      await navigator.clipboard.writeText(text); say("Copied. Paste it anywhere. It gives no answers away.");
    } catch (e) { if (e && e.name === "AbortError") return say(""); $("#toolStatus").replaceChildren("Copy this: ", el("textarea", { value: text, readOnly: true, rows: 5, ariaLabel: "Your result", onfocus: ev => ev.target.select() })); }
  };
  $("#save").onclick = () => {
    const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(G.p, null, 1)], { type: "application/json" })), download: G.p.puzzle_id + ".json" });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    say(`${G.p.puzzle_id}.json has the answers and how each reader played.`);
  };
  function sheet() {
    const nums = Object.fromEntries(G.p.words.map(w => [key(w.row - 1, w.col - 1), parseInt(w.id)]));
    $("#printed").replaceChildren(el("h1", { textContent: "News crossword" }), el("p", { textContent: `Every answer was in the news of ${day(G.p.news_date)}.` + (D.demo ? " Demo puzzle, the news is made up." : "") }),
      el("div", { className: "pgrid" }, G.p.grid.flatMap((row, r) => [...row].map((ch, c) => el("div", { className: ch === "#" ? "" : "on", textContent: ch === "#" ? "" : nums[key(r, c)] || "" })))),
      el("div", { className: "pclues" }, ["across", "down"].map(d => el("div", {}, el("h2", { textContent: d === "across" ? "Across" : "Down" }), G.p.words.filter(w => w.direction === d).map(w => el("p", {}, el("b", { textContent: parseInt(w.id) + " " }), `${w.clue} (${w.answer.length})`))))));
  }
  addEventListener("beforeprint", sheet);
  $("#print").onclick = () => { sheet(); window.print(); };

  /* ---------- the three readers ---------- */
  const W = { t: null };
  function stopWatch() { clearInterval(W.t); W.t = null; $("#playPause").textContent = "Play"; }
  function startWatch(i) { stopWatch(); W.x = puzzles[i]; $("#step").max = Math.max(...W.x.plays.map(p => p.moves.length)); $("#step").value = $("#step").max; drawWatch(); }
  function drawWatch() {
    const n = +$("#step").value, p = W.x.puzzle, byId = Object.fromEntries(p.words.map(w => [w.id, w]));
    $("#stepLabel").textContent = n ? `After move ${n} of ${$("#step").max}` : "Before the first move";
    $("#trio").replaceChildren(...W.x.plays.map(play => {
      const who = P[play.persona], past = play.moves.slice(0, n), last = past[past.length - 1], over = n >= play.moves.length, lit = {}, bad = new Set();
      past.filter(m => m.right).forEach(m => keysOf(byId[m.word]).forEach((k, i) => lit[k] = byId[m.word].answer[i]));
      if (last && !last.right) keysOf(byId[last.word]).forEach(k => bad.add(k));
      let streak = 0; past.forEach(m => streak = m.right ? 0 : streak + 1);
      const said = el("div", { className: "said" });
      if (!last) said.append(el("strong", { textContent: "Has read the paper and put it away." }));
      else said.append(el("strong", {}, `${last.word}: ${last.guess || "no answer"} `, el("span", { className: last.right ? "yes" : "nope", textContent: last.right ? "✓ right" : "✕ wrong" })),
        el("em", { textContent: byId[last.word].clue }), el("small", { textContent: `Says they ${BASIS[last.basis] || "guessed"}.` + (over ? (play.gave_up ? " Then gave up." : " Then stopped, puzzle over.") : "") }));
      return el("div", { className: "seat" }, el("div", { className: "under", ariaHidden: "true" }, picture(play.persona.replace("_fan", ""))), el("article", { className: "glass reader lit-" + play.persona },
        el("header", {}, el("h3", { textContent: who.name }), el("span", { className: "score", textContent: past.filter(m => m.right).length, ariaLabel: `${past.filter(m => m.right).length} of 8 solved` })),
        el("p", { className: "rule", textContent: who.rule }),
        el("div", { className: "board" }, p.grid.flatMap((row, r) => [...row].map((ch, c) => { const k = key(r, c); return el("div", { className: ch === "#" ? "cell" : `cell on lit-${play.persona}${lit[k] ? " lit" : bad.has(k) ? " bad" : ""}`, textContent: lit[k] || "" }); }))),
        said, el("div", { className: "lives" }, "Misses in a row", Array.from({ length: who.limit }, (_, i) => el("i", { className: i < streak ? "x" : "" }))),
        el("details", {}, el("summary", { textContent: "Every guess" }), el("ol", {}, play.moves.map(m => el("li", {}, `${m.word} ${m.guess || "no answer"} `, el("span", { className: m.right ? "yes" : "nope", textContent: m.right ? "✓" : "✕" })))))));
    }));
  }
  $("#step").oninput = () => { stopWatch(); drawWatch(); };
  $("#playPause").onclick = () => {
    if (W.t) return stopWatch();
    const s = $("#step");
    if (+s.value >= +s.max) s.value = 0; else s.value = +s.value + 1;
    drawWatch(); $("#playPause").textContent = "Pause";
    W.t = setInterval(() => { s.value = +s.value + 1; drawWatch(); if (+s.value >= +s.max) stopWatch(); }, 1500);
  };

  /* ---------- learning ---------- */
  const tip = $("#tip");
  function showTip(e, nodes) {
    tip.replaceChildren(...nodes); tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.min(innerWidth - r.width - 8, Math.max(8, e.clientX + 16)) + "px";
    tip.style.top = Math.max(8, e.clientY - r.height - 14) + "px";
  }
  const table = (head, rows) => el("table", {}, el("thead", {}, el("tr", {}, head.map(h => el("th", { textContent: h })))), el("tbody", {}, rows.map(r => el("tr", {}, r.map(c => el("td", { textContent: c }))))));
  const legend = () => WHO.map(k => el("span", { className: "lit-" + k }, el("i", { className: "dot" }), P[k].name));
  let round = D.log.length - 1;
  const pts = [...D.log.map(e => ({ a: `Round ${e.round}`, day: e.news_date, solved: e.solved })),
    ...D.finals.map((x, i) => ({ a: `Final ${i + 1}`, day: x.puzzle.news_date, solved: Object.fromEntries(x.plays.map(p => [p.persona, p.words_solved])) }))];
  function drawChart() {
    const box = $("#chart"), Wd = Math.max(300, box.clientWidth || 1100), small = Wd < 620, H = small ? 300 : 380, L = 30, R = 6, T = 12, B = 54, n1 = D.log.length;
    const step = (Wd - L - R) / pts.length, x = i => L + step * (i + .5), y = v => T + (8.4 - v) * (H - T - B) / 8.4;
    const s = SVG("svg", { viewBox: `0 0 ${Wd} ${H}`, role: "img", "aria-label": "Words solved by each reader in every round and final puzzle. The table below has the same numbers." });
    pts.forEach((p, i) => { if (i >= n1) return; const h = SVG("rect", { x: x(i) - step / 2, y: 0, width: step, height: H, rx: 12, class: "pickme" + (i === round ? " sel" : "") }); s.append(h); });
    s.append(SVG("rect", { x: L, y: y(6.5), width: Wd - L - R, height: y(4.5) - y(6.5), rx: 6, fill: "#ffd23f", opacity: .62 }));
    [0, 2, 4, 6, 8].forEach(v => s.append(SVG("line", { x1: L, x2: Wd - R, y1: y(v), y2: y(v), stroke: "#0b2429", opacity: v ? .13 : .5 }), SVG("text", { x: L - 10, y: y(v) + 5, "text-anchor": "end" }, v)));
    if (D.finals.length && n1) s.append(SVG("line", { x1: L + step * n1, x2: L + step * n1, y1: T, y2: H - 6, stroke: "#0b2429", opacity: .4, "stroke-dasharray": "3 5" }));
    const gap = small ? 7 : 13;
    WHO.forEach((k, j) => {
      const px = i => x(i) + (j - 1) * gap, line = (a, b) => b - a > 1 && s.append(SVG("polyline", { points: pts.slice(a, b).map((p, i) => `${px(i + a)},${y(p.solved[k])}`).join(" "), fill: "none", stroke: P[k].color, "stroke-width": 2.5, "stroke-linejoin": "round", opacity: .55 }));
      line(0, n1); line(n1, pts.length);
      pts.forEach((p, i) => s.append(SVG("circle", { cx: px(i), cy: y(p.solved[k]), r: small ? 6 : 8, fill: P[k].color, stroke: "#fff", "stroke-width": 2 })));
    });
    pts.forEach((p, i) => {
      s.append(SVG("text", { x: x(i), y: H - 28, "text-anchor": "middle", class: "strong" }, small ? p.a.replace("Round ", "R").replace("Final ", "F") : p.a), SVG("text", { x: x(i), y: H - 9, "text-anchor": "middle", style: small ? "font-size:10.5px" : "" }, small ? short(p.day).replace(/ \w+$/, m => m.slice(0, 4)) : short(p.day)));
      const hit = SVG("rect", { x: x(i) - step / 2, y: 0, width: step, height: H, fill: "transparent", style: i < n1 ? "cursor:pointer" : "" });
      hit.addEventListener("pointermove", e => showTip(e, [el("b", { textContent: `${p.a}, ${day(p.day)}` }), ...WHO.map(k => el("div", { textContent: `${P[k].name}: ${p.solved[k]} of 8` }))]));
      hit.addEventListener("pointerleave", () => tip.hidden = true);
      if (i < n1) hit.addEventListener("click", () => { round = i; drawChart(); drawRound(); });
      s.append(hit);
    });
    box.replaceChildren(s);
  }
  function drawRound() {
    const e = D.log[round]; if (!e) return;
    const pick = el("select", { id: "roundPick", ariaLabel: "Choose a round", onchange: ev => { round = +ev.target.value; drawChart(); drawRound(); } }, D.log.map((l, i) => el("option", { value: i, textContent: `Round ${l.round}`, selected: i === round })));
    const list = xs => el("ul", {}, xs.map(t => el("li", { textContent: human(t) })));
    $("#roundCard").replaceChildren(...[el("h3", { textContent: `Its notes after the news of ${short(e.news_date)}` }), pick, el("h4", { textContent: "What it saw" }), list(e.diagnosis), el("h4", { textContent: "What it changed" }), list(e.changes),
      e.refused && e.refused.length ? [el("h4", { textContent: "What it chose not to change" }), list(e.refused)] : null,
      e.last_change ? [el("h4", { textContent: `Did the change after round ${e.round - 1} help?` }), el("p", { textContent: { better: "Yes. It predicted this round better than the version before it, so it stays.", worse: "No. It predicted this round worse than the version before it, so the creator went back and took a smaller step.", "too close to call": "Too close to call on 24 guesses, so it stays and the creator keeps learning." }[e.last_change.verdict] })] : null,
      e.safety_nets && e.safety_nets.length ? [el("h4", { textContent: "Safety nets it needed" }), list(e.safety_nets)] : null].flat().filter(Boolean));
    $("#beliefs").replaceChildren(el("h3", { textContent: "How likely a reader is to get a word" }), el("p", { textContent: "This is what the creator believes, and what it plans every puzzle with. The black line marks where the belief stood before this round." }),
      el("div", { className: "bel" }, Object.entries(KINDS).map(([k, t]) => el("div", {}, el("h4", { textContent: t }), ["easy", "medium", "hard"].map(l => {
        const v = e.beliefs_after[`${k}, ${l} clue`], b = e.beliefs_before[`${k}, ${l} clue`], i = el("i"), u = el("u");
        i.style.width = pct(v); u.style.left = pct(b);
        return el("div", { className: "bar" }, el("span", { textContent: l[0].toUpperCase() + l.slice(1) }), el("div", {}, i, u), el("span", { textContent: pct(v) === pct(b) ? pct(v) : `${pct(b)} to ${pct(v)}` }));
      })))));
  }
  function drawRules() {
    if (!D.rules.length && !D.retired.length) return;
    const item = (r, gone) => el("li", { className: "glass" + (gone ? " gone" : "") }, el("p", { textContent: human(r.rule) }),
      el("small", { textContent: `Written after round ${r.added_after_round}, to make words ${r.aim} for ${r.who === "everyone" ? "everyone" : "the " + P[r.who].name.toLowerCase()}. ` + (gone ? `Dropped: ${human(r.reason)}.` : r.tested ? `Held up in ${r.held} of ${r.tested} rounds since.` : "Not tested yet.") }));
    $("#rules").append(el("div", { className: "rules" }, el("h3", { textContent: "Rules it wrote for itself" }), el("ul", {}, D.rules.map(r => item(r)), D.retired.map(r => item(r, true)))));
  }

  /* ---------- proof ---------- */
  const ARM = { first: ["Before learning", "The first creator, with common-sense guesses"], learned: ["After learning", "The same creator after its rounds"], learned_no_rules: ["Without its own rules", "Learned beliefs only, to see which part did the work"] };
  function drawProof() {
    const c = D.compare, box = $("#proofBody");
    if (!c) return box.append(el("h2", { textContent: "Did it really improve? The fair test is still to come" }), el("p", { textContent: "The scores above come from different days, so a better one could be luck. The fair test puts the first creator and the learned one on the same unseen news, with the same readers. Its result goes here, whatever it says." }));
    const f = c.arms.first, l = c.arms.learned, v = l && l.against_first, up = l.on_target - f.on_target;
    const far = n => n < 5 ? 5 - n : n > 6 ? n - 6 : 0, days = [...new Set(c.rows.map(r => r.day))].map(day => {
      const gap = a => { const r = c.rows.find(q => q.day === day && q.arm === a); return r && WHO.reduce((t, k) => t + r.solved[k].reduce((x, n) => x + far(n), 0), 0); };
      return { day, by: gap("first") - gap("learned") };
    }).filter(d => !isNaN(d.by)), won = days.filter(d => d.by > 0), lost = days.filter(d => d.by < 0), open = (c.unfinished || []).length;
    const say = list => list.map(d => short(d.day)).join(" and ");
    box.append(el("h2", { textContent: open || (won.length && lost.length) ? "Did it really improve? Not proven" : up > .005 ? `After learning, ${pct(l.on_target)} of plays hit the goal. Before, ${pct(f.on_target)}.` : `Learning did not raise the hit rate: ${pct(l.on_target)} after, ${pct(f.on_target)} before.` }),
      el("p", { textContent: "Every round uses different news, so a better score there could be luck. This is the fair test: the untouched first creator and the learned one each make puzzles from the same days, which neither has seen, for the same readers. Every square below is one play." }),
      ...(won.length && lost.length ? [el("p", { textContent: `The learned creator came closer to the goal with the news of ${say(won)}, and landed further away with the news of ${say(lost)}.` })] : []),
      ...(open ? [el("p", { textContent: `This test is not finished. It stopped at its own spending limit before ${c.unfinished.map(([d, a]) => `“${ARM[a][0].toLowerCase()}” could play the news of ${short(d)}`).join(", and before ")}. So that version is only in the table below.` })] : []),
      el("div", { className: "legend" }, legend()),
      el("div", { className: "dist" }, Object.keys(ARM).filter(a => c.arms[a]).map(a => {
        const s = c.arms[a], bins = Array.from({ length: 9 }, () => []);
        c.rows.filter(r => r.arm === a).forEach(r => WHO.forEach(k => r.solved[k].forEach(n => bins[n].push(k))));
        bins.forEach(b => b.sort((p, q) => WHO.indexOf(p) - WHO.indexOf(q)));
        const g = el("div", { className: "cols9" }, bins.map((b, n) => el("div", { className: n === 5 || n === 6 ? "hit" : "" }, b.map(k => el("i", { className: "lit-" + k })))));
        g.setAttribute("role", "img"); g.setAttribute("aria-label", "Plays by words solved. " + bins.map((b, n) => `${n}: ${b.length}`).join(", "));
        return el("div", { className: "arm" }, el("div", {}, el("div", { className: "pc", textContent: pct(s.on_target) }), el("h3", { textContent: ARM[a][0] }), el("p", { textContent: `${ARM[a][1]}. Average ${s.average_solved} words.` })), g);
      }), el("div", { className: "arm axis" }, el("p", { textContent: "Words solved, of 8" }), el("div", { className: "cols9" }, Array.from({ length: 9 }, (_, n) => el("div", { className: n === 5 || n === 6 ? "hit" : "", textContent: n }))))));
    if (v) box.append(el("p", { textContent: `Per reader and day, the learned creator landed on average ${Math.abs(v.closer_by).toFixed(2)} words ${v.closer_by >= 0 ? "closer to" : "further from"} the goal. It was better in ${v.better} of ${v.pairs} matches, worse in ${v.worse} and level in ${v.same}. The likely range is ${v.range_90[0].toFixed(2)} to ${v.range_90[1].toFixed(2)} words. If learning did nothing, luck alone would do this well ${v.p_value < .001 ? "less than once in 1,000 tries" : `about ${(v.p_value * 100).toFixed(v.p_value < .1 ? 1 : 0)}% of the time`}.` }));
    box.append(el("details", {}, el("summary", { textContent: "Every play in numbers" }), el("div", { className: "scroll" }, table(["News of", "Creator", ...WHO.map(k => P[k].name)], c.rows.map(r => [short(r.day), ARM[r.arm][0], ...WHO.map(k => r.solved[k].join(", "))])))));
  }
  function drawCost() {
    if (!D.cost) return;
    const name = { creator_proposes: "Writing words and clues", creator_edits: "Editing the clues", creator_checks: "Checking the clues", creator_reflects: "Learning", player_reads: "Readers reading the paper", player_moves: "Readers guessing" }, sum = {};
    Object.values(D.cost).forEach(c => Object.entries(c.by_step).forEach(([k, v]) => { const o = sum[k] = sum[k] || { calls: 0, usd: 0 }; o.calls += v.calls - v.from_disk; o.usd += v.usd; }));
    $("#cost").hidden = false;
    const part = D.compare && !D.cost.compare;      // a comparison that stopped early writes no bill
    $("#cost").append(el("h3", { textContent: `The AI for ${part ? "the 5 rounds" : "this whole run"} cost $${Object.values(sum).reduce((a, b) => a + b.usd, 0).toFixed(2)}` }), table(["Step", "Calls", "USD"], Object.entries(sum).map(([k, v]) => [name[k] || k, v.calls, v.usd.toFixed(3)])));
  }

  options($("#playPick"), startPuzzle);
  options($("#watchPick"), startWatch);
  $("#legend").append(...legend());
  $("#chartTable").append(table(["", "News of", ...WHO.map(k => P[k].name)], pts.map(p => [p.a, short(p.day), ...WHO.map(k => p.solved[k])])));
  drawChart(); drawRound(); drawRules(); drawProof(); drawCost();
  if (window.ResizeObserver) { let w = 0; const watchSize = new ResizeObserver(() => { const n = $("#chart").clientWidth; if (n !== w) { w = n; drawChart(); } }); watchSize.observe($("#chart")); }
})();
