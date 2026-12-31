"""The player: one model acting as three readers. It never changes and never sees an answer.

Reading and playing are two separate steps. First each persona reads the day's paper under its own rule
(full stories on its topic, headlines for the rest) and writes down what it would remember. Then the paper
is taken away and it plays from memory, one guess at a time. The referee is plain code: it holds the
answers, says right or wrong, fills in letters and stops the game at the persona's miss limit.

If the player's model fails, it is asked once more and then the run stops and waits. No other model ever takes
its place and no guess is made up, because either would change the player."""
import hashlib
import json
import random
import re
from .config import PERSONAS
from .llm import INT, STR, array, ask, enum, schema

WHO = {
    "sports_fan": "You are a sports fan. You follow cricket, football and other sports closely and read every "
                  "sports story in full. For everything else in the paper you only glance at the headlines.",
    "entertainment_fan": "You are an entertainment fan. You love films, music and celebrity news and read every such "
                         "story in full. For everything else in the paper you only glance at the headlines.",
    "current_affairs_fan": "You are a current affairs fan. You follow politics, business and technology and read every "
                           "such story in full. For everything else in the paper you only glance at the headlines.",
}

READ = """{who}

It is evening. Write down what you would still remember from the stories you read in full today.
A person forgets most of a story, so keep at most 3 short facts per story: who or what it was about,
what happened, and one detail that stood out. Do not add anything that is not in the stories."""

PLAY = """{who}

You are solving a small news crossword about today's paper. The paper is no longer in front of you.
You have only what you remember, the headlines you glanced at, the letters already in the grid, and the
general knowledge an ordinary person with your interests would have. You are not an expert outside them.

Each turn, pick one open word and make one guess.
- Start with the words you are surest of, because their letters help with the others.
- The guess must be one word, A to Z only, with exactly the number of letters shown, and it must fit the letters already in the grid.
- If you honestly cannot think of an answer for any open word, pick one and leave the guess empty.
- Say in "basis" where the guess came from: memory (a story you read), headline, letters (mostly the crossing letters), general (general knowledge), or none.
- "thought" is one short sentence in your own voice, like something you would mutter while solving."""

NOTES_SHAPE = schema(notes=array(STR))
MOVE_SHAPE = schema(word=STR, guess=STR, basis=enum("memory", "headline", "letters", "general", "none"),
                    confidence=INT, thought=STR)

FINGERPRINT = hashlib.sha256(json.dumps([WHO, READ, PLAY]).encode()).hexdigest()[:12]


def player_view(puzzle):
    """All that a player may know about a puzzle. No answers, topics, sources or creator notes."""
    lengths = {w["id"]: len(w["answer"]) for w in puzzle["words"]}
    return [{"id": w["id"], "length": lengths[w["id"]], "clue": w["clue"]} for w in puzzle["words"]]


class Referee:
    """Holds the answers. The player only ever learns 'right' or 'wrong' and the letters it has earned."""

    def __init__(self, puzzle, persona):
        self.words = {w["id"]: w for w in puzzle["words"]}
        self.limit = PERSONAS[persona][1]
        self.letters, self.solved, self.closed = {}, [], {}
        self.streak = 0

    def cells(self, wid):
        w = self.words[wid]
        dr, dc = (0, 1) if w["direction"] == "across" else (1, 0)
        return [(w["row"] + dr * i, w["col"] + dc * i) for i in range(len(w["answer"]))]

    def pattern(self, wid):
        return "".join(self.letters.get(c, "_") for c in self.cells(wid))

    def open(self):
        """Unsolved words. A missed word opens again only if a crossing has added a letter since."""
        return [k for k in self.words if k not in self.solved and self.closed.get(k) != self.pattern(k)]

    @property
    def over(self):
        return self.streak >= self.limit or not self.open()

    def fits(self, wid, guess):
        pat = self.pattern(wid)
        return len(guess) == len(pat) and all(p in ("_", g) for p, g in zip(pat, guess))

    def judge(self, wid, guess):
        if guess == self.words[wid]["answer"]:
            self.letters.update(zip(self.cells(wid), guess))
            self.solved.append(wid)
            self.streak = 0
            return True
        self.closed[wid] = self.pattern(wid)
        self.streak += 1
        return False


class Player:
    def __init__(self, llm, settings):
        self.llm, self.s = llm, settings

    def read(self, persona, stories):
        own = PERSONAS[persona][0]
        full = [s for s in stories if s["topic"] == own]
        text = "\n\n".join(f"## {s['title']}\n{s['text'][:self.s.article_chars]}" for s in full)
        notes = ask(self.llm, [], "player_reads", self.s.player_model, self.s.player_effort,
                    READ.format(who=WHO[persona]), text, NOTES_SHAPE)["notes"]
        heads = [s["title"] for s in stories]
        random.Random(1).shuffle(heads)          # so that order never hints at the puzzle
        return {"notes": notes, "headlines": heads}

    def play(self, persona, puzzle, memory, take=0):
        ref, view = Referee(puzzle, persona), {v["id"]: v for v in player_view(puzzle)}
        moves, history, nets = [], [], []
        paper = ("WHAT YOU REMEMBER FROM THE STORIES YOU READ\n- " + "\n- ".join(memory["notes"]) +
                 "\n\nHEADLINES YOU GLANCED AT\n- " + "\n- ".join(memory["headlines"]))
        while not ref.over:
            openw = ref.open()
            state = "\n".join(f"{k} ({view[k]['length']} letters, {' '.join(ref.pattern(k))}): {view[k]['clue']}" for k in openw)
            done = "\n".join(f"{k}: {ref.pattern(k)}" for k in ref.solved) or "none yet"
            tried = "\n".join(history) or "none"
            question = f"{paper}\n\nOPEN WORDS\n{state}\n\nSOLVED\n{done}\n\nWRONG OR EMPTY GUESSES SO FAR\n{tried}"
            wid, guess, m, nudge, forced = None, "", {}, "", False
            for attempt in range(3):             # a person can see that a word does not fit the squares
                m = ask(self.llm, nets, "player_moves", self.s.player_model, self.s.player_effort,
                        PLAY.format(who=WHO[persona]), question + nudge, MOVE_SHAPE, salt=f"take{take}")
                wid, guess = m["word"].strip().upper(), re.sub(r"[^A-Z]", "", m["guess"].upper())
                if wid not in openw:
                    nudge = f"\n\n{m['word']} is not an open word. Choose one of: {', '.join(openw)}."
                elif guess and not ref.fits(wid, guess):
                    nudge = f"\n\n{guess} does not fit {wid} ({view[wid]['length']} letters, {' '.join(ref.pattern(wid))}). Try again or leave it empty."
                else:
                    break
            else:
                wid, guess, forced = (wid if wid in openw else openw[0]), "", True
                nets.append(f"{persona}: three guesses in a row did not fit the squares, counted as one empty guess on {wid}")
            before = ref.pattern(wid)
            right = ref.judge(wid, guess)
            if not right:
                history.append(f"{wid}: {guess or '(empty)'}")
            moves.append({"word": wid, "guess": guess, "right": right, "letters_seen": before,
                          "basis": m.get("basis", "none") if guess else "none",
                          "confidence": m.get("confidence", 0), "thought": m.get("thought", "")})
        return {"persona": persona, "moves": moves, "gave_up": ref.streak >= ref.limit, "words_solved": len(ref.solved),
                "safety_nets": nets}


def official(play):
    """The play in the brief's file format."""
    return {"persona": play["persona"],
            "attempts": [{"word": m["word"], "guess": m["guess"]} for m in play["moves"]],
            "gave_up": play["gave_up"], "words_solved": play["words_solved"]}
