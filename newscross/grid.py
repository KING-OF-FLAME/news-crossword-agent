"""Grid builder. Plain code, no model: a language model cannot be trusted to make letters line up."""
import random
from .config import SIZE, WORDS

ACROSS, DOWN = "across", "down"


class Grid:
    def __init__(self):
        self.cells = {}      # (r, c) -> letter
        self.used = {}       # (r, c) -> set of directions through the cell
        self.placed = []     # (answer, direction, r, c), zero-based
        self.at = {}         # letter -> list of cells, to find crossings fast

    def crossings_if(self, word, d, r, c):
        """Number of crossings if the word goes here, or -1 if it does not legally fit."""
        dr, dc = (0, 1) if d == ACROSS else (1, 0)
        n = len(word)
        if r < 0 or c < 0 or r + dr * (n - 1) >= SIZE or c + dc * (n - 1) >= SIZE:
            return -1
        cells = self.cells
        if (r - dr, c - dc) in cells or (r + dr * n, c + dc * n) in cells:
            return -1
        crossed = 0
        for i, ch in enumerate(word):
            y, x = r + dr * i, c + dc * i
            here = cells.get((y, x))
            if here is None:
                if (y + dc, x + dr) in cells or (y - dc, x - dr) in cells:
                    return -1                      # would touch a neighbour and make a stray word
            elif here != ch or d in self.used[(y, x)]:
                return -1
            else:
                crossed += 1
        return crossed

    def place(self, word, d, r, c):
        dr, dc = (0, 1) if d == ACROSS else (1, 0)
        for i, ch in enumerate(word):
            p = (r + dr * i, c + dc * i)
            if p not in self.cells:
                self.cells[p] = ch
                self.at.setdefault(ch, []).append(p)
            self.used.setdefault(p, set()).add(d)
        self.placed.append((word, d, r, c))

    def options(self, word):
        out = []
        for i, ch in enumerate(word):
            for (r, c) in self.at.get(ch, ()):
                used = self.used[(r, c)]
                for d in (ACROSS, DOWN):
                    if d in used:
                        continue
                    y, x = (r, c - i) if d == ACROSS else (r - i, c)
                    k = self.crossings_if(word, d, y, x)
                    if k > 0:
                        out.append((k, d, y, x))
        return out

    def rows(self):
        return ["".join(self.cells.get((r, c), "#") for c in range(SIZE)) for r in range(SIZE)]

    def crossing_count(self, idx):
        word, d, r, c = self.placed[idx]
        dr, dc = (0, 1) if d == ACROSS else (1, 0)
        return sum(len(self.used[(r + dr * i, c + dc * i)]) == 2 for i in range(len(word)))


def fill(words, rng, allowed=None):
    """Try to place 8 words from the list, in order. Returns a Grid or None.
    `allowed(chosen, word)` lets the planner veto a word (topic balance, same story twice)."""
    g, chosen = Grid(), []
    for w in words + words + words:          # a word that found no crossing early may find one later
        if len(g.placed) == WORDS:
            break
        if w in chosen or (allowed and not allowed(chosen, w)):
            continue
        if not g.placed:
            d = rng.choice((ACROSS, DOWN))
            off, lane = rng.randint(0, SIZE - len(w)), rng.choice((0, 2, 6, 8))   # near an edge leaves more room
            g.place(w, d, *((lane, off) if d == ACROSS else (off, lane)))
            chosen.append(w)
            continue
        opts = g.options(w)
        if opts:
            best = max(o[0] for o in opts)
            k, d, r, c = rng.choice([o for o in opts if o[0] == best])
            g.place(w, d, r, c)
            chosen.append(w)
    return g if len(g.placed) == WORDS else None


def numbered(g):
    """[(index into g.placed, id such as '3A')], standard numbering: left to right, top to bottom."""
    starts = sorted({(r, c) for _, _, r, c in g.placed})
    num = {s: i + 1 for i, s in enumerate(starts)}
    out = [(i, f"{num[(r, c)]}{'A' if d == ACROSS else 'D'}") for i, (_, d, r, c) in enumerate(g.placed)]
    return sorted(out, key=lambda t: (int(t[1][:-1]), t[1][-1]))
