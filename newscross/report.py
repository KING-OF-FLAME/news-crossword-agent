"""Writes the improvement log and the data file for the web page. Facts only, straight from the run."""
import json
import re
from pathlib import Path
from .config import PERSONAS, ROOT, Settings

SHORT = {"sports_fan": "Sports fan", "entertainment_fan": "Entertainment fan", "current_affairs_fan": "Current affairs fan"}


def log_markdown(entries):
    out = ["# Improvement log", "",
           "Written by the code after every round. Target: each persona solves 5 or 6 of the 8 words.", "",
           "| Round | News of | Creator | " + " | ".join(SHORT.values()) + " | On target |", "|---|---|---|---|---|---|---|"]
    for e in entries:
        out.append(f"| {e['round']} | {e['news_date']} | {e['played_by'].split()[-1]} | " +
                   " | ".join(f"{e['solved'][p]} of 8" for p in PERSONAS) + f" | {e['on_target']} of 3 |")
    for e in entries:
        out += ["", f"## Round {e['round']}: news of {e['news_date']}", "",
                "Words solved: " + ", ".join(f"{SHORT[p]} {e['solved'][p]}" for p in PERSONAS) + ". "
                "The creator had expected " + ", ".join(f"{e['expected'][p]:.1f}" for p in PERSONAS) + ".", "",
                "What it saw:", *[f"- {d}" for d in e["diagnosis"]], "",
                f"What it changed to become v{e['round']}:", *[f"- {c}" for c in e["changes"]]]
        if e.get("last_change"):
            m = e["last_change"]
            out += ["", f"Did the change after round {e['round'] - 1} help? Judged on these {m['results']} results: {m['verdict']} "
                        f"(gain {m['gain']:+.3f}, error margin {m['error']:.3f})."]
        if e.get("refused"):
            out += ["", "What it chose not to change:", *[f"- {c}" for c in e["refused"]]]
        if e.get("sent_back"):
            out += ["", "Clues its fact check sent back before play:", *[f"- {c}" for c in e["sent_back"]]]
        if e.get("safety_nets"):
            out += ["", "Safety nets that were needed:", *[f"- {c}" for c in e["safety_nets"]]]
    return "\n".join(out) + "\n"


def _read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def comparison(folder):
    """The finished comparison. If a run stopped halfway (the spending limit, say), the days on which both the first
    and the learned creator were played still count, and whatever is missing is named instead of left out quietly."""
    from .loop import summarise
    folder = Path(folder)
    done = _read(folder / "compare" / "summary.json")
    if done:
        return done
    rows = []
    for path in sorted((folder / "compare").glob("*.json")):
        day, arm = path.stem[:10], path.stem[11:]
        plays = _read(path)["plays"]
        rows.append({"day": day, "arm": arm, "solved": {p: [t[i]["words_solved"] for t in plays] for i, p in enumerate(PERSONAS)}})
    order = ["first", "learned", "learned_no_rules"]
    rows.sort(key=lambda r: (r["day"], order.index(r["arm"])))
    have, days = {(r["day"], r["arm"]) for r in rows}, sorted({r["day"] for r in rows})
    both = [d for d in days if {(d, "first"), (d, "learned")} <= have]
    if not both:
        return None
    arms = [a for a in order if all((d, a) in have for d in both)]
    out = summarise([r for r in rows if r["day"] in both and r["arm"] in arms])
    seen = {r["arm"] for r in rows}
    return {**out, "rows": rows, "unfinished": [[d, a] for d in days for a in order if a in seen and (d, a) not in have]}


def export_web(folder, target=None):
    """Bundle a run into one script file, so web/index.html also works when it is simply double-clicked."""
    folder = Path(folder)
    rounds = sorted((folder / "rounds").glob("round-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    finals = sorted((folder / "final" / "details").glob("final-*.json"))
    states = sorted((folder / "creator").glob("v*.json"), key=lambda p: int(p.stem[1:]))
    data = {
        "run": folder.name, "demo": folder.name == "_demo",
        "rounds": [_read(p) for p in rounds], "finals": [_read(p) for p in finals],
        "log": _read(folder / "improvement_log.json") or [],
        "rules": (_read(states[-1]) or {}).get("rules", []) if states else [],
        "retired": (_read(states[-1]) or {}).get("retired_rules", []) if states else [],
        "compare": comparison(folder), "cost": _read(folder / "cost.json"),
        "final_days": [] if folder.name == "_demo" else list(Settings().final_days)[len(finals):],        # still to come
        "setup": _read(folder / "setup.json"), "models": _read(folder / "models.json"),
    }
    target = Path(target or (folder / "web-data.js" if folder.name.startswith("_") else ROOT / "web" / "data.js"))
    name = "NEWSCROSS_DEMO" if data["demo"] else "NEWSCROSS"
    target.write_text(f"window.{name} = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n", encoding="utf-8")
    return target


def website(folder, data=None):
    """Both web pages, each a single file with everything inside: a folder to put on any website as it is.
    Uses the real run if there is one, otherwise the demo."""
    web, folder = ROOT / "web", Path(folder)
    real = Path(data or web / "data.js")
    for name in ("index.html", "trust/index.html"):
        page = web / name

        def inside(m):
            path = (page.parent / m[1]).resolve()
            if path.name == "data.js":
                return ""
            if path.name == "demo.js" and real.exists():
                path = real
            text = path.read_text(encoding="utf-8")
            return f"<style>\n{text}</style>" if path.suffix == ".css" else f"<script>\n{text}</script>"
        out = re.sub(r'<script src="([^":]+)"[^>]*></script>|<link rel="stylesheet" href="([^":]+)">',
                     lambda m: inside(m if m[1] else (m[0], m[2])), page.read_text(encoding="utf-8"))
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(out, encoding="utf-8")
    return folder
