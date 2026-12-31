/* Reads one bundled run (data.js, or demo.js before a real run exists). No server, no key, no tracking. */
(() => {
  "use strict";
  const D = window.NEWSCROSS || window.NEWSCROSS_DEMO;
  const $ = s => document.querySelector(s);
  const el = (tag, props = {}, ...kids) => {
    const n = Object.assign(document.createElement(tag), props);
    n.append(...kids.filter(k => k !== null && k !== undefined));
    return n;
  };
  const P = {
    sports_fan: { name: "Sports fan", color: "var(--sports)", rule: "Reads sport in full. Gives up after 3 misses.", limit: 3 },
    entertainment_fan: { name: "Entertainment fan", color: "var(--ent)", rule: "Reads films and music in full. Gives up after 4 misses.", limit: 4 },
    current_affairs_fan: { name: "Current affairs fan", color: "var(--news)", rule: "Reads politics, business and tech in full. Gives up after 6 misses.", limit: 6 },
  };
  const BASIS = { memory: "from a story they read", headline: "from a headline", letters: "from the crossing letters", general: "general knowledge", none: "no idea" };
  const day = d => /^\d{4}-/.test(d) ? new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : d;
  const pct = x => Math.round(x * 100) + "%";
  const SVG = (t, a = {}, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", t);
    for (const k in a) n.setAttribute(k, a[k]);
    if (text !== undefined) n.textContent = text;
    return n;
  };

  const puzzles = [
    ...D.finals.map((x, i) => ({ ...x, label: `Final ${i + 1}, ${day(x.puzzle.news_date)}` })),
    ...D.rounds.map((x, i) => ({ ...x, label: `Round ${i + 1}, ${day(x.puzzle.news_date)}` })),
  ];
  if (D.demo) {
    $("#ribbon").textContent = "Demo run: the news is made up and the readers are simple stand-ins. Run the real thing with python run.py train.";
    $("#ribbon").hidden = false;
  }

  function chips(box, items, onPick) {
    const btns = items.map((label, i) => el("button", { className: "chip", type: "button", textContent: label, onclick: () => pick(i) }));
    box.replaceChildren(...btns);
    function pick(i) { btns.forEach((b, j) => b.setAttribute("aria-pressed", i === j)); onPick(i); }
    if (items.length) pick(0);
    return pick;
  }

  const cellsOf = w => [...w.answer].map((_, i) => w.direction === "across" ? [w.row - 1, w.col - 1 + i] : [w.row - 1 + i, w.col - 1]);
  const key = (r, c) => r * 9 + c;
  const numbers = p => Object.fromEntries(p.words.map(w => [key(w.row - 1, w.col - 1), parseInt(w.id)]));

  /* ---------- tabs ---------- */
  const views = [...document.querySelectorAll(".view")];
  function route() {
    const id = location.hash.slice(1), v = views.find(x => x.id === id) || views[0];
    views.forEach(x => x.hidden = x !== v);
    document.querySelectorAll("#tabs a").forEach(a => a.hash === "#" + v.id ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (v.id !== "watch") stop();
    scrollTo(0, 0);
  }
  addEventListener("hashchange", route);

  /* ---------- play ---------- */
  const G = {};
  function startPuzzle(i) {
    const p = puzzles[i].puzzle;
    Object.assign(G, { p, plays: puzzles[i].plays, letters: {}, solved: new Set(), shown: new Set(), word: p.words[0], pos: 0, cells: {} });
    const nums = numbers(p), board = $("#board");
    board.replaceChildren();
    p.grid.forEach((row, r) => [...row].forEach((ch, c) => {
      const k = key(r, c);
      if (ch === "#") return board.append(el("div", { className: "cell off" }));
      const n = el("button", { type: "button", className: "cell on", onclick: () => tap(r, c), tabIndex: -1 });
      G.cells[k] = n;
      n.dataset.n = nums[k] || "";
      board.append(n);
    }));
    $("#playStatus").textContent = "Pick a clue and type. Check word tells you if it is right.";
    draw();
  }
  const isLocked = k => G.p.words.some(w => (G.solved.has(w.id) || G.shown.has(w.id)) && cellsOf(w).some(([r, c]) => key(r, c) === k));
  function tap(r, c) {
    const here = G.p.words.filter(w => cellsOf(w).some(([y, x]) => y === r && x === c));
    if (here.includes(G.word) && here.length > 1 && key(...cellsOf(G.word)[G.pos]) === key(r, c)) G.word = here.find(w => w !== G.word);
    else if (!here.includes(G.word)) G.word = here[0];
    G.pos = cellsOf(G.word).findIndex(([y, x]) => y === r && x === c);
    draw(); $("#kb").focus({ preventScroll: true });
  }
  function choose(w) {
    G.word = w;
    G.pos = Math.max(0, cellsOf(w).findIndex(([r, c]) => !G.letters[key(r, c)]));
    draw(); $("#kb").focus({ preventScroll: true });
  }
  function draw() {
    const inWord = new Set(cellsOf(G.word).map(([r, c]) => key(r, c))), cur = key(...cellsOf(G.word)[G.pos]);
    for (const k in G.cells) {
      const n = G.cells[k], ch = G.letters[k] || "";
      n.className = "cell on" + (inWord.has(+k) ? " word" : "") + (isLocked(+k) ? " ok" : "") + (+k === cur ? " cur" : "");
      n.replaceChildren(...(n.dataset.n ? [el("small", { textContent: n.dataset.n })] : []), ch);
      n.setAttribute("aria-label", ch || "empty square");
    }
    $("#now").replaceChildren(el("b", { textContent: G.word.id }), el("span", { textContent: `${G.word.clue} (${G.word.answer.length})` }));
    const box = $("#clues");
    box.replaceChildren(...["across", "down"].map(d => {
      const col = el("div", {}, el("h2", { textContent: d === "across" ? "Across" : "Down" }));
      G.p.words.filter(w => w.direction === d).forEach(w => {
        const done = G.solved.has(w.id) || G.shown.has(w.id);
        const b = el("button", { type: "button", className: "clue" + (done ? " done" : ""), onclick: () => choose(w) },
          el("b", { textContent: parseInt(w.id) }), el("span", { textContent: w.clue + " " }), el("i", { textContent: `(${w.answer.length})` }));
        b.setAttribute("aria-pressed", w === G.word);
        col.append(b);
        if (done) col.append(el("a", { className: "src", href: w.source.url, target: "_blank", rel: "noopener", textContent: w.source.title }));
      });
      return col;
    }));
  }
  function type(ch) {
    const cs = cellsOf(G.word), k = key(...cs[G.pos]);
    if (!isLocked(k)) G.letters[k] = ch;
    if (G.pos < cs.length - 1) G.pos++;
    draw();
    if (cs.every(([r, c]) => G.letters[key(r, c)]) && G.pos === cs.length - 1) checkWord(true);
  }
  function back() {
    const cs = cellsOf(G.word);
    let k = key(...cs[G.pos]);
    if ((!G.letters[k] || isLocked(k)) && G.pos > 0) k = key(...cs[--G.pos]);
    if (!isLocked(k)) delete G.letters[k];
    draw();
  }
  function checkWord(quiet) {
    const w = G.word, cs = cellsOf(w), got = cs.map(([r, c]) => G.letters[key(r, c)] || "").join("");
    if (got === w.answer) {
      if (!G.shown.has(w.id)) G.solved.add(w.id);
      finishWord(`${w.answer} is right.`);
    } else if (!quiet) {
      $("#playStatus").textContent = got.length < w.answer.length ? "Some letters are still missing." : "Not this one. Have another look at the clue.";
      cs.forEach(([r, c]) => { const n = G.cells[key(r, c)]; if (!isLocked(key(r, c))) { n.classList.add("no"); setTimeout(() => n.classList.remove("no"), 400); } });
    }
  }
  function finishWord(msg) {
    // a word can also be completed by its crossings
    G.p.words.forEach(w => { if (!G.shown.has(w.id) && cellsOf(w).every(([r, c], i) => G.letters[key(r, c)] === w.answer[i])) G.solved.add(w.id); });
    const left = G.p.words.filter(w => !G.solved.has(w.id) && !G.shown.has(w.id));
    if (left.length) { $("#playStatus").textContent = `${msg} ${left.length} to go.`; G.word = left[0]; G.pos = Math.max(0, cellsOf(left[0]).findIndex(([r, c]) => !G.letters[key(r, c)])); }
    else $("#playStatus").textContent = `Finished. You solved ${G.solved.size} of 8. ` + G.plays.map(x => `${P[x.persona].name}: ${x.words_solved}`).join(", ") + ".";
    draw();
  }
  $("#kb").addEventListener("input", e => { const s = e.target.value.toUpperCase().replace(/[^A-Z]/g, ""); e.target.value = ""; [...s].forEach(type); });
  addEventListener("keydown", e => {
    if ($("#play").hidden || e.ctrlKey || e.metaKey || e.altKey) return;
    const onButton = document.activeElement && document.activeElement.tagName === "BUTTON" && !document.activeElement.classList.contains("cell");
    const cs = cellsOf(G.word), d = G.word.direction, step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (/^[a-z]$/i.test(e.key) && document.activeElement !== $("#kb")) { type(e.key.toUpperCase()); e.preventDefault(); }
    else if (e.key === "Backspace") { back(); e.preventDefault(); }
    else if (e.key === "Enter" && !onButton) { checkWord(); e.preventDefault(); }
    else if (step) {
      const across = e.key === "ArrowLeft" || e.key === "ArrowRight", [r, c] = cs[G.pos];
      if (across !== (d === "across")) { const o = G.p.words.find(w => w !== G.word && cellsOf(w).some(([y, x]) => y === r && x === c)); if (o) { G.word = o; G.pos = cellsOf(o).findIndex(([y, x]) => y === r && x === c); } }
      else G.pos = Math.min(cs.length - 1, Math.max(0, G.pos + step));
      draw(); e.preventDefault();
    }
  });
  $("#check").onclick = () => checkWord();
  $("#reveal").onclick = () => {
    if (!G.solved.has(G.word.id)) G.shown.add(G.word.id);
    cellsOf(G.word).forEach(([r, c], i) => G.letters[key(r, c)] = G.word.answer[i]);
    finishWord(`The answer was ${G.word.answer}.`);
  };
  $("#clear").onclick = () => startPuzzle(puzzles.findIndex(x => x.puzzle === G.p));

  /* ---------- watch ---------- */
  const W = { t: null };
  function startWatch(i) {
    stop();
    W.x = puzzles[i];
    $("#step").max = Math.max(...W.x.plays.map(p => p.moves.length));
    $("#step").value = 0;
    drawWatch();
  }
  function drawWatch() {
    const n = +$("#step").value, p = W.x.puzzle, byId = Object.fromEntries(p.words.map(w => [w.id, w]));
    $("#stepLabel").textContent = `Move ${n}`;
    $("#trio").replaceChildren(...W.x.plays.map(play => {
      const who = P[play.persona], done = play.moves.slice(0, n), m = n <= play.moves.length ? done[done.length - 1] : null;
      const last = done[done.length - 1], lit = {}, mark = {};
      done.filter(x => x.right).forEach(x => cellsOf(byId[x.word]).forEach(([r, c], i) => lit[key(r, c)] = x.guess[i]));
      if (m) cellsOf(byId[m.word]).forEach(([r, c]) => mark[key(r, c)] = m.right ? "fresh" : "miss");
      const board = el("div", { className: "board" }, ...p.grid.flatMap((row, r) => [...row].map((ch, c) => {
        const k = key(r, c);
        return el("div", { className: ch === "#" ? "cell off" : `cell on ${lit[k] ? "lit" : ""} ${mark[k] || ""}`, textContent: lit[k] || "" });
      })));
      let streak = 0; done.forEach(x => streak = x.right ? 0 : streak + 1);
      const over = n >= play.moves.length;
      const pips = el("div", { className: "pips" }, "Misses in a row", ...Array.from({ length: who.limit }, (_, i) => el("i", { className: i < streak ? "x" : "" })));
      const bubble = el("div", { className: "thought" });
      if (!last) bubble.append("Has read the paper and put it away.");
      else bubble.append(
        el("b", {}, `${last.word}: ${last.guess || "no answer"} `, el("span", { className: last.right ? "yes" : "nope", textContent: last.right ? "right" : "wrong" })),
        el("span", { className: "tag", textContent: BASIS[last.basis] || "" }), el("em", { textContent: last.thought }),
        ...(over ? [el("span", { className: "tag", textContent: play.gave_up ? "Gave up here." : "Finished the puzzle." })] : []));
      const dot = el("span", { className: "dot" }); dot.style.background = who.color;
      return el("article", { className: "glass reader" },
        el("header", {}, dot, el("h2", { textContent: who.name }), el("span", { className: "score" }, String(done.filter(x => x.right).length), el("small", { textContent: " of 8" }))),
        el("p", { className: "rule", textContent: who.rule }), board, bubble, pips,
        el("ol", { className: "moves" }, ...play.moves.map((x, i) => el("li", { className: i < n ? "" : "later", title: byId[x.word].clue },
          el("span", { textContent: x.word }), el("span", { textContent: i < n ? (x.guess || "no answer") : "" }),
          el("span", { className: i < n ? (x.right ? "yes" : "nope") : "", textContent: i < n ? (x.right ? "right" : "wrong") : "" })))));
    }));
  }
  function stop() { clearInterval(W.t); W.t = null; $("#playPause").textContent = "Play"; }
  $("#step").oninput = () => { stop(); drawWatch(); };
  $("#playPause").onclick = () => {
    if (W.t) return stop();
    const s = $("#step");
    if (+s.value >= +s.max) s.value = 0;
    $("#playPause").textContent = "Pause";
    const tick = () => { s.value = +s.value + 1; drawWatch(); if (+s.value >= +s.max) stop(); };
    tick(); W.t = setInterval(tick, 1500);
  };

  /* ---------- learning ---------- */
  const tip = $("#tip");
  function showTip(e, nodes) {
    tip.replaceChildren(...nodes); tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.min(innerWidth - r.width - 8, Math.max(8, e.clientX - r.width / 2)) + "px";
    tip.style.top = (e.clientY - r.height - 16 < 8 ? e.clientY + 18 : e.clientY - r.height - 16) + "px";
  }
  function drawChart() {
    const pts = [...D.log.map(e => ({ label: `Round ${e.round}`, sub: e.played_by.replace("creator ", ""), day: e.news_date, solved: e.solved })),
      ...D.finals.map((x, i) => ({ label: `Final ${i + 1}`, sub: "learned", day: x.puzzle.news_date, final: true, solved: Object.fromEntries(x.plays.map(p => [p.persona, p.words_solved])) }))];
    if (!pts.length) { $("#chart").textContent = "No rounds yet."; return; }
    const Wd = 900, H = 330, L = 34, R = 20, T = 16, B = 52, x = i => L + 40 + i * (Wd - L - R - 80) / Math.max(1, pts.length - 1), y = v => T + (8 - v) * (H - T - B) / 8;
    const s = SVG("svg", { viewBox: `0 0 ${Wd} ${H}`, role: "img", "aria-label": "Words solved by each reader in every round. The table below has the same numbers." });
    s.append(SVG("rect", { x: L, y: y(6.45), width: Wd - L - R, height: y(4.55) - y(6.45), rx: 8, fill: "rgba(255,217,168,.17)" }));
    s.append(SVG("text", { x: Wd - R - 8, y: y(6.45) + 17, "text-anchor": "end" }, "target: 5 or 6"));
    [0, 2, 4, 6, 8].forEach(v => { s.append(SVG("line", { x1: L, x2: Wd - R, y1: y(v), y2: y(v), stroke: "rgba(255,255,255,.09)" }), SVG("text", { x: L - 10, y: y(v) + 4, "text-anchor": "end" }, v)); });
    pts.forEach((p, i) => { s.append(SVG("text", { x: x(i), y: H - 26, "text-anchor": "middle" }, p.label), SVG("text", { x: x(i), y: H - 9, "text-anchor": "middle", style: "fill:var(--ink3);font-size:12px" }, p.sub)); });
    const n1 = D.log.length;
    if (D.finals.length && n1) s.append(SVG("line", { x1: (x(n1 - 1) + x(n1)) / 2, x2: (x(n1 - 1) + x(n1)) / 2, y1: T, y2: H - B + 6, stroke: "rgba(255,255,255,.28)", "stroke-dasharray": "3 5" }));
    Object.keys(P).forEach((k, j) => {
      const dx = (j - 1) * 9, seg = (a, b) => SVG("polyline", { points: pts.slice(a, b).map((p, i) => `${x(i + a) + dx},${y(p.solved[k])}`).join(" "), fill: "none", stroke: P[k].color, "stroke-width": 2, "stroke-linejoin": "round", opacity: .75 });
      s.append(seg(0, n1), seg(n1, pts.length));
      pts.forEach((p, i) => s.append(SVG("circle", { cx: x(i) + dx, cy: y(p.solved[k]), r: 6, fill: P[k].color, stroke: "#141a3c", "stroke-width": 2 })));
    });
    pts.forEach((p, i) => {
      const w = (Wd - L - R) / pts.length, hit = SVG("rect", { x: x(i) - w / 2, y: T, width: w, height: H - T - B, fill: "transparent" });
      hit.addEventListener("pointermove", e => showTip(e, [el("b", { textContent: `${p.label}, ${day(p.day)}` }), ...Object.keys(P).map(k => el("div", { textContent: `${P[k].name}: ${p.solved[k]} of 8` }))]));
      hit.addEventListener("pointerleave", () => tip.hidden = true);
      s.append(hit);
    });
    $("#chart").replaceChildren(s);
    $("#legend").replaceChildren(...Object.values(P).map(v => { const d = el("span", { className: "dot" }); d.style.background = v.color; return el("span", {}, d, v.name); }));
    $("#chartTable").replaceChildren(table(["", "News of", ...Object.values(P).map(v => v.name)], pts.map(p => [p.label, day(p.day), ...Object.keys(P).map(k => p.solved[k])])));
  }
  const table = (head, rows) => el("table", {}, el("thead", {}, el("tr", {}, ...head.map(h => el("th", { textContent: h })))),
    el("tbody", {}, ...rows.map(r => el("tr", {}, ...r.map(c => el("td", { textContent: c }))))));
  const list = xs => el("ul", { className: "plain" }, ...xs.map(t => el("li", { textContent: t })));
  function drawRound(i) {
    const e = D.log[i];
    $("#roundCard").replaceChildren(el("h2", { textContent: `Round ${e.round}: news of ${day(e.news_date)}` }),
      el("h3", { textContent: "What it saw" }), list(e.diagnosis), el("h3", { textContent: "What it changed" }), list(e.changes));
    const kinds = ["own topic, in a headline", "own topic", "other topic, in a headline", "other topic, article only"], levels = ["easy", "medium", "hard"];
    $("#beliefs").replaceChildren(el("h2", { textContent: "Its beliefs after this round" }),
      el("p", { style: "margin:0 0 10px;color:var(--ink2)", textContent: "Chance that a reader solves a typical word. Small text: what it believed before the round." }),
      el("div", { className: "scroll" }, el("table", { className: "heat" }, el("thead", {}, el("tr", {}, el("th"), ...levels.map(l => el("th", { textContent: l + " clue", style: "text-align:center" })))),
        el("tbody", {}, ...kinds.map(k => el("tr", {}, el("th", { textContent: k[0].toUpperCase() + k.slice(1) }), ...levels.map(l => {
          const v = e.beliefs_after[`${k}, ${l} clue`], b = e.beliefs_before[`${k}, ${l} clue`];
          return el("td", {}, el("div", { style: `background:rgba(51,140,237,${(.08 + v * .62).toFixed(2)})` }, pct(v), el("small", { textContent: `was ${pct(b)}` })));
        })))))));
  }
  function drawRules() {
    const item = (r, gone) => el("li", { className: gone ? "gone" : "" }, el("p", { textContent: r.rule }),
      el("small", { textContent: `Added after round ${r.added_after_round}. Should make words ${r.aim} for ${r.who === "everyone" ? "everyone" : P[r.who].name.toLowerCase() + "s"}. ` + (gone ? `Dropped: ${r.reason}.` : r.tested ? `Held up in ${r.held} of ${r.tested} rounds since.` : "Not tested yet.") }));
    $("#rules").replaceChildren(el("h2", { textContent: "House rules it wrote for itself" }),
      D.rules.length + D.retired.length ? el("ul", { className: "rulelist" }, ...D.rules.map(r => item(r)), ...D.retired.map(r => item(r, true))) : el("p", { textContent: "None in this run. The stand-in creator only moves its beliefs." }));
  }

  /* ---------- proof ---------- */
  const ARM = { first: ["First creator", "Common-sense guesses, no experience"], learned: ["Learned creator", "After 5 rounds"], learned_no_rules: ["Learned, without its rules", "Only the beliefs, to see which part did the work"] };
  function drawProof() {
    const c = D.compare, box = $("#proofBody");
    if (!c) return box.replaceChildren(el("div", { className: "glass pad" }, "The comparison has not been run yet: python run.py compare"));
    const arms = Object.keys(c.arms);
    const count = a => { const n = Array(9).fill(0); c.rows.filter(r => r.arm === a).forEach(r => Object.values(r.solved).flat().forEach(s => n[s]++)); return n; };
    const top = Math.max(...arms.flatMap(count));
    box.replaceChildren(el("div", { className: "arms" }, ...arms.map(a => {
      const s = c.arms[a], n = count(a), Wd = 280, H = 150, bw = Wd / 9, g = SVG("svg", { viewBox: `0 0 ${Wd} ${H}`, role: "img", "aria-label": `${ARM[a][0]}: plays by words solved. ` + n.map((v, i) => `${i}: ${v}`).join(", ") });
      n.forEach((v, i) => {
        const h = v / top * (H - 44), hit = i === 5 || i === 6, r = Math.min(4, h);
        if (v) g.append(SVG("path", { d: `M${i * bw + 3},${H - 22}v${-(h - r)}q0,${-r} ${r},${-r}h${bw - 6 - 2 * r}q${r},0 ${r},${r}v${h - r}z`, fill: hit ? "var(--lamp)" : "rgba(255,255,255,.34)" }), SVG("text", { x: i * bw + bw / 2, y: H - 28 - h, "text-anchor": "middle" }, v));
        g.append(SVG("text", { x: i * bw + bw / 2, y: H - 5, "text-anchor": "middle" }, i));
      });
      g.append(SVG("line", { x1: 0, x2: Wd, y1: H - 21.5, y2: H - 21.5, stroke: "rgba(255,255,255,.3)" }));
      return el("div", { className: "glass pad", style: "margin:0" }, el("h2", { textContent: ARM[a][0], style: "margin-bottom:2px" }), el("p", { style: "margin:0;color:var(--ink3);font-size:14px", textContent: ARM[a][1] }),
        el("p", { className: "big", textContent: pct(s.on_target) }), el("p", { textContent: `of ${s.plays} plays landed on 5 or 6 words. Average ${s.average_solved}.` }), el("div", { className: "chart" }, g),
        el("p", { style: "margin:8px 0 0;color:var(--ink3);font-size:14px", textContent: "Number of plays for each count of words solved" }));
    })));
    const v = c.arms.learned && c.arms.learned.against_first;
    if (v) {
      const dir = v.closer_by > 0 ? "closer to the target" : v.closer_by < 0 ? "further from the target" : "no closer to the target";
      box.append(el("div", { className: "glass pad" }, el("h2", { textContent: "In plain words" }), el("p", { className: "verdict", textContent:
        `On the same news and for the same reader, the learned creator was on average ${Math.abs(v.closer_by).toFixed(2)} words ${dir} than the first one. It did better in ${v.better} of ${v.pairs} day-and-reader pairs, worse in ${v.worse} and the same in ${v.same}. ` +
        `The likely range for the gain is ${v.range_90[0].toFixed(2)} to ${v.range_90[1].toFixed(2)} words. If learning did nothing, a gain this big would still turn up by luck in ${v.p_value < .001 ? "fewer than 1 in 1,000" : "about " + pct(v.p_value) + " of"} shuffles.` })));
    }
    box.append(el("div", { className: "glass pad scroll" }, el("h2", { textContent: "Every play" }), table(["News of", "Creator", ...Object.values(P).map(p => p.name)],
      c.rows.map(r => [day(r.day), ARM[r.arm][0], ...Object.keys(P).map(k => r.solved[k].join(", "))]))));
  }

  function drawCost() {
    const box = $("#cost");
    if (!D.cost) { box.hidden = true; return; }
    const step = { creator_proposes: "Creator writes words and clues", creator_checks: "Creator checks its clues", creator_reflects: "Creator learns", player_reads: "Players read the paper", player_moves: "Players guess" };
    const sum = {};
    Object.values(D.cost).forEach(c => Object.entries(c.by_step).forEach(([k, v]) => { const o = sum[k] = sum[k] || { calls: 0, usd: 0 }; o.calls += v.calls - v.from_disk; o.usd += v.usd; }));
    const total = Object.values(sum).reduce((a, b) => a + b.usd, 0);
    box.replaceChildren(el("h2", { textContent: `Model cost of this whole run: $${total.toFixed(2)}` }), table(["Step", "Model calls", "USD"], Object.entries(sum).map(([k, v]) => [step[k] || k, v.calls, v.usd.toFixed(3)])));
  }

  if (!puzzles.length) { $("main").textContent = "No puzzles in this run yet."; return; }
  chips($("#playPick"), puzzles.map(p => p.label), startPuzzle);
  chips($("#watchPick"), puzzles.map(p => p.label), startWatch);
  drawChart(); drawRules(); drawProof(); drawCost();
  if (D.log.length) chips($("#roundPick"), D.log.map(e => `Round ${e.round}`), drawRound);
  route();
})();
