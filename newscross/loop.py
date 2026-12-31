"""The commands: train (the 5 rounds), final (3 unseen days), compare (is the improvement real?)."""
import json
import math
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import checker, report
from .beliefs import miss_distance
from .coach import learn
from .config import PERSONAS
from .creator import Creator, new_state
from .player import FINGERPRINT, Player, official


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Run:
    """`news(day)` gives a day's stories, `llm` answers the model calls. Both can be swapped for the offline demo."""

    def __init__(self, folder, settings, llm, news, log=print):
        self.dir, self.s, self.llm, self.news, self.log = Path(folder), settings, llm, news, log
        self.player = Player(llm, settings)

    def play_all(self, puzzle, stories, take=0):
        """All three personas play the same puzzle, each on its own, at the same time."""
        def one(persona):
            return self.player.play(persona, puzzle, self.player.read(persona, stories), take)
        with ThreadPoolExecutor(3) as ex:
            return list(ex.map(one, PERSONAS))

    def make_and_play(self, state, day, puzzle_id):
        stories = self.news(day)
        puzzle, why = Creator(self.llm, self.s, state).make(stories, day, puzzle_id, self.log)
        plays = self.play_all(puzzle, stories)
        puzzle["plays"] = [official(p) for p in plays]
        errors = checker.problems(puzzle)
        if errors:
            raise RuntimeError(f"{puzzle_id} is not valid: {errors}")
        for note in [*why["safety_nets"], *(n for p in plays for n in p["safety_nets"])]:
            self.log("  safety net: " + note)
        self.log("  solved: " + ", ".join(f"{p['persona']} {p['words_solved']}/8" for p in plays))
        return puzzle, why, plays

    def train(self, days):
        state, entries = new_state(), []
        save(self.dir / "creator" / "v0.json", state)
        save(self.dir / "setup.json", {k: getattr(self.s, k) for k in (
            "creator", "creator_model", "creator_effort", "editor_model", "editor_effort", "checker_model", "checker_effort", "guesser_model", "guesser_effort", "creator_backup",
            "player_model", "player_effort", "layouts", "max_rules")})
        for n, day in enumerate(days, 1):
            self.log(f"Round {n} of {len(days)}: news of {day}, player {FINGERPRINT}")
            puzzle, why, plays = self.make_and_play(state, day, f"round-{n}")
            state, entry = learn(self.llm, self.s, state, puzzle, why, plays)
            entry["player_fingerprint"] = FINGERPRINT
            entries.append(entry)
            save(self.dir / "rounds" / f"round-{n}.json", {"puzzle": puzzle, "why": why, "plays": plays})
            save(self.dir / "creator" / f"v{n}.json", state)
            save(self.dir / "improvement_log.json", entries)
            (self.dir / "improvement_log.md").write_text(report.log_markdown(entries), encoding="utf-8")
            for c in entry["changes"]:
                self.log("  changed: " + c)
        self.close("train")
        return state

    def latest(self):
        files = sorted((self.dir / "creator").glob("v*.json"), key=lambda p: int(p.stem[1:]))
        if len(files) < 2:
            raise SystemExit("No trained creator yet. Run the training rounds first.")
        return load(files[-1])

    def final(self, days):
        """The learned creator, frozen, on days it has not seen. One try per day: what comes out is what we send."""
        state = self.latest()
        seen = {h["news_date"] for h in state["history"]}
        if seen & set(days):
            raise SystemExit(f"These days were used for training: {sorted(seen & set(days))}")
        for n, day in enumerate(days, 1):
            self.log(f"Final puzzle {n} of {len(days)}: news of {day}, creator v{state['version']}")
            puzzle, why, plays = self.make_and_play(state, day, f"final-{n}")
            save(self.dir / "final" / f"final-{n}.json", puzzle)
            save(self.dir / "final" / "details" / f"final-{n}.json", {"puzzle": puzzle, "why": why, "plays": plays})
        self.close("final")

    def compare(self, days, takes=3, ablation=False):
        """The untouched first creator against the learned one: same unseen news, same players, each puzzle
        played several times. With ablation also the learned planner without its rules, to see which part did the work."""
        first, last = load(self.dir / "creator" / "v0.json"), self.latest()
        arms = {"first": first, "learned": last}
        if ablation and last["rules"]:
            arms["learned_no_rules"] = {**last, "rules": []}
        rows = []
        for day in days:
            stories = self.news(day)
            for arm, state in arms.items():
                self.log(f"Compare {day}: {arm}")
                puzzle, why, plays = self.make_and_play(state, day, f"compare-{day}-{arm}")
                all_plays = [plays] + [self.play_all(puzzle, stories, take=t) for t in range(1, takes)]
                save(self.dir / "compare" / f"{day}-{arm}.json", {"puzzle": puzzle, "why": why, "plays": all_plays})
                rows.append({"day": day, "arm": arm,
                             "solved": {p: [t[i]["words_solved"] for t in all_plays] for i, p in enumerate(PERSONAS)}})
        save(self.dir / "compare" / "summary.json", summarise(rows))
        self.close("compare")

    def close(self, command):
        if hasattr(self.llm, "bill"):
            path = self.dir / "cost.json"
            costs = load(path) if path.exists() else {}
            costs[command] = {"usd": round(self.llm.spent, 4), "by_step": self.llm.bill()}
            save(path, costs)
            self.log(f"Model cost of this command: ${self.llm.spent:.3f}")
        report.export_web(self.dir)


def summarise(rows):
    out = {"rows": rows, "arms": {}}
    for arm in dict.fromkeys(r["arm"] for r in rows):
        scores = [s for r in rows if r["arm"] == arm for v in r["solved"].values() for s in v]
        out["arms"][arm] = {
            "plays": len(scores), "average_solved": round(sum(scores) / len(scores), 2),
            "on_target": round(sum(miss_distance(s) == 0 for s in scores) / len(scores), 3),
            "average_distance": round(sum(map(miss_distance, scores)) / len(scores), 3)}
    for arm in out["arms"]:
        if arm != "first":
            out["arms"][arm]["against_first"] = paired(rows, "first", arm)
    return out


def paired(rows, a, b, draws=10000):
    """How sure can we be? Works on day x persona pairs (repeat plays averaged first, since they are not
    independent). Gives the average drop in distance from target, a 90% bootstrap range and a sign-flip p value."""
    d = {(r["arm"], r["day"], p): sum(map(miss_distance, v)) / len(v) for r in rows for p, v in r["solved"].items()}
    gaps = [d[(a, day, p)] - d[(b, day, p)] for (arm, day, p) in d if arm == a and (b, day, p) in d]
    mean, rng = sum(gaps) / len(gaps), random.Random(0)
    boots = sorted(sum(rng.choice(gaps) for _ in gaps) / len(gaps) for _ in range(draws))
    flips = sum(sum(g * rng.choice((-1, 1)) for g in gaps) / len(gaps) >= mean - 1e-12 for _ in range(draws))
    return {"pairs": len(gaps), "closer_by": round(mean, 3), "range_90": [round(boots[int(draws * .05)], 3), round(boots[int(draws * .95)], 3)],
            "p_value": round(flips / draws, 4), "better": sum(g > 0 for g in gaps), "worse": sum(g < 0 for g in gaps),
            "same": sum(math.isclose(g, 0) for g in gaps)}
