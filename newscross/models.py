"""Which model should write the puzzles? Start with the cheapest and climb only as far as the test says.

Every step makes a puzzle from the same days' news with the untouched first creator. A strong model that is not
told who wrote what then judges the finished clues against their stories. The first step that clears the bar is
the one to use; the dearer steps after it are not even tried. The bar was set before the first test was run.
The days used here are spare days, never training or final ones.

When the clue instructions change, the marks of the older wording stay in the file under "earlier"."""
import hashlib
import json
from .config import CREATORS
from .creator import CHECK, CRAFT, EDIT, PROPOSE, CannotBuild, Creator, new_state
from .llm import BOOL, INT, STR, NoAnswer, array, schema

JUDGE = "gpt-6.2-sol"
BAR = {"true_to_story": 0.95, "fair": 0.85, "nice": 3.5}      # shares of clues; nice is an average from 1 to 5

ASK = """You are the puzzle editor of a newspaper. For each item you get an answer, its clue and the story it came from.
- true_to_story: every fact in the clue is stated in the story.
- fair: someone who read the story could reach this answer, and no other word of that length in the story fits as well.
- gives_away: the clue contains the answer, its root or a translation of it.
- nice: 1 to 5. 1 is dull or clumsy, 3 is fine to print, 5 makes a reader smile or say "of course".
- reason: a few words, only when something is wrong.
Be strict and judge each item on its own."""
WORDING = hashlib.sha256((PROPOSE + CRAFT + EDIT + CHECK).encode()).hexdigest()[:8]
SHAPE = schema(items=array(schema(id=STR, true_to_story=BOOL, fair=BOOL, gives_away=BOOL, nice=INT, reason=STR)))


def judge(llm, puzzle, stories):
    by_url = {s["url"]: s for s in stories}
    text = "\n\n".join(f"### item {w['id']}\nanswer: {w['answer']}\nclue: {w['clue']}\nstory: {by_url[w['source']['url']]['title']}. "
                       f"{by_url[w['source']['url']]['text'][:3500]}" for w in puzzle["words"])
    got = {x["id"].replace("item", "").strip(): x for x in llm.json("editor_judges", JUDGE, "low", ASK, text, SHAPE)["items"]}
    empty = {"true_to_story": False, "fair": False, "gives_away": False, "nice": 1, "reason": "not judged"}
    return [{"answer": w["answer"], "clue": w["clue"], **{k: got.get(w["id"], empty)[k] for k in empty}} for w in puzzle["words"]]


def score(clues):
    n = len(clues)
    return {"clues": n,
            "true_to_story": round(sum(c["true_to_story"] and not c["gives_away"] for c in clues) / n, 3),
            "fair": round(sum(c["fair"] for c in clues) / n, 3),
            "nice": round(sum(c["nice"] for c in clues) / n, 2)}


def climb(llm, settings, news, days, log=print, path=None, start=None):
    """Returns what each tried step scored and cost, and the first one that is good enough. Saved after each step."""
    out = {"days": list(days), "judge": JUDGE, "bar": BAR, "steps": [], "use": None}
    old = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else {"steps": []}
    out["earlier"] = [s for s in old.get("earlier", []) + old["steps"] if s.get("wording") != WORDING]
    names = list(CREATORS)
    for name in names[names.index(start) if start else 0:]:
        log(f"Trying {name}: {CREATORS[name]['about']}")
        s = settings.with_creator(name)
        before, clues, notes, failed = getattr(llm, "worth", 0.0), [], [], ""
        try:
            made = []
            for day in days:
                stories = news(day)
                puzzle, why = Creator(llm, s, new_state()).make(stories, day, f"model-test-{day}", log)
                made.append((puzzle, stories))
                notes += why["safety_nets"]
        except (CannotBuild, NoAnswer) as e:
            failed = str(e)
        price = (getattr(llm, "worth", 0.0) - before) / max(len(made), 1)
        row = {"creator": name, "wording": WORDING, "about": CREATORS[name]["about"], "usd_per_puzzle": round(price, 4), "safety_nets": notes}
        if failed:
            row |= {"good_enough": False, "why_not": failed}
        else:
            for puzzle, stories in made:
                clues += judge(llm, puzzle, stories)
            row |= score(clues)
            short = [k for k, least in BAR.items() if row[k] < least]
            row |= {"good_enough": not short, "why_not": ", ".join(short), "judged": clues}
        out["steps"].append(row)
        log(f"  ${row['usd_per_puzzle']:.4f} a puzzle. " + (
            f"True to the story {row['true_to_story']:.0%}, fair {row['fair']:.0%}, nice {row['nice']} of 5. " if not failed else "")
            + ("Good enough." if row["good_enough"] else f"Not good enough: {row['why_not']}."))
        if row["good_enough"]:
            out["use"] = name
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        if out["use"]:
            break
    return out
