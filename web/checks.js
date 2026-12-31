/* The brief's rules, checked again in the visitor's own browser. Written separately from the Python checker on purpose:
   two programs that agree are worth more than one. Nothing here is typed in by hand, every tick is worked out from the data. */
window.checkPuzzle = x => {
  const p = x.puzzle, g = p.grid, LIMIT = { sports_fan: 3, entertainment_fan: 4, current_affairs_fan: 6 };
  const at = (r, c) => (g[r] || "")[c] && g[r][c] !== "#" ? g[r][c] : "";
  const runs = {}, cells = [];
  let n = 0;
  g.forEach((row, r) => [...row].forEach((ch, c) => {
    if (ch === "#") return;
    cells.push(r * 9 + c);
    const found = [["across", 0, 1, "A"], ["down", 1, 0, "D"]].filter(([, dr, dc]) => !at(r - dr, c - dc) && at(r + dr, c + dc));
    if (found.length) n++;
    found.forEach(([d, dr, dc, s]) => { let w = "", y = r, z = c; while (at(y, z)) { w += at(y, z); y += dr; z += dc; } runs[n + s] = [d, r + 1, c + 1, w].join(); });
  }));
  const seen = new Set(), todo = cells.slice(0, 1);
  while (todo.length) {
    const k = todo.pop(), r = Math.floor(k / 9), c = k % 9;
    if (seen.has(k)) continue;
    seen.add(k);
    [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([a, b]) => at(r + a, c + b) && todo.push((r + a) * 9 + c + b));
  }
  const plain = s => s.toLowerCase().replace(/[^a-z]/g, ""), answers = Object.fromEntries(p.words.map(w => [w.id, w.answer]));
  const playOk = q => {
    let streak = 0, late = false;
    const got = new Set();
    q.moves.forEach(m => { if (streak >= LIMIT[q.persona]) late = true; if (m.guess && m.guess === answers[m.word]) { got.add(m.word); streak = 0; } else streak++; });
    return !late && q.gave_up === (streak >= LIMIT[q.persona]) && got.size === q.words_solved;
  };
  return {
    grid: g.length === 9 && g.every(r => /^[A-Z#]{9}$/.test(r)),
    words: p.words.length === 8 && new Set(p.words.map(w => w.answer)).size === 8 && p.words.every(w => /^[A-Z]{3,9}$/.test(w.answer)),
    listed: Object.keys(runs).length === p.words.length && p.words.every(w => runs[w.id] === [w.direction, w.row, w.col, w.answer].join()),
    connected: seen.size === cells.length,
    source: p.words.every(w => w.source.published_date === p.news_date && /^https?:/.test(w.source.url)),
    clue: p.words.every(w => !plain(w.clue).includes(plain(w.answer))),
    readers: x.plays.length === 3 && Object.keys(LIMIT).every(k => x.plays.some(q => q.persona === k)),
    limits: x.plays.every(playOk),
  };
};
