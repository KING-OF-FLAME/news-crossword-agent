# News crossword that learns

Two agents. One turns a day's news into a 9x9 crossword with 8 words. The other plays it as three
different readers. After every puzzle the creator studies how they played and changes itself, so that
each reader solves 5 or 6 of the 8 words.

## Run it

Python 3.10 or newer. Nothing to install: the code uses only the standard library.

```
python run.py demo        # whole loop offline in seconds, made-up news, no key needed
```

For the real thing, copy `.env.example` to `.env`, paste an OpenAI key into it, then:

```
python run.py train       # the 5 rounds, one command, nothing edited in between
python run.py final       # 3 puzzles from days the creator has not seen
python run.py compare     # untouched first creator against the learned one, same unseen news
```

On Windows `run.bat train` does the same. Each command stops at a spending limit (3 USD unless you pass
`--budget`). If it stops half way, run it again: finished model calls are read from disk, not paid twice.

To see it, open `web/index.html` in a browser: play a puzzle, watch the three readers, see what was learned.

Tests: `python -m unittest discover tests`
