<p align="center"><img src="docs/images/banner.webp" width="100%" alt="The Learning Crossword. An AI writes a crossword from one day's news. Three AI readers play it. Their misses teach it to write the next one better."></p>

<p align="center"><a href="#run-it"><b>Run it</b></a> &nbsp;·&nbsp; <a href="#how-it-works">How it works</a> &nbsp;·&nbsp; <a href="#how-it-learns">How it learns</a> &nbsp;·&nbsp; <a href="#when-something-fails">When something fails</a> &nbsp;·&nbsp; <a href="#why-it-is-built-this-way">Why this way</a> &nbsp;·&nbsp; <a href="#results">Results</a></p>

A newspaper prints a crossword every day. Too hard, and people give up. Too easy, and they get bored.

Here an AI writes that crossword from one day's news: 9 by 9 squares, 8 words that cross. A second AI plays it as three readers: a sports fan, a film and music fan and a current affairs fan. After every puzzle the writer looks at who got what and changes itself. It has done its job when **each reader solves 5 or 6 of the 8 words**.

## Run it

You need Python 3.10 or newer. There is nothing to install.

```
python run.py demo
```

That runs everything offline in under a minute, with made-up news and stand-in readers. No key, no cost.

For the real thing, copy `.env.example` to `.env`, put an OpenAI key in it, then:

```
python run.py train       # 5 rounds on 5 different days, nobody touches anything in between
python run.py final       # 3 puzzles from days it has not seen
python run.py compare     # the first version against the learned one, on the same unseen news (add --ablation to test its own rules too)
```

Then open `web/index.html` in a browser. On Windows, `run.bat train` works too.

Each command stops at 3 USD unless you pass `--budget`. If one stops halfway, run it again: it goes on from there and pays for nothing twice.

<details><summary>All commands</summary>

| Command | What it does |
|---|---|
| `python run.py models` | Finds the cheapest AI model that writes well enough, on spare days |
| `python run.py news --days 2026-12-23` | Only fetches a day's news, free |
| `python run.py simulate` | Tests the learning itself on many made-up runs, free |
| `python run.py site` | Builds the two web pages into `runs/_site`, ready for any web host |
| `python run.py check FILE` | Checks puzzle files against the format |
| `python -m unittest discover tests` | 37 tests, offline |

</details>

## How it works

<img src="docs/images/flow.webp" width="100%" alt="Eight steps. 1 code reads one day's news. 2 AI writes clues. 3 code plans the grid. 4 AI checks the facts. 5 AI plays as three readers. 6 a code referee says right or wrong. 7 code, then AI, learns. 8 code keeps the change or goes back, and a new day starts.">

**A clue has to be true and worth reading.** The AI writes three clues for each word, and once the puzzle is planned it goes over the 8 chosen ones again as an editor. Then it must quote the story for every fact in every clue, and code looks the quote up. A clue that only blanks out half of a name is thrown out by code.

**A hard clue has to be hard.** Before the grid is planned, the cheapest model takes a blind test: it sees only the day's headlines and tries every medium and hard clue. If it gets one without reading the story, the clue is thrown out. This is a filter on clues, like the fact check. The creator still learns only from how the readers play.

<details><summary><b>The whole system in one figure</b></summary>

<img src="docs/images/architecture.svg" width="100%" alt="System overview. In each of 5 training rounds one day's news goes to the writer, a proof filter, the grid planner, the clue editor and the fact check. Three frozen AI readers play against a code referee. The coach learns from the scores and sends new beliefs and rules to the next round. Then the frozen creator makes 3 final puzzles, and the first and learned creators are compared on the same unseen news.">

</details>

The AI writes and guesses. Plain code does everything that must not be wrong: the grid, the dates, the scores and the answers.

**The player can't peek.** It reads full stories only on its own topic and headlines for the rest, writes down what it remembers, and then loses the paper. It never sees an answer, never remembers an earlier puzzle and never changes. The log keeps a fingerprint of it for every round.

## See it

<table>
<tr><td><img src="docs/images/play.webp" alt="The puzzle page: a glass crossword over a newspaper, with a race against one of the readers at the top"></td></tr>
<tr><td><b>Play it, or race a reader.</b> Every solved word shows its news story and why the creator chose that clue. You can also share a result without spoilers, print the puzzle and download its file.</td></tr>
<tr><td><img src="docs/images/readers.webp" alt="The three readers' finished grids side by side, with their scores"></td></tr>
<tr><td><b>Watch the three readers.</b> Every guess, move by move.</td></tr>
<tr><td><img src="docs/images/notes.webp" alt="The creator's notes after a round, next to its beliefs about which words readers get"></td></tr>
<tr><td><b>Read its notes.</b> What it saw, what it changed, and whether the last change helped.</td></tr>
</table>

> [!NOTE]
> These pictures show the offline demo: made-up news and stand-in readers. They are not results.

A second page, `web/trust/index.html`, walks through the whole system step by step and checks every rule of the brief in your browser.

## How it learns

It keeps two things, and both must prove themselves.

- **Beliefs:** how likely each reader is to get a word, by topic, headline and clue level. Code fits them again on every hit and miss, and the next puzzle is planned with them.
- **Clue rules:** up to two a round, written by the AI. Each must say whom it will help and how, so that later rounds can test it.

| Result | What happens |
|---|---|
| A reader solves 5 or 6 | Nothing new for that reader. If all three do, no new rule at all |
| Fewer than 5 | Easier words next time. Only rules that make it easier are taken |
| More than 6 | Harder words next time. Only rules that make it harder are taken |
| A rule clearly does the opposite of its promise | Dropped at once |
| The last change predicted this round worse than the version before it | It goes back to the older version and takes half the step from there |
| Too close to call | It keeps the change and goes on |

Two scores from different days can't be compared, because the news differs. So every round is an exam for the last change: old and new version both predict the same 24 results, and the closer one wins. See [`policy.py`](newscross/policy.py).

## When something fails

No failure is hidden and no result is made up. Whenever one of these is needed, the run says so, and whatever touched a puzzle goes into the improvement log.

| Problem | Next step |
|---|---|
| A newspaper is down or refuses | Use the others. Too few stories: stop and say so |
| The AI gives no answer | Wait and try again, ask once more, then stop. Running it again goes on from the same spot |
| A clue isn't true or fair | Go back to its first draft, then ban it and plan again |
| The blind test gives no answer | Keep those clues and say so |
| The words don't make a fair puzzle | Read more stories, then loosen its own wishes, never the brief's rules, then stop |
| A finished puzzle breaks a rule | Throw it away before anyone plays |
| The player's AI fails | Ask once more, then stop. Another AI never takes its place: that would be another player |
| The AI can't explain a round | Learn from the numbers alone |
| The spending limit is reached | Stop |

## Why it is built this way

There are only 5 rounds with 24 results each. So ideas that learn from little data were taken, and ideas that need hundreds of trial runs were left out.

| Idea | Used? | Why |
|---|---|---|
| Let simulated readers and statistics judge difficulty ([study](https://arxiv.org/abs/2601.09953)) | Yes | Asking an AI how hard a question is works poorly. Simulated students plus a statistical model came close to real ones |
| Small separate rules with their own score ([ACE](https://arxiv.org/abs/2510.04618)) | Yes | Rewriting one long prompt again and again loses details |
| Keep a change only if it holds up ([RACE](https://arxiv.org/abs/2612.03366)) | Yes | The older version comes back if it doesn't |
| Automatic prompt optimisers, GEPA and MIPROv2 ([DSPy guide](https://dspy.ai/current/diving-deeper/choosing-an-optimizer/)) | No | They need many scored runs, and one can cost hundreds of dollars |
| Agent frameworks such as [LangGraph](https://docs.langchain.com/oss/python/langgraph/durable-execution) | No | The steps have a fixed order, and answers kept on disk already let a stopped run go on |
| Lessons in words only ([Reflexion](https://arxiv.org/abs/2303.11366)) | No | An AI can believe a wrong lesson. Here a lesson must be tested |

**Models.** The cheapest text model, `gpt-6-luna`, plays the readers. For the writer, `python run.py models` starts with the same model, lets a strong model mark the clues without knowing who wrote them, and moves up only if the marks are too low. The bar was set before the first test: 95% of clues true to their story, 85% fair, and 3.5 of 5 for being nice to read.

| Writer | Cost of a puzzle | True | Fair | Nice | |
|---|---|---|---|---|---|
| `gpt-6-luna` | $0.007 | 81% | 94% | 3.0 | Not enough |
| `gpt-6-luna`, thinking longer | $0.026 | 88% | 94% | 2.8 | Not enough |
| `gpt-6-luna`, facts checked by `gpt-6.1-terra` | $0.042 | 75% | 100% | 2.75 | Not enough |
| `gpt-6.1-terra` | $0.060 | 94% | 100% | 2.9 | Not enough |
| *After adding the editor and the quotes:* | | | | | |
| `gpt-6.1-terra` | $0.073 | 88% | 100% | 3.1 | Not enough |
| **`gpt-6.1-terra` writes, `gpt-6.2-sol` edits and checks** | $0.102 | 100% | 100% | 3.5 | **Used** |

These marks rest on 16 clues a row from two spare days, so small gaps between rows mean little. The judge is also `gpt-6.2-sol`, the model that edits in the last row, so it may like its own style. The luna rows were not tried again after the change.

## Results

### First run, 31 December: not proven

**The 5 rounds.** Words solved, of 8. The goal is 5 or 6.

| Round | News of | Sports fan | Film and music fan | Current affairs fan |
|---|---|---|---|---|
| 1 | 24 Dec | **5** | **6** | **5** |
| 2 | 25 Dec | 7 | 7 | 7 |
| 3 | 26 Dec | 7 | 7 | 7 |
| 4 | 27 Dec | **6** | 7 | **6** |
| 5 | 28 Dec | **6** | **6** | **6** |

Round 1 was already on target, so this table alone proves no improvement. Everything the creator saw and changed is in the [improvement log](results/first-run/improvement_log.md), written by the code.

**The fair test.** The first and the learned creator got the same unseen news. Each puzzle was played three times.

| News of | First creator | Learned creator | Learned, without its own rule |
|---|---|---|---|
| 29 Dec | 7 7 7, 8 6 6, 6 8 7 | 6 5 5, 6 6 6, 6 5 6 | 7 7 7, 6 7 7, 7 6 7 |
| 30 Dec | 8 7 5, 8 7 5, 8 7 6 | 8 7 7, 8 7 7, 8 7 7 | not played |

9 of 18 plays hit the goal after learning, and 6 of 18 before. But one day was better and the other was worse, so **an improvement is not proven**. The test stopped at its own $1.00 spending limit, which is why one box is empty.

**What went wrong on 30 December.** The creator thought its hard clues would be missed by readers who had not read that story. They got them 82% of the time, not the 46% it expected, by general knowledge or a hint in some headline. It had no measure of how easily a clue can be guessed by someone who never read the story.

Everything from this run is kept as it was in [`results/first-run`](results/first-run).

### Second run

**Why there is one.** The first run showed a fault in how clues were made, not in how the creator learns. So one step was added before planning, the blind test described above, and the 5 rounds start again from zero with the same news. The learning itself is unchanged. 29 and 30 December were used to find the fault, so they no longer count as unseen. The fair test now uses 18, 19 and 21 December, which no version has touched.

**The stop rule, set before the run.** Over the 5 rounds of the first run the readers landed 7 words away from the goal in total. If the second run isn't below 7, the change did not help, no more money goes into it, and that is the result.

Its results will stand here, whatever they say.

## What is where

| | |
|---|---|
| [`newscross/news.py`](newscross/news.py) | Fetches one day's stories and keeps only those dated that day |
| [`creator.py`](newscross/creator.py), [`grid.py`](newscross/grid.py) | Words, clues, grid, editing, fact check |
| [`player.py`](newscross/player.py) | The three readers and the referee |
| [`coach.py`](newscross/coach.py), [`beliefs.py`](newscross/beliefs.py), [`policy.py`](newscross/policy.py) | The learning |
| [`models.py`](newscross/models.py) | The model test |
| [`loop.py`](newscross/loop.py), [`report.py`](newscross/report.py) | The rounds, the fair comparison, the log and the pages |
| [`web/`](web) | The two web pages, plain HTML, CSS and JavaScript |

## What it can't tell you

The readers are AI. They don't get tired or bored, they may know words that a real fan would not, and a miss costs them nothing but a turn. 5 rounds are also few. That is why the comparison uses the same unseen news for both versions.
