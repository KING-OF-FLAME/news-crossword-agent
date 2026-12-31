"""The creator: turns one day's stories into a crossword, using what it has learned so far.

1. Propose: the model reads the day's biggest stories and offers words, each with an easy, a medium and a
   hard clue and the sentence that proves it.
2. Filter: code drops any word that is not literally in its story, any clue that gives its answer away or
   only blanks out half of a name.
   Then a blind test: a cheap model that has only seen the day's headlines tries every medium and hard clue.
   If it gets one, that clue isn't as hard as its label says, and it is thrown out. This only filters clues.
   It never touches the beliefs or the rules: the creator learns from the readers' plays and nothing else.
3. Plan: code builds hundreds of legal grids and, with the current beliefs, picks the words and clue
   levels that give all three personas the best chance of solving 5 or 6.
4. Edit: the model rewrites the 8 chosen clues so that they are worth reading, at the same difficulty.
5. Check: the model has to quote the story for every fact in every clue. If an edited clue fails, its first
   draft gets a chance. If that fails too, the clue is banned and the plan is made again.

If no puzzle comes out, it reads more stories, then loosens its own wishes about the mix. The brief's rules are
never loosened. If that fails too it stops and says so. Every such step is written into the log."""
import copy
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor
from . import checker
from .beliefs import LEVELS, Beliefs, chance_on_target, features
from .config import PERSONAS, WORDS
from .grid import fill, numbered
from .llm import BOOL, INT, STR, NoAnswer, array, ask, schema
from .news import plain, words_in

CRAFT = """How a good clue is built
- Say what the answer is, then add the one detail a reader would retell to a friend: a turn of events, a contrast, an odd number, a remark.
  Flat: Singer whose tour sold 40,000 tickets. Good: Singer who stopped mid-song to find a fan's lost shoe.
  Flat: Minister who attended the opening. Good: Minister who came by bicycle to open a car park.
- It is a phrase that could stand in for the answer, with the same part of speech and number. Not a full sentence, no full stop. A question mark only after a real question.
- For a person, never give the other half of the name. Blanking out half a name is not a clue. Say who they are and what they did.
- It fits only this answer. If two people in the story could match, add what tells them apart.
- Only facts the story states, in the story's own terms. A park is not a garden, an applicant is not a recruit, a plan is not a decision. Leave out what you know from elsewhere, even if it is true.
- Wit comes from the facts. No puns that need explaining, no riddles. 5 to 14 words that read smoothly aloud.
- Never use the answer, part of it, or a word from the same root. Never write "in the news" or "mentioned in the article"."""

PROPOSE = """You write clues for a daily news crossword that ordinary Indian readers enjoy with their tea.
Read each story and offer 2 answer words from it, 3 if the story is rich, fewer only if nothing in it is worth remembering.

Answer words
- One single word, 3 to 9 letters, A to Z only, exactly as it is spelled in the story. No abbreviations, no plurals of convenience.
- Something a reader would be glad to have remembered: a person, a team, a place, a film, a company, an object, or a strong everyday word at the heart of the story. For a person take the part of the name people use.
- Skip stories about death, violence or tragedy. This is a game.

Write three clues for every word, all true and all pointing to that one answer
- easy: names the event plainly, so anyone who saw the news knows it.
- medium: gives the main fact without the most obvious name.
- hard: comes at it from a detail deeper in the story, still fair.

{craft}

Also give
- full: if the answer is part of a person's name, that person's full name as the story prints it. Otherwise just the answer.
- evidence: one sentence copied exactly from the story that contains the answer and supports the clues.
- fame: 0 if only this story's readers would know the word, 1 if many people know it, 2 if nearly everyone does.
- fun: 1 to 5, how much you would enjoy meeting this word in a puzzle.
{playbook}"""

EDIT = """You are the clue editor of a newspaper crossword that people look forward to. The words are chosen and the
drafts are correct, but many are flat. Make each one worth reading. For each item you get the answer, how hard
the clue should be, the draft and the story.
- detail: the liveliest detail the story gives about the answer.
- drafts: three different clues for it.
- clue: the best of your three, or the old draft if that is still better.
Keep the difficulty: an easy clue still names the event plainly, a medium one leaves out the most obvious name,
a hard one comes from deeper in the story.

{craft}
{playbook}"""

CHECK = """You check a news crossword before it is printed. For each item you get the answer, the clue and the story.
- facts: every separate claim the clue makes, also what kind of person or thing it calls the answer. For each, quote
  the words of the story that say it, copied exactly. Leave the quote empty if the story does not say it.
- supported: true only if the story says every one of these facts, in the same sense and as firmly.
- fair: a person who read the story could reach this answer, and no other word in the story of the same length fits the clue equally well.
- gives_away: the clue contains the answer, its root, a translation of it, or the other half of the person's name.
- reads_well: it is a natural phrase that could stand in for the answer, with the same part of speech and number.
Give a short reason only when something is wrong."""

GUESS = """You glanced at today's headlines but did not read a single story. For each crossword clue you get the clue and
the number of letters. Give the one word you would write in, A to Z only, from the headlines and from what an
ordinary well-read person in India knows. Leave it empty if you have no idea."""

GUESS_SHAPE = schema(items=array(schema(id=STR, guess=STR)))
PROPOSE_SHAPE = schema(items=array(schema(
    story=STR, answer=STR, full=STR, evidence=STR, easy=STR, medium=STR, hard=STR, fame=INT, fun=INT)))
EDIT_SHAPE = schema(items=array(schema(id=STR, detail=STR, drafts=array(STR), clue=STR)))
CHECK_SHAPE = schema(items=array(schema(
    id=STR, facts=array(schema(fact=STR, quote=STR)), supported=BOOL, fair=BOOL, gives_away=BOOL, reads_well=BOOL, reason=STR)))
ASKS = ("who", "what", "which", "where", "when", "whose", "whom", "why", "how", "in which", "for which", "at which", "to which")


class CannotBuild(RuntimeError):
    pass


def new_state():
    """Creator v0: common-sense beliefs, an empty playbook, no experience."""
    b = Beliefs()
    return {"version": 0, "beliefs": b.dump(), "rules": [], "retired_rules": [], "observations": [], "history": []}


def tidy(clue):
    """One look for every clue: plain quotes, no full stop, a question mark only after a question."""
    clue = " ".join(clue.translate(str.maketrans("\u2018\u2019\u201c\u201d\u2013\u2014", "''\"\"--")).split())
    if clue.endswith("?") and not clue.lower().startswith(ASKS):
        clue = clue[:-1].rstrip()
    return clue if clue.endswith("..") else clue.rstrip(".")


def clue_problem(clue, answer, full=""):
    text = re.sub(r"[^A-Z ]", "", plain(clue))
    if answer in text.replace(" ", ""):
        return "contains the answer"
    root = answer[:max(4, len(answer) - 2)]
    if len(answer) >= 4 and any(w.startswith(root) or (len(w) >= 4 and answer.startswith(w)) for w in text.split()):
        return "shares a root with the answer"
    rest = {w for w in re.sub(r"[^A-Z ]", " ", plain(full)).split() if len(w) > 2 and w not in (answer, "THE", "AND", "FOR")}
    if rest & set(re.sub(r"[^A-Z ]", " ", plain(clue)).split()):
        return "gives the other half of the name"
    if not 3 <= len(clue.split()) <= 18:
        return "wrong length"
    return ""


def quoted(quote, text):
    """Is this quote really from the story? A model may trim or join a quote, so most of its words must be there."""
    words = re.findall(r"[A-Z0-9]+", plain(quote))
    there = set(re.findall(r"[A-Z0-9]+", plain(text)))
    return bool(words) and sum(w in there for w in words) >= 0.8 * len(words)


class Creator:
    def __init__(self, llm, settings, state):
        self.llm, self.s, self.state = llm, settings, state
        self.beliefs = Beliefs(**state["beliefs"])
        self.notes = []              # safety nets that were needed for this puzzle
        self.blind = {}              # (answer, clue) -> True if someone who never read the story got it
        self.headlines = ""
        self.verdicts = {}           # (answer, clue) -> "" or what was wrong. No clue is ever asked about twice.

    def ask(self, role, system, text, shape):
        who = {"creator_checks": (self.s.checker_model, self.s.checker_effort),
               "creator_edits": (self.s.editor_model, self.s.editor_effort),
               "creator_guesses": (self.s.guesser_model, self.s.guesser_effort)}.get(role, (self.s.creator_model, self.s.creator_effort))
        return ask(self.llm, self.notes, role, *who, system, text, shape, backup=self.s.creator_backup)

    # --- 1 and 2: propose and filter --------------------------------------------------------------
    def playbook_text(self):
        rules = self.state["rules"]
        if not rules:
            return ""
        return "\nHOUSE RULES you learned from watching people play your earlier puzzles\n" + "\n".join(
            f"- {r['rule']}" for r in rules)

    def candidates(self, stories, helping=0):
        """Words from the day's bigger stories. A second helping takes the stories after those."""
        chosen = []
        for topic, n in self.s.propose_articles.items():
            chosen += [s for s in stories if s["topic"] == topic][n * helping:n * (helping + 1)]
        batches = [chosen[i::4] for i in range(4)]
        system = PROPOSE.format(craft=CRAFT, playbook=self.playbook_text())

        def offer(batch):
            text = "\n\n".join(f"### story {s['id']}\n{s['title']}\n{s['text'][:self.s.article_chars]}" for s in batch)
            try:
                return self.ask("creator_proposes", system, text, PROPOSE_SHAPE)["items"]
            except NoAnswer:
                self.notes.append(f"no words from {len(batch)} stories, went on without them")
                return None
        with ThreadPoolExecutor(4) as ex:
            parts = list(ex.map(offer, [b for b in batches if b]))
        if parts and all(p is None for p in parts):
            raise NoAnswer("the creator's model answered none of its questions")
        raw = [it for part in parts for it in part or []]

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
            clues = {lv: tidy(it[lv]) for lv in LEVELS if not clue_problem(it[lv], answer, it["full"])} if not why else {}
            if not why and not clues:
                why = "every clue gives it away"
            if why:
                dropped[why] = dropped.get(why, 0) + 1
                continue
            seen.add(answer)
            good.append({"answer": answer, "topic": story["topic"], "story": story["id"], "clues": clues,
                         "full": it["full"], "drafts": {},          # drafts: what an edited clue said before
                         "evidence": it["evidence"], "in_headline": answer in heads,
                         "fame": min(max(it["fame"], 0), 2), "fun": min(max(it["fun"], 1), 5)})
        return good, {"offered": len(raw), "kept": len(good), "dropped": dropped}

    def blind_test(self, pairs):
        """Which of these (answer, clue) pairs fall to someone who only saw the headlines? Each clue is asked once."""
        todo = [p for p in dict.fromkeys(pairs) if p not in self.blind]
        if not todo:
            return
        text = f"HEADLINES\n{self.headlines}\n\nCLUES\n" + "\n".join(f"{i}. ({len(a)} letters) {clue}" for i, (a, clue) in enumerate(todo))
        try:
            got = {re.sub(r"\D", "", x["id"]): x["guess"] for x in self.ask("creator_guesses", GUESS, text, GUESS_SHAPE)["items"]}
        except NoAnswer:
            self.notes.append(f"the blind test gave no answer for {len(todo)} clues, so they were kept as they are")
            got = {}
        for i, (a, clue) in enumerate(todo):
            self.blind[a, clue] = re.sub(r"[^A-Z]", "", plain(got.get(str(i), ""))) == a

    def drop_guessable(self, cands):
        """Throws out medium and hard clues that need no reading. The two clues of one word go into separate
        questions, because one would give away the other. Easy clues are meant to be easy and are not tested."""
        gone = 0
        for lv in ("medium", "hard"):
            having = [c for c in cands if lv in c["clues"]]
            self.blind_test([(c["answer"], c["clues"][lv]) for c in having])
            for c in having:
                if self.blind.get((c["answer"], c["clues"][lv])):
                    del c["clues"][lv]
                    gone += 1
        cands[:] = [c for c in cands if c["clues"]]
        return gone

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

    def plan(self, cands, banned, rng, loose=False):
        by = {c["answer"]: c for c in cands}
        words = [a for a, c in by.items() if any((a, lv) not in banned for lv in c["clues"])]

        def allowed(chosen, w):
            c, cs = by[w], [by[x] for x in chosen]
            left = WORDS - len(cs) - 1
            topics = [x["topic"] for x in cs] + [c["topic"]]
            if sum(x["story"] == c["story"] for x in cs) > loose:  # one word per story keeps it a tour of the day
                return False
            if topics.count(c["topic"]) > (1 if c["topic"] == "other" else 4):
                return False
            need = sum(max(0, 2 - loose - topics.count(t)) for t in ("sports", "entertainment", "current_affairs"))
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

    # --- 4 and 5: edit, check and finish ----------------------------------------------------------
    def edit(self, plan, stories):
        """Rewrites the chosen clues in place. Every edited clue keeps its draft to fall back on."""
        by_id = {s["id"]: s for s in stories}
        todo = [(i, c, lv) for i, (c, lv) in enumerate(zip(plan["cands"], plan["levels"])) if lv not in c["drafts"]]
        if not todo:
            return
        text = "\n\n".join(f"### item {i}\nanswer: {c['answer']}\ndifficulty: {lv}\ndraft: {c['clues'][lv]}\n"
                           f"story: {by_id[c['story']]['title']}. {by_id[c['story']]['text'][:self.s.article_chars]}" for i, c, lv in todo)
        try:
            out = self.ask("creator_edits", EDIT.format(craft=CRAFT, playbook=self.playbook_text()), text, EDIT_SHAPE)["items"]
        except NoAnswer:
            self.notes.append("the clue editor gave no answer, so the first drafts were used")
            out = []
        better = {re.sub(r"\D", "", x["id"]): x["clue"] for x in out}
        for i, c, lv in todo:
            c["drafts"][lv] = c["clues"][lv]
            clue = tidy(better.get(str(i), ""))
            if clue and not clue_problem(clue, c["answer"], c["full"]):
                c["clues"][lv] = clue
        self.blind_test([(c["answer"], c["clues"][lv]) for _, c, lv in todo if lv != "easy"])
        for i, c, lv in todo:                    # an edit that made a clue guessable is undone: that is not the clue that was planned
            if lv != "easy" and self.blind.get((c["answer"], c["clues"][lv])):
                c["clues"][lv] = c["drafts"][lv]

    def failed_clues(self, plan, stories):
        by_id = {s["id"]: s for s in stories}
        todo = [(i, c, lv) for i, (c, lv) in enumerate(zip(plan["cands"], plan["levels"]))
                if (c["answer"], c["clues"][lv]) not in self.verdicts]
        text = "\n\n".join(
            f"### item {i}\nanswer: {c['answer']}\nclue: {c['clues'][lv]}\nstory: {by_id[c['story']]['title']}. "
            f"{by_id[c['story']]['text'][:self.s.article_chars]}" for i, c, lv in todo)
        out = self.ask("creator_checks", CHECK, text, CHECK_SHAPE)["items"] if todo else []
        got = {re.sub(r"\D", "", x["id"]): x for x in out}
        for i, c, lv in todo:
            v, story = got.get(str(i)), by_id[c["story"]]
            why = "not checked"
            if v:
                unproven = [f["fact"] for f in v["facts"] if not quoted(f["quote"], story["title"] + " " + story["text"])]
                fine = v["supported"] and v["fair"] and v["reads_well"] and not v["gives_away"] and not unproven
                why = "" if fine else v["reason"] or "the story does not say: " + "; ".join(unproven)
            self.verdicts[c["answer"], c["clues"][lv]] = why
        return [{"answer": c["answer"], "level": lv, "clue": c["clues"][lv], "why": why}
                for c, lv in zip(plan["cands"], plan["levels"]) if (why := self.verdicts[c["answer"], c["clues"][lv]])]

    def back_to_draft(self, plan, bad):
        """An edited clue that failed the check gets its first draft back. True if there was one to go back to."""
        back = False
        for b in bad:
            c = next(c for c in plan["cands"] if c["answer"] == b["answer"])
            if c["drafts"].get(b["level"], b["clue"]) != b["clue"]:
                c["clues"][b["level"]], back = c["drafts"][b["level"]], True
        return back

    def make(self, stories, day, puzzle_id, log=print):
        cands, stats = self.candidates(stories)
        self.headlines = "\n".join(f"- {s['title']}" for s in stories)
        guessable = self.drop_guessable(cands)
        log(f"  blind test: threw out {guessable} medium or hard clues that need no reading")
        log(f"  creator v{self.state['version']}: {stats['offered']} words offered, {stats['kept']} kept")
        banned, rejected, thrown = set(), [], 0

        def attempt(loose):
            nonlocal thrown
            why = "the fact check kept failing"
            for _ in range(6):
                # The same dice each time: after a ban the plan changes where it must, not everywhere.
                rng = random.Random(f"{self.s.seed}-{day}-{self.state['version']}-{thrown}")
                plan = self.plan(cands, banned, rng, loose)
                self.edit(plan, stories)
                bad = self.failed_clues(plan, stories)
                if bad and self.back_to_draft(plan, bad):
                    rejected.extend(bad)
                    log("  fact check sent back an edited clue: " + ", ".join(b["answer"] for b in bad))
                    bad = self.failed_clues(plan, stories)
                if bad:
                    rejected.extend(b for b in bad if b not in rejected)
                    banned.update((b["answer"], b["level"]) for b in bad)
                    log(f"  fact check sent back {len(bad)} clue(s): " + ", ".join(b["answer"] for b in bad))
                    continue
                puzzle = self.finish(plan, stories, day, puzzle_id)
                wrong = checker.problems(puzzle)
                if not wrong:
                    return puzzle, plan
                why, thrown = f"the format check failed: {wrong[0]}", thrown + 1
                self.notes.append(f"threw a finished puzzle away before play, {why}")
            raise CannotBuild(why)

        for net in ("", "more stories", "looser mix"):
            if net == "more stories":
                extra, more = self.candidates(stories, helping=1)
                guessable += self.drop_guessable(extra)
                known = {c["answer"] for c in cands}
                cands += [c for c in extra if c["answer"] not in known]
                stats = {"offered": stats["offered"] + more["offered"], "kept": len(cands), "dropped": stats["dropped"]}
                self.notes.append(f"{problem}: read more stories, now {len(cands)} words to choose from")
            elif net:
                self.notes.append(f"{problem}: allowed 2 words from one story and 1 word instead of 2 from a reader's own topic")
            if net:
                log("  safety net: " + self.notes[-1])
            try:
                puzzle, plan = attempt(net == "looser mix")
                break
            except CannotBuild as e:
                problem = str(e)
        else:
            raise CannotBuild(f"no fair puzzle from the news of {day}: {problem}")
        stats["guessable"] = guessable
        return puzzle, {"candidates": stats, "rejected": rejected, "creator_version": self.state["version"],
                        "safety_nets": self.notes, **self.explain(plan)}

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
                          "draft": c["drafts"].get(lv, c["clues"][lv]),
                          "evidence": c["evidence"],
                          "expected": dict(zip(PERSONAS, (round(p, 3) for p in self.chances(c, lv, k / len(c["answer"])))))}
        return {"words": words,
                "expected_solved": dict(zip(PERSONAS, (round(x, 2) for x in plan["expected"]))),
                "chance_on_target": dict(zip(PERSONAS, (round(x, 2) for x in plan["hits"])))}
