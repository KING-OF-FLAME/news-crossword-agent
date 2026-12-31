"""Our own check of a finished puzzle, written from the brief's format table.
The files we send are also run through dubdub's check_puzzle.py, which is not republished here."""
import re
from .config import PERSONAS, SIZE, TOPICS, WORDS


def squash(s):
    return re.sub(r"[^a-z]", "", s.lower())


def problems(p):
    e, g = [], p["grid"]
    if len(g) != SIZE or any(len(r) != SIZE or not re.fullmatch(r"[A-Z#]+", r) for r in g):
        return ["grid is not 9x9"]
    cell = lambda r, c: g[r][c] if 0 <= r < SIZE and 0 <= c < SIZE else "#"
    runs, n = {}, 0
    for r in range(SIZE):
        for c in range(SIZE):
            if cell(r, c) == "#":
                continue
            found = []
            for d, dr, dc in (("across", 0, 1), ("down", 1, 0)):
                if cell(r - dr, c - dc) == "#" and cell(r + dr, c + dc) != "#":
                    w, y, x = "", r, c
                    while cell(y, x) != "#":
                        w, y, x = w + cell(y, x), y + dr, x + dc
                    found.append((d, w))
            n += bool(found)
            for d, w in found:
                runs[f"{n}{d[0].upper()}"] = (d, r + 1, c + 1, w)
    listed = {w["id"]: (w["direction"], w["row"], w["col"], w["answer"]) for w in p["words"]}
    if len(p["words"]) != WORDS or len(listed) != WORDS:
        e.append("need exactly 8 words")
    if len({w["answer"] for w in p["words"]}) != len(p["words"]):
        e.append("duplicate answer")
    if runs != listed:
        e.append("grid and word list disagree")
    cells = {(r, c) for r in range(SIZE) for c in range(SIZE) if g[r][c] != "#"}
    seen, todo = set(), list(cells)[:1]
    while todo:
        q = todo.pop()
        if q in cells and q not in seen:
            seen.add(q)
            todo += [(q[0] + 1, q[1]), (q[0] - 1, q[1]), (q[0], q[1] + 1), (q[0], q[1] - 1)]
    if seen != cells:
        e.append("not connected")
    for w in p["words"]:
        if len(w["answer"]) < 3 or w["topic"] not in TOPICS:
            e.append(f"{w['id']}: bad answer or topic")
        if squash(w["answer"]) in squash(w["clue"]):
            e.append(f"{w['id']}: clue contains the answer")
        if w["source"]["published_date"] != p["news_date"] or not w["source"]["url"].startswith("http"):
            e.append(f"{w['id']}: bad source")
    answers = {w["id"]: w["answer"] for w in p["words"]}
    for play in p.get("plays", []):
        limit, streak, solved = PERSONAS[play["persona"]][1], 0, set()
        for a in play["attempts"]:
            if streak >= limit:
                e.append(f"{play['persona']}: played on after giving up")
                break
            if a["guess"] == answers.get(a["word"]):
                solved.add(a["word"])
                streak = 0
            else:
                streak += 1
        if play["gave_up"] != (streak >= limit) or play["words_solved"] != len(solved):
            e.append(f"{play['persona']}: totals do not match the attempts")
    return e
