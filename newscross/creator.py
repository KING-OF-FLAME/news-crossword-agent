"""The creator: turns one day's stories into a crossword, using what it has learned so far.

1. Propose: the model reads the day's biggest stories and offers words, each with an easy, a medium and a
   hard clue and the sentence that proves it.
2. Filter: code drops any word that is not literally in its story, any clue that gives its answer away.
3. Plan: code builds hundreds of legal grids and, with the current beliefs, picks the words and clue
   levels that give all three personas the best chance of solving 5 or 6.
4. Check: the model fact-checks the 8 chosen clues against their stories. A failed clue is banned and the
   plan is made again."""
import copy
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor
from .beliefs import LEVELS, Beliefs, chance_on_target, features
from .config import PERSONAS, WORDS
from .grid import fill, numbered
from .llm import BOOL, INT, STR, array, schema
from .news import plain, words_in

PROPOSE = """You write clues for a daily news crossword that ordinary Indian readers enjoy with their tea.
Read each story and offer up to 3 answer words from it.

Answer words
- One single word, 3 to 9 letters, A to Z only, exactly as it is spelled in the story. No abbreviations, no plurals of convenience.
- Something a reader would be glad to have remembered: a person's surname or first name, a team, a place, a film, a company, an object, or a strong everyday word at the heart of the story.
- Skip stories about death, violence or tragedy. This is a game.

Clues: write three for every word, all true and all pointing to that one answer
- easy: names the event plainly, so anyone who saw the news knows it.
- medium: gives the main fact without the most obvious name.
- hard: comes at it from a detail deeper in the story, still fair.
- 5 to 14 words each. Specific beats clever. A light touch of wit is welcome.
- Never use the answer, part of it, or a word from the same root. Never write "in the news" or "mentioned in the article".
- Someone who solves the word should feel "of course", so the clue must fit only this answer.

Also give
- evidence: one sentence copied exactly from the story that contains the answer and supports the clues.
- fame: 0 if only this story's readers would know the word, 1 if many people know it, 2 if nearly everyone does.
- fun: 1 to 5, how much you would enjoy meeting this word in a puzzle.
{playbook}"""

CHECK = """You check a news crossword before it is printed. For each item you get the answer, the clue and the story.
- supported: every fact in the clue is stated in the story.
- fair: a person who read the story could reach this answer, and no other word in the story of the same length fits the clue equally well.
- gives_away: the clue contains the answer, its root, or a translation of it.
Give a short reason only when something is wrong."""

PROPOSE_SHAPE = schema(items=array(schema(
    story=STR, answer=STR, evidence=STR, easy=STR, medium=STR, hard=STR, fame=INT, fun=INT)))
CHECK_SHAPE = schema(items=array(schema(id=STR, supported=BOOL, fair=BOOL, gives_away=BOOL, reason=STR)))


class CannotBuild(RuntimeError):
    pass


def new_state():
    """Creator v0: common-sense beliefs, an empty playbook, no experience."""
    b = Beliefs()
    return {"version": 0, "beliefs": b.dump(), "rules": [], "retired_rules": [], "observations": [], "history": []}


def clue_problem(clue, answer):
    text = re.sub(r"[^A-Z ]", "", plain(clue))
    if answer in text.replace(" ", ""):
        return "contains the answer"
    root = answer[:max(4, len(answer) - 2)]
    if len(answer) >= 4 and any(w.startswith(root) or (len(w) >= 4 and answer.startswith(w)) for w in text.split()):
        return "shares a root with the answer"
    if not 3 <= len(clue.split()) <= 18:
        return "wrong length"
    return ""


class Creator:
    def __init__(self, llm, settings, state):
        self.llm, self.s, self.state = llm, settings, state
        self.beliefs = Beliefs(**state["beliefs"])

    # --- 1 and 2: propose and filter --------------------------------------------------------------
    def playbook_text(self):
        rules = self.state["rules"]
        if not rules:
            return ""
        return "\nHOUSE RULES you learned from watching people play your earlier puzzles\n" + "\n".join(
            f"- {r['rule']}" for r in rules)

    def candidates(self, stories):
        chosen = []
        for topic, n in self.s.propose_articles.items():
            chosen += [s for s in stories if s["topic"] == topic][:n]
        batches = [chosen[i::4] for i in range(4)]
        system = PROPOSE.format(playbook=self.playbook_text())

        def ask(batch):
            text = "\n\n".join(f"### story {s['id']}\n{s['title']}\n{s['text'][:self.s.article_chars]}" for s in batch)
            return self.llm.json("creator_proposes", self.s.creator_model, self.s.creator_effort, system, text,
                                 PROPOSE_SHAPE)["items"]
        with ThreadPoolExecutor(4) as ex:
            raw = [it for part in ex.map(ask, [b for b in batches if b]) for it in part]

        by_id = {s["id"]: s for s in stories}
        heads = set().union(*(words_in(s["title"]) for s in stories))
        good, dropped, seen = [], {}, set()
        for it in raw:
            answer, story = it["answer"].strip().upper(), by_id.get(it["story"].replace("story", "").strip())
            why = ""
            if not re.fullmatch(r"[A-Z]{3,9}", answer):
                why = "not one word of 3 to 9 letters"
            elif not story or answer not in words_in(story["title"] + " " + story["text"]):
                why = "answer is not in the story"
            elif re.sub(r"\W+", "", plain(it["evidence"])) not in re.sub(r"\W+", "", plain(story["title"] + " " + story["text"])):
                why = "evidence is not in the story"
            elif answer in seen:
                why = "same answer twice"
            clues = {lv: it[lv].strip() for lv in LEVELS if not clue_problem(it[lv], answer)} if not why else {}
            if not why and not clues:
                why = "every clue gives it away"
            if why:
                dropped[why] = dropped.get(why, 0) + 1
                continue
            seen.add(answer)
            good.append({"answer": answer, "topic": story["topic"], "story": story["id"], "clues": clues,
                         "evidence": it["evidence"], "in_headline": answer in heads,
                         "fame": min(max(it["fame"], 0), 2), "fun": min(max(it["fun"], 1), 5)})
        return good, {"offered": len(raw), "kept": len(good), "dropped": dropped}

    # --- 3: plan ----------------------------------------------------------------------------------
    def chances(self, cand, level, cross_share):
        return [self.beliefs.p(features(p, cand["topic"], cand["in_headline"], cand["fame"], level, cross_share))
                for p in PERSONAS]

    def best_levels(self, cands, shares, banned):
        """Pick a clue level for each word, one word at a time, until no change helps."""
        opts = [[lv for lv in c["clues"] if (c["answer"], lv) not in banned] for c in cands]
        if not all(opts):
            return None
        table = [{lv: self.chances(c, lv, s) for lv in o} for c, s, o in zip(cands, shares, opts)]
        pick = ["medium" if "medium" in o else o[0] for o in opts]

        def value(levels):
            cols = zip(*(table[i][lv] for i, lv in enumerate(levels)))
            hits = [chance_on_target(list(ps)) for ps in cols]
            return sum(hits) + min(hits), hits
        best, hits = value(pick)
        moved = True
        while moved:
            moved = False
            for i, o in enumerate(opts):
                for lv in o:
                    if lv != pick[i]:
                        trial = pick[:i] + [lv] + pick[i + 1:]
                        v, h = value(trial)
                        if v > best + 1e-9:
                            best, hits, pick, moved = v, h, trial, True
        expected = [sum(table[i][lv][k] for i, lv in enumerate(pick)) for k in range(3)]
        return best, pick, hits, expected

    def plan(self, cands, banned, rng):
        by = {c["answer"]: c for c in cands}
        words = [a for a, c in by.items() if any((a, lv) not in banned for lv in c["clues"])]

        def allowed(chosen, w):
            c, cs = by[w], [by[x] for x in chosen]
            left = WORDS - len(cs) - 1
            topics = [x["topic"] for x in cs] + [c["topic"]]
            if sum(x["story"] == c["story"] for x in cs):         # one word per story keeps it a tour of the day
                return False
            if topics.count(c["topic"]) > (1 if c["topic"] == "other" else 4):
                return False
            need = sum(max(0, 2 - topics.count(t)) for t in ("sports", "entertainment", "current_affairs"))
            return need <= left                                    # every persona gets at least 2 words of its own

        best, legal = None, 0
        for _ in range(self.s.layouts * 100):
            if legal >= self.s.layouts:
                break
            order = sorted(words, key=lambda w: rng.random() ** (1 / by[w]["fun"]), reverse=True)
            g = fill(order, rng, allowed)
            if not g:
                continue
            legal += 1
            cs = [by[p[0]] for p in g.placed]
            crossings = [g.crossing_count(i) for i in range(WORDS)]
            res = self.best_levels(cs, [k / len(c["answer"]) for k, c in zip(crossings, cs)], banned)
            if not res:
                continue
            value, levels, hits, expected = res
            value += 0.03 * sum(crossings) / 2 + 0.02 * sum(c["fun"] for c in cs)
            if best is None or value > best["value"]:
                best = {"value": value, "grid": copy.deepcopy(g), "cands": cs, "levels": levels,
                        "hits": hits, "expected": expected, "crossings": crossings}
        if not best:
            raise CannotBuild(f"no legal grid from {len(words)} words")
        return best

    # --- 4: check and finish ----------------------------------------------------------------------
    def failed_clues(self, plan, stories):
        by_id = {s["id"]: s for s in stories}
        text = "\n\n".join(
            f"### item {i}\nanswer: {c['answer']}\nclue: {c['clues'][lv]}\nstory: {by_id[c['story']]['title']}. "
            f"{by_id[c['story']]['text'][:self.s.article_chars]}"
            for i, (c, lv) in enumerate(zip(plan["cands"], plan["levels"])))
        out = self.llm.json("creator_checks", self.s.creator_model, self.s.creator_effort, CHECK, text, CHECK_SHAPE)
        verdict = {re.sub(r"\D", "", x["id"]): x for x in out["items"]}
        bad = []
        for i, (c, lv) in enumerate(zip(plan["cands"], plan["levels"])):
            v = verdict.get(str(i))
            if not v or not v["supported"] or not v["fair"] or v["gives_away"]:
                bad.append({"answer": c["answer"], "level": lv, "clue": c["clues"][lv], "why": v["reason"] if v else "not checked"})
        return bad

    def make(self, stories, day, puzzle_id, log=print):
        cands, stats = self.candidates(stories)
        log(f"  creator v{self.state['version']}: {stats['offered']} words offered, {stats['kept']} kept")
        banned, rejected = set(), []
        rng = random.Random(f"{self.s.seed}-{day}-{self.state['version']}")
        for _ in range(6):
            plan = self.plan(cands, banned, rng)
            bad = self.failed_clues(plan, stories)
            if not bad:
                break
            rejected += bad
            banned |= {(b["answer"], b["level"]) for b in bad}
            log(f"  fact check sent back {len(bad)} clue(s): " + ", ".join(b["answer"] for b in bad))
        else:
            raise CannotBuild("the fact check kept failing")
        return self.finish(plan, stories, day, puzzle_id), {"candidates": stats, "rejected": rejected, "creator_version": self.state["version"],
                                                            **self.explain(plan)}

    def finish(self, plan, stories, day, puzzle_id):
        by_id, g, words = {s["id"]: s for s in stories}, plan["grid"], []
        for i, wid in numbered(g):
            answer, d, r, c = g.placed[i]
            cand, story = plan["cands"][i], by_id[plan["cands"][i]["story"]]
            words.append({"id": wid, "direction": d, "row": r + 1, "col": c + 1, "answer": answer,
                          "clue": cand["clues"][plan["levels"][i]], "topic": cand["topic"],
                          "source": {"title": story["title"], "url": story["url"], "published_date": story["published_date"]}})
        return {"puzzle_id": puzzle_id, "news_date": day, "grid": g.rows(), "words": words, "plays": []}

    def explain(self, plan):
        """Why this puzzle: kept beside the puzzle, never shown to the player."""
        words = {}
        for i, wid in numbered(plan["grid"]):
            c, lv, k = plan["cands"][i], plan["levels"][i], plan["crossings"][i]
            words[wid] = {"level": lv, "in_headline": c["in_headline"], "fame": c["fame"], "crossings": k,
                          "evidence": c["evidence"],
                          "expected": dict(zip(PERSONAS, (round(p, 3) for p in self.chances(c, lv, k / len(c["answer"])))))}
        return {"words": words,
                "expected_solved": dict(zip(PERSONAS, (round(x, 2) for x in plan["expected"]))),
                "chance_on_target": dict(zip(PERSONAS, (round(x, 2) for x in plan["hits"])))}
