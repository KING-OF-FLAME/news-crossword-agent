"""How the creator improves itself. Runs after every puzzle, with no person in between.

It learns two things from the plays, and only from the plays:
- Numbers: the beliefs are fitted again on every solve and miss so far (recent rounds count more).
  These decide which words and which clue levels go into the next puzzle.
- Rules: the model looks at the guesses, says what went wrong and may write up to two house rules for the
  next set of clues. Each rule must say whom it should affect and in which direction. Code takes it only if
  the results call for that direction, tests the claim on the following rounds and throws out rules that do
  not hold up.

policy.py says what a good or a bad result does, and goes back when a change made things worse."""
import copy
import json
import math
from .beliefs import Beliefs, features, miss_distance
from .config import PERSONAS, TARGET
from .llm import STR, NoAnswer, array, ask, enum, schema
from .policy import rule_refused, settle, signal

CLEARLY = 1.5      # standard errors: one bad round this clear is enough to drop a rule
FORGET = 0.85      # a result loses 15% of its weight with each later round

REFLECT = """You are the creator of a daily news crossword. Three readers just played your puzzle.
The goal is that each of them solves 5 or 6 of the 8 words. Fewer is too hard, more is too easy.

Look at how each reader played, word by word. "expected" is the chance you gave that word before play.
Compare the wrong guesses with the clues: did a clue point to another answer, need a detail nobody keeps,
or hand the word over for free?

You control the clue wording. Which words and clue levels are picked is handled by a separate planner that
has already learned from these results, so do not write rules about picking topics, headlines or levels.
- diagnosis: 2 to 4 short findings, each tied to specific words and readers.
- new_rules: at most 2 rules for writing clues, or none if the wording was not the problem. A rule must be
  general (never name an answer or a person from this puzzle), at most 30 words, and testable:
  "who" is the reader it should affect and "aim" is whether it makes words easier or harder for them.
- drop_rules: ids of house rules that these plays speak against."""

SHAPE = schema(diagnosis=array(STR),
               new_rules=array(schema(rule=STR, who=enum("everyone", *PERSONAS), aim=enum("easier", "harder"), because=STR)),
               drop_rules=array(STR))


def results_table(puzzle, why, plays):
    rows = []
    for w in puzzle["words"]:
        k, row = why["words"][w["id"]], {"word": w["id"], "answer": w["answer"], "topic": w["topic"], "clue": w["clue"]}
        row["clue_level"], row["in_headline"], row["readers"] = k["level"], k["in_headline"], {}
        for p in plays:
            tries = [m["guess"] or "(empty)" for m in p["moves"] if m["word"] == w["id"]]
            row["readers"][p["persona"]] = {
                "solved": any(m["right"] for m in p["moves"] if m["word"] == w["id"]),
                "guesses": tries or ["(gave up before this word)"], "expected": k["expected"][p["persona"]]}
        rows.append(row)
    return rows


def judge_rules(rules, table):
    """Test each house rule: did the readers it is about do better (or worse) than the beliefs expected?"""
    kept, retired = [], []
    for r in rules:
        who = list(PERSONAS) if r["who"] == "everyone" else [r["who"]]
        cells = [row["readers"][p] for row in table for p in who]
        gap = sum(c["solved"] - c["expected"] for c in cells)
        luck = math.sqrt(sum(c["expected"] * (1 - c["expected"]) for c in cells)) or 1.0
        towards = gap / luck * (1 if r["aim"] == "easier" else -1)       # in standard errors, + means as promised
        r = {**r, "tested": r["tested"] + 1, "held": r["held"] + (towards > 0)}
        if towards < -CLEARLY:
            retired.append({**r, "reason": "did clearly the opposite of what it promised"})
        elif r["tested"] >= 2 and r["held"] * 2 < r["tested"] + 1:
            retired.append({**r, "reason": f"held up in only {r['held']} of {r['tested']} rounds"})
        else:
            kept.append(r)
    return kept, retired


def biggest_moves(before, after, n=3):
    moved = sorted(after, key=lambda k: abs(after[k] - before[k]), reverse=True)
    return [f"{k}: {before[k]:.0%} -> {after[k]:.0%}" for k in moved[:n] if abs(after[k] - before[k]) >= 0.01]


def learn(llm, settings, state, puzzle, why, plays):
    """One round of self-improvement. Returns (new state, log entry). The old state is left untouched."""
    new = copy.deepcopy(state)
    rnd = state["version"] + 1
    table = results_table(puzzle, why, plays)

    fresh = []
    for w in puzzle["words"]:
        k = why["words"][w["id"]]
        for p in plays:
            x = features(p["persona"], w["topic"], k["in_headline"], k["fame"], k["level"], k["crossings"] / len(w["answer"]))
            y = next(r for r in table if r["word"] == w["id"])["readers"][p["persona"]]["solved"]
            fresh.append((x, bool(y)))
            new["observations"].append({"round": rnd, "x": [round(v, 4) for v in x], "solved": bool(y)})
    old_table = Beliefs(**state["beliefs"]).table()
    fitted = Beliefs.fit([(o["x"], o["solved"], FORGET ** (rnd - o["round"])) for o in new["observations"]])
    if settings.step_back:
        beliefs, base, share, mark = settle(state, fitted, fresh)
        new.update(beliefs=beliefs.dump(), beliefs_before_last_change=base.dump(), step=share)
    else:
        beliefs, share, mark = fitted, 1.0, None
        new["beliefs"] = fitted.dump()
    new_table = beliefs.table()

    kept, retired = judge_rules(state["rules"], table)
    solved = {p["persona"]: p["words_solved"] for p in plays}
    nets = [*why.get("safety_nets", []), *(n for p in plays for n in p.get("safety_nets", []))]
    question = json.dumps({
        "solved_out_of_8": solved, "target": list(TARGET), "words": table,
        "house_rules_now": [{k: r[k] for k in ("id", "rule", "who", "aim", "tested", "held")} for r in kept],
        "earlier_rounds": state["history"]}, ensure_ascii=False, indent=1)
    try:
        out = ask(llm, nets, "creator_reflects", settings.creator_model, settings.creator_effort, REFLECT, question, SHAPE,
                  backup=settings.creator_backup)
    except NoAnswer:
        nets.append("the model could not reflect on this round, so it learned from the numbers only")
        out = {"diagnosis": ["No written findings this round. The numbers were still learned from."], "new_rules": [], "drop_rules": []}

    for r in [r for r in kept if r["id"] in out["drop_rules"]]:
        kept.remove(r)
        retired.append({**r, "reason": "the creator judged that these plays speak against it"})
    answers, added, refused = {w["answer"].lower() for w in puzzle["words"]}, [], []
    for r in out["new_rules"][:2]:
        text = r["rule"].strip()
        no = rule_refused(r, solved)
        if no:
            refused.append(f"Did not take the rule “{text}”: {no}")
            continue
        if len(text.split()) <= 35 and not answers & set(text.lower().replace(".", " ").replace(",", " ").split()):
            added.append({"id": f"r{rnd}{'ab'[len(added)]}", "rule": text, "who": r["who"], "aim": r["aim"],
                          "because": r["because"], "added_after_round": rnd, "tested": 0, "held": 0})
    rules = kept + added
    while len(rules) > settings.max_rules:
        worst = min(rules, key=lambda r: ((r["held"] + 1) / (r["tested"] + 2), -r["tested"]))
        rules.remove(worst)
        retired.append({**worst, "reason": "least proven, to stay within the rule limit"})
    new["rules"], new["version"] = rules, rnd
    new["retired_rules"] = state["retired_rules"] + retired
    new["history"] = state["history"] + [{"round": rnd, "news_date": puzzle["news_date"], "solved": solved}]

    changes = []
    if mark and mark["verdict"] == "worse":
        changes.append(f"Went back: the last change predicted these plays worse than the version before it, so it took {share:.0%} of a step from there")
    changes += [f"Belief changed, {m}" for m in biggest_moves(old_table, new_table)]
    changes += [f"New rule {r['id']} ({r['who']}, should be {r['aim']}): {r['rule']}" for r in added]
    changes += [f"Dropped rule {r['id']}: {r['rule']} ({r['reason']})" for r in retired]
    entry = {"round": rnd, "news_date": puzzle["news_date"], "played_by": f"creator v{rnd - 1}", "solved": solved,
             "expected": why["expected_solved"], "distance_from_target": sum(map(miss_distance, solved.values())),
             "on_target": sum(miss_distance(s) == 0 for s in solved.values()),
             "signals": {p: signal(s) for p, s in solved.items()}, "last_change": mark, "step": share,
             "refused": refused, "safety_nets": nets,
             "sent_back": [f"{b['answer']}, “{b['clue']}”: {b['why']}" for b in why.get("rejected", [])],
             "diagnosis": out["diagnosis"], "changes": changes or ["Nothing: the plays gave no reason to change"],
             "beliefs_before": old_table, "beliefs_after": new_table,
             "rules_now": [{k: r[k] for k in ("id", "rule", "who", "aim", "tested", "held")} for r in rules]}
    return new, entry
