"""python -m unittest discover tests      (offline, a few seconds, no key)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from newscross import checker, demo, news
from newscross.beliefs import Beliefs, chance_on_target, count_distribution, features
from newscross.coach import judge_rules
from newscross.config import PERSONAS, Settings
from newscross.creator import Creator, clue_problem, new_state
from newscross.llm import OpenAI, OutOfBudget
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
            run.compare(["c"], takes=2)
            log = json.loads((run.dir / "improvement_log.json").read_text(encoding="utf-8"))
            self.assertEqual([e["round"] for e in log], [1, 2])
            self.assertEqual(len({e["player_fingerprint"] for e in log}), 1)
            final = json.loads((run.dir / "final" / "final-1.json").read_text(encoding="utf-8"))
            same = json.loads((run.dir / "compare" / "c-learned.json").read_text(encoding="utf-8"))["puzzle"]
            self.assertEqual(final["grid"], same["grid"])
            self.assertEqual(checker.problems(final), [])
            with self.assertRaises(SystemExit):
                run.final(["a"])


class Words(unittest.TestCase):
    def test_clue_filter(self):
        self.assertTrue(clue_problem("The bowler who took six", "BOWLERS"))
        self.assertTrue(clue_problem("He bats for the team in blue", "BATS"))
        self.assertTrue(clue_problem("A budgetary plan for the coming year", "BUDGET"))
        self.assertFalse(clue_problem("Annual spending plan that raised school funding", "BUDGET"))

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
