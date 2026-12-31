"""python -m unittest discover tests      (offline, a few seconds, no key)"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from newscross import checker, demo, models, news, policy, report
from newscross.beliefs import Beliefs, chance_on_target, count_distribution, features
from newscross.coach import judge_rules, learn
from newscross.config import PERSONAS, Settings
from newscross.creator import CannotBuild, Creator, clue_problem, new_state, quoted, tidy
from newscross.llm import NoAnswer, OpenAI, OutOfBudget, ask
from newscross.loop import Run
from newscross.player import Player, Referee, player_view

QUIET = lambda *_: None


def settings():
    s = Settings()
    s.layouts = 15
    return s


def puzzle(day="d1"):
    p, why = Creator(demo.StandIn(), settings(), new_state()).make(demo.news(day), day, "t", QUIET)
    return p, why


class Grid(unittest.TestCase):
    def test_every_puzzle_is_legal(self):
        for d in "abcdef":
            p, _ = puzzle(d)
            self.assertEqual(checker.problems(p), [])
            self.assertEqual(len({w["source"]["url"] for w in p["words"]}), 8)
            topics = [w["topic"] for w in p["words"]]
            self.assertTrue(all(topics.count(t) >= 2 for t in ("sports", "entertainment", "current_affairs")))

    def test_checker_sees_a_wrong_letter(self):
        p, _ = puzzle()
        w = p["words"][0]
        row = p["grid"][w["row"] - 1]
        p["grid"][w["row"] - 1] = row[:w["col"] - 1] + ("Z" if row[w["col"] - 1] != "Z" else "Q") + row[w["col"]:]
        self.assertTrue(checker.problems(p))


class Fairness(unittest.TestCase):
    def test_player_is_never_given_an_answer(self):
        """Every prompt the player gets is recorded. An answer may only be there through the day's own
        headlines and stories, or once the player has solved it."""
        p, why = puzzle()
        seen = []

        class Spy(demo.StandIn):
            def json(self, role, model, effort, system, user, shape, salt=""):
                seen.append((role, system, user))
                return super().json(role, model, effort, system, user, shape, salt)
        player = Player(Spy(), settings())
        for persona in PERSONAS:
            stories = demo.news("d1")
            mem = player.read(persona, stories)
            player.play(persona, p, {"notes": ["-"], "headlines": ["-"]})
            self.assertEqual(sorted(mem["headlines"]), sorted(s["title"] for s in stories))
        for role, system, user in seen:
            if role == "player_moves":
                before_solved = user.split("SOLVED")[0]
                for w in p["words"]:
                    self.assertNotIn(w["answer"], before_solved.upper())
                    self.assertNotIn(w["source"]["url"], user)
                    self.assertNotIn(why["words"][w["id"]]["evidence"], user)
        self.assertEqual({k for v in player_view(p) for k in v}, {"id", "length", "clue"})

    def test_reads_in_full_only_its_own_topic(self):
        got = {}

        class Spy(demo.StandIn):
            def player_reads(self, system, user, salt):
                got["text"] = user
                return super().player_reads(system, user, salt)
        stories = demo.news("d1")
        for persona, (topic, _) in PERSONAS.items():
            Player(Spy(), settings()).read(persona, stories)
            for s in stories:
                (self.assertIn if s["topic"] == topic else self.assertNotIn)(s["text"][:40], got["text"])

    def test_gives_up_exactly_at_the_limit(self):
        p, _ = puzzle()
        for persona, (_, limit) in PERSONAS.items():
            r = Referee(p, persona)
            n = 0
            while not r.over:
                r.judge(r.open()[0], "")
                n += 1
            self.assertEqual(n, limit)

    def test_missed_word_reopens_only_with_a_new_letter(self):
        p, _ = puzzle()
        r = Referee(p, "current_affairs_fan")
        first = p["words"][0]["id"]
        r.judge(first, "")
        self.assertNotIn(first, r.open())
        for w in p["words"][1:]:
            r.judge(w["id"], w["answer"])
        self.assertIn(first, r.open())


class Learning(unittest.TestCase):
    def test_beliefs_follow_the_results(self):
        x = features("sports_fan", "entertainment", False, 1, "hard", 0.3)
        start = Beliefs().p(x)
        self.assertLess(Beliefs.fit([(x, 0, 1)] * 12).p(x), start)
        self.assertGreater(Beliefs.fit([(x, 1, 1)] * 12).p(x), start)

    def test_a_run_of_surprises_does_not_throw_the_fit_off(self):
        x = features("sports_fan", "sports", True, 1, "easy", 0.3)       # expected to be solved nearly always
        chances = [Beliefs.fit([(x, 0, 1)] * n).p(x) for n in (0, 1, 3, 5, 8, 20, 60)]
        self.assertEqual(chances, sorted(chances, reverse=True))
        self.assertLess(chances[-1], 0.2)

    def test_counting(self):
        self.assertAlmostEqual(sum(count_distribution([.3, .5, .9])), 1)
        self.assertAlmostEqual(chance_on_target([1] * 5 + [0] * 3), 1)

    def test_a_rule_that_does_not_hold_is_dropped(self):
        rule = {"id": "r1a", "rule": "x", "who": "everyone", "aim": "easier", "tested": 1, "held": 0}
        row = {"readers": {p: {"solved": False, "expected": 0.6} for p in PERSONAS}}
        kept, retired = judge_rules([rule], [row])
        self.assertEqual((len(kept), len(retired)), (0, 1))

    def test_whole_run_offline(self):
        with tempfile.TemporaryDirectory() as t:
            run = Run(Path(t) / "_demo", settings(), demo.StandIn(), demo.news, QUIET)
            run.train(["a", "b"])
            run.final(["c"])
            run.compare(["c"], takes=2, ablation=True)
            log = json.loads((run.dir / "improvement_log.json").read_text(encoding="utf-8"))
            self.assertEqual([e["round"] for e in log], [1, 2])
            self.assertEqual(len({e["player_fingerprint"] for e in log}), 1)
            final = json.loads((run.dir / "final" / "final-1.json").read_text(encoding="utf-8"))
            same = json.loads((run.dir / "compare" / "c-learned.json").read_text(encoding="utf-8"))["puzzle"]
            self.assertEqual(final["grid"], same["grid"])
            self.assertEqual(checker.problems(final), [])
            with self.assertRaises(SystemExit):
                run.final(["a"])

    def test_a_comparison_that_stopped_early_names_what_is_missing(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t) / "compare"
            folder.mkdir()
            for name, solved in (("2026-01-01-first", 7), ("2026-01-01-learned", 6), ("2026-01-01-learned_no_rules", 7),
                                 ("2026-01-02-first", 5), ("2026-01-02-learned", 8), ("2026-01-03-first", 5)):
                plays = [[{"words_solved": solved}] * 3] * 2
                (folder / f"{name}.json").write_text(json.dumps({"plays": plays}), encoding="utf-8")
            got = report.comparison(t)
            self.assertEqual(list(got["arms"]), ["first", "learned"])       # only what both days have
            self.assertEqual((got["arms"]["first"]["plays"], got["arms"]["learned"]["on_target"]), (12, 0.5))
            self.assertIn(["2026-01-02", "learned_no_rules"], got["unfinished"])
            self.assertIn(["2026-01-03", "learned"], got["unfinished"])
            self.assertEqual(len(got["rows"]), 6)


def broken(times, *roles):
    """A stand-in whose model fails the first `times` calls of the given roles."""
    class Broken(demo.StandIn):
        left, asked = times, []

        def json(self, role, model, effort, system, user, shape, salt=""):
            self.asked.append((role, model))
            if role in roles and Broken.left > 0:
                Broken.left -= 1
                raise NoAnswer("test")
            return super().json(role, model, effort, system, user, shape, salt)
    return Broken()


class SafetyNets(unittest.TestCase):
    """What happens when something fails. Every net leaves a note, and none of them invents a result."""

    def make(self, llm, day="d1", stories=None):
        return Creator(llm, settings(), new_state()).make(stories or demo.news(day), day, "t", QUIET)

    def test_a_failed_answer_is_asked_for_again(self):
        p, why = self.make(broken(1, "creator_checks"))
        self.assertEqual(checker.problems(p), [])
        self.assertIn("asked again", why["safety_nets"][0])

    def test_a_backup_model_only_steps_in_when_one_is_set(self):
        notes, llm = [], broken(2, "creator_checks")
        ask(llm, notes, "creator_checks", "first", "low", "", "### item 1", {}, backup="second")
        self.assertEqual([m for _, m in llm.asked], ["first", "first", "second"])
        self.assertIn("second stepped in for first", notes[-1])
        with self.assertRaises(NoAnswer):
            ask(broken(2, "creator_checks"), [], "creator_checks", "first", "low", "", "### item 1", {})

    def test_too_few_words_means_reading_more_stories(self):
        class Shy(demo.StandIn):          # offers nothing from most of the first stories
            asked = 0

            def creator_proposes(self, system, user, salt):
                Shy.asked += 1
                out = super().creator_proposes(system, user, salt)
                return {"items": out["items"][:1] if Shy.asked <= 4 else out["items"]}
        p, why = self.make(Shy())
        self.assertEqual(checker.problems(p), [])
        self.assertTrue(any("read more stories" in n for n in why["safety_nets"]))

    def test_a_thin_day_loosens_the_mix_but_never_the_rules(self):
        stories = [s for s in demo.news("d1") if s["topic"] != "entertainment"] + [s for s in demo.news("d1") if s["topic"] == "entertainment"][:1]
        p, why = self.make(demo.StandIn(), stories=stories)
        self.assertEqual(checker.problems(p), [])
        self.assertTrue(any("instead of 2 from a reader" in n for n in why["safety_nets"]))

    def test_no_puzzle_is_made_up_when_nothing_works(self):
        class NeverTrue(demo.StandIn):
            def creator_checks(self, system, user, salt):
                return {"items": []}
        with self.assertRaises(CannotBuild):
            self.make(NeverTrue())

    def test_the_player_is_never_swapped(self):
        p, _ = puzzle()
        llm, s = broken(99, "player_moves"), settings()
        s.creator_backup = "gpt-6.1-terra"
        with self.assertRaises(NoAnswer):
            Player(llm, s).play("sports_fan", p, {"notes": ["-"], "headlines": ["-"]})
        self.assertEqual({m for _, m in llm.asked}, {s.player_model})

    def test_it_still_learns_from_numbers_when_the_model_cannot_reflect(self):
        p, why = puzzle()
        player = Player(demo.StandIn(), settings())
        plays = [player.play(x, p, player.read(x, demo.news("d1"))) for x in PERSONAS]
        new, entry = learn(broken(2, "creator_reflects"), settings(), new_state(), p, why, plays)
        self.assertNotEqual(new["beliefs"], new_state()["beliefs"])
        self.assertIn("numbers only", entry["safety_nets"][-1])


class Editing(unittest.TestCase):
    """The clue editor may only make a clue better, never less true."""

    def make(self, truth):
        class Editor(demo.StandIn):
            def creator_edits(self, system, user, salt):
                return {"items": [{"id": i, "clue": f"Fresh wording number {i}."} for i in re.findall(r"### item (\d+)", user)]}

            def creator_checks(self, system, user, salt):
                out = super().creator_checks(system, user, salt)
                for item, block in zip(out["items"], user.split("### item ")[1:]):
                    if "Fresh wording" in block:
                        item["facts"] = [{"fact": "it is fresh", "quote": truth}]
                return out
        return Creator(Editor(), settings(), new_state()).make(demo.news("d1"), "d1", "t", QUIET)

    def test_an_edited_clue_is_used_and_its_draft_is_kept(self):
        p, why = self.make("was the talk of the day")
        self.assertTrue(all(w["clue"].startswith("Fresh wording") for w in p["words"]))
        self.assertTrue(all(not w["draft"].startswith("Fresh") for w in why["words"].values()))

    def test_the_blind_test_sees_no_story_and_never_two_clues_for_one_word(self):
        asked = []

        class Spy(demo.StandIn):
            def creator_guesses(self, system, user, salt):
                asked.append(user)
                return super().creator_guesses(system, user, salt)
        stories = demo.news("d1")
        p, why = Creator(Spy(), settings(), new_state()).make(stories, "d1", "t", QUIET)
        self.assertEqual(len(asked), 2)                        # medium, hard. No edits in the demo, so no more
        for text in asked:
            self.assertFalse(any("talk of the day" in line for line in text.splitlines()))
            clues = text.split("CLUES\n")[1]
            for w in demo.WORDS_KNOWN.values():
                self.assertFalse(w["easy"] in clues and w["hard"] in clues and w["easy"] != w["hard"])
        self.assertGreater(why["candidates"]["guessable"], 0)
        for w in p["words"]:
            if why["words"][w["id"]]["level"] == "hard":
                self.assertFalse(demo.no_paper_needed(w["answer"], w["clue"]))

    def test_the_blind_test_does_not_touch_what_the_creator_believes(self):
        class NobodyKnows(demo.StandIn):
            def creator_guesses(self, system, user, salt):
                return {"items": []}
        for llm in (demo.StandIn(), NobodyKnows()):
            c = Creator(llm, settings(), new_state())
            c.make(demo.news("d1"), "d1", "t", QUIET)
            self.assertEqual(c.beliefs.dump(), Beliefs().dump())
            self.assertEqual(c.state, new_state())

    def test_an_edit_that_makes_a_clue_guessable_is_undone(self):
        class Loose(demo.StandIn):
            def creator_edits(self, system, user, salt):
                return {"items": [{"id": i, "clue": f"Everyone knows this one, number {i}"} for i in re.findall(r"### item (\d+)", user)]}
        c = Creator(Loose(), settings(), new_state())
        real = c.blind_test

        def all_known(pairs):
            pairs = list(pairs)
            real(pairs)
            c.blind.update({p: "Everyone knows" in p[1] for p in pairs})
        c.blind_test = all_known
        p, why = c.make(demo.news("d1"), "d1", "t", QUIET)
        for w in p["words"]:
            self.assertEqual("Everyone" in w["clue"], why["words"][w["id"]]["level"] == "easy")

    def test_an_edited_clue_that_the_story_does_not_prove_goes_back_to_its_draft(self):
        p, why = self.make("")
        self.assertFalse(any("Fresh" in w["clue"] for w in p["words"]))
        self.assertEqual(len(why["rejected"]), 8)
        self.assertIn("does not say", why["rejected"][0]["why"])


class Policy(unittest.TestCase):
    """What a good and a bad result do."""
    GOOD, HARD = dict.fromkeys(PERSONAS, 5), dict.fromkeys(PERSONAS, 2)

    def rule(self, who="everyone", aim="easier"):
        return {"who": who, "aim": aim}

    def test_no_new_rule_after_a_good_round(self):
        self.assertTrue(policy.rule_refused(self.rule(), self.GOOD))

    def test_a_rule_must_push_the_way_the_reader_needs(self):
        self.assertFalse(policy.rule_refused(self.rule(), self.HARD))
        self.assertTrue(policy.rule_refused(self.rule(aim="harder"), self.HARD))
        mixed = {**self.GOOD, "sports_fan": 8}
        self.assertFalse(policy.rule_refused(self.rule("sports_fan", "harder"), mixed))
        self.assertTrue(policy.rule_refused(self.rule("entertainment_fan", "harder"), mixed))
        self.assertTrue(policy.rule_refused(self.rule("everyone", "harder"), mixed))

    def test_a_change_that_made_things_worse_is_taken_back(self):
        x = features("sports_fan", "sports", True, 1, "easy", 0.3)
        good, bad = Beliefs.fit([(x, 1, 1)] * 20), Beliefs.fit([(x, 0, 1)] * 20)
        solved = [(x, True)] * 23 + [(x, False)]
        state = {"beliefs": bad.dump(), "beliefs_before_last_change": good.dump(), "step": 1.0}
        new, base, share, mark = policy.settle(state, good, solved)
        self.assertEqual((mark["verdict"], share), ("worse", 0.5))
        self.assertGreater(new.p(x), 0.6)
        state = {"beliefs": good.dump(), "beliefs_before_last_change": bad.dump(), "step": 0.5}
        _, _, share, mark = policy.settle(state, good, solved)
        self.assertEqual((mark["verdict"], share), ("better", 1.0))

    def test_no_verdict_on_a_change_that_made_no_difference(self):
        x = features("sports_fan", "sports", True, 1, "easy", 0.3)
        b = Beliefs()
        self.assertEqual(policy.exam(b, b, [(x, True), (x, False)])["verdict"], "too close to call")


class ModelChoice(unittest.TestCase):
    def test_climbs_only_as_far_as_needed(self):
        class Picky(demo.StandIn):        # calls the first model's clues untrue
            tested = 0

            def editor_judges(self, system, user, salt):
                Picky.tested += 1
                out = super().editor_judges(system, user, salt)
                return {"items": [{**i, "true_to_story": Picky.tested > 1} for i in out["items"]]}
        r = models.climb(Picky(), settings(), demo.news, ["d1"], QUIET)
        self.assertEqual([s["creator"] for s in r["steps"]], ["luna", "luna-high"])
        self.assertEqual(r["use"], "luna-high")
        self.assertIn("true_to_story", r["steps"][0]["why_not"])


class Words(unittest.TestCase):
    def test_clue_filter(self):
        self.assertTrue(clue_problem("The bowler who took six", "BOWLERS"))
        self.assertTrue(clue_problem("He bats for the team in blue", "BATS"))
        self.assertTrue(clue_problem("A budgetary plan for the coming year", "BUDGET"))
        self.assertFalse(clue_problem("Annual spending plan that raised school funding", "BUDGET"))

    def test_half_a_name_is_not_a_clue(self):
        self.assertTrue(clue_problem("Mathur took home the prize on a reality show", "MINI", "Mini Mathur"))
        self.assertFalse(clue_problem("Host who took home the prize on a reality show", "MINI", "Mini Mathur"))
        self.assertFalse(clue_problem("City that will host a chess event for three years", "CHENNAI", "Chennai"))

    def test_clues_all_look_the_same(self):
        self.assertEqual(tidy("Batter who scored 137 against South Africa?"), "Batter who scored 137 against South Africa")
        self.assertEqual(tidy("Who scored 137 against South Africa?"), "Who scored 137 against South Africa?")
        self.assertEqual(tidy("India\u2019s  \u201cnew\u201d captain."), "India's \"new\" captain")

    def test_a_quote_must_come_from_the_story(self):
        story = "Rahman said a good tune could calm an angry director."
        self.assertTrue(quoted("a good tune could calm an angry director", story))
        self.assertFalse(quoted("he won two Oscars", story))
        self.assertFalse(quoted("", story))

    def test_story_parser(self):
        body = "Kohli\u2019s hundred lifted the side. " * 20
        page = ('<script type="application/ld+json">' + json.dumps({"@graph": [{
            "@type": "NewsArticle", "headline": "Kohli &amp; co win", "datePublished": "2026-12-28T20:10:00Z", "articleBody": body}]}) + "</script>")
        title, day, text = news.parse_story("https://x/y", page)
        self.assertEqual((title, day), ("Kohli & co win", "2026-12-29"))     # 1:40 AM next day in India
        self.assertIn("KOHLI", news.words_in(text))

    def test_dates_as_papers_write_them(self):
        for text in ("2026-12-22T23:50:00+05:30", "2026-12-22T18:20:00Z", "Dec 22, 2026, 23:50 IST", "December 22, 2026 11:50 PM IST"):
            t = news.when_published(text)
            self.assertEqual((t.date().isoformat(), t.hour, t.minute), ("2026-12-22", 23, 50), text)
        self.assertIsNone(news.when_published("yesterday"))
        with self.assertRaises(ValueError):
            news.parse_story("https://x/y", "<p>" + "No date here. " * 60 + "</p>")

    def test_topics_and_skips(self):
        self.assertEqual(news.topic_of("https://a.com/article/sports/cricket/kohli-hits-ton-123/"), "sports")
        self.assertEqual(news.topic_of("https://a.com/article/entertainment/bollywood/x-1/"), "entertainment")
        self.assertEqual(news.topic_of("https://a.com/business/economy/x/article1.ece"), "current_affairs")
        self.assertTrue(news.SKIP.search("https://a.com/article/cities/man-dies-in-crash/"))
        self.assertFalse(news.SKIP.search("https://a.com/article/education/buddies-and-studies/"))


class Money(unittest.TestCase):
    def test_cache_and_budget(self):
        with tempfile.TemporaryDirectory() as t:
            llm = OpenAI(0.001, cache_dir=t, key="none")
            calls = []
            llm._post = lambda body: calls.append(1) or {
                "status": "completed", "usage": {"input_tokens": 1000, "output_tokens": 1000},
                "output": [{"type": "reasoning"}, {"type": "message", "content": [{"type": "output_text", "text": "{\"a\": 1}"}]}]}
            ask = lambda q: llm.json("x", "gpt-6.2-sol", "low", "s", q, {})
            self.assertEqual(ask("q"), {"a": 1})
            self.assertEqual(ask("q"), {"a": 1})
            self.assertEqual(len(calls), 1)
            self.assertAlmostEqual(llm.spent, 0.012)
            with self.assertRaises(OutOfBudget):
                ask("another")


if __name__ == "__main__":
    unittest.main()
