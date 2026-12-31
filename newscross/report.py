"""Writes the improvement log and the data file for the web page. Facts only, straight from the run."""
import json
from pathlib import Path
from .config import PERSONAS, ROOT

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
        if e.get("safety_nets"):
            out += ["", "Safety nets that were needed:", *[f"- {c}" for c in e["safety_nets"]]]
    return "\n".join(out) + "\n"


def _read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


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
        "compare": _read(folder / "compare" / "summary.json"), "cost": _read(folder / "cost.json"),
    }
    target = Path(target or (folder / "web-data.js" if folder.name.startswith("_") else ROOT / "web" / "data.js"))
    name = "NEWSCROSS_DEMO" if data["demo"] else "NEWSCROSS"
    target.write_text(f"window.{name} = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n", encoding="utf-8")
    return target


def one_page(target, data=None):
    """The whole web page in a single file, ready to put on any website. Uses the real run if there is one."""
    web = ROOT / "web"
    read = lambda name: (web / name).read_text(encoding="utf-8")
    data = Path(data or web / "data.js")
    page = read("index.html").replace('<link rel="stylesheet" href="style.css">', "<style>\n" + read("style.css") + "</style>")
    page = page.replace('<script src="data.js" onerror="void 0"></script>\n', "")
    page = page.replace('<script src="demo.js"></script>', "<script>\n" + (data.read_text(encoding="utf-8") if data.exists() else read("demo.js")) + "</script>")
    page = page.replace('<script src="app.js"></script>', "<script>\n" + read("app.js") + "</script>")
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return target
