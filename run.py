"""News crossword that learns.

  python run.py train      the 5 rounds, each on a different day's news, no hands in between
  python run.py final      3 puzzles from unseen days by the learned creator
  python run.py models     find the cheapest model that writes good enough puzzles, on spare days
  python run.py compare    first creator against learned creator on the same unseen news
  python run.py demo       the whole loop offline in seconds, made-up news, no key
  python run.py simulate   test the learning step on many made-up runs, no key
  python run.py news       only fetch the news of --days, to see that the sources work
  python run.py site       the two web pages, ready to put on a website
  python run.py check F    check puzzle files
"""
import argparse
import json
import shutil
import sys
from newscross.config import CREATORS, ROOT, Settings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["train", "final", "compare", "demo", "simulate", "news", "check", "site", "models"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--days", nargs="+", help="news days as YYYY-MM-DD")
    ap.add_argument("--out", default="results", help="folder for the results")
    ap.add_argument("--creator", choices=list(CREATORS), help="which models write and check, see config.py")
    ap.add_argument("--budget", type=float, help="most to spend on this command, in USD")
    ap.add_argument("--takes", type=int, default=3, help="plays per puzzle in compare")
    ap.add_argument("--ablation", action="store_true", help="compare: also play the learned creator without its own rules (costs a third more)")
    ap.add_argument("--start", choices=list(CREATORS), help="models: begin the climb here instead of at the cheapest")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")       # a Windows console may not be UTF-8
    s = Settings(creator=a.creator) if a.creator else Settings()
    if a.budget:
        s.budget_usd = a.budget

    if a.command == "check":
        from newscross.checker import problems
        bad = {f: problems(json.load(open(f, encoding="utf-8"))) for f in a.files}
        for f, e in bad.items():
            print("PASS" if not e else "FAIL", f, *e)
        sys.exit(any(bad.values()))
    if a.command == "site":
        from newscross.report import export_web, website
        if (ROOT / a.out / "rounds").exists():
            export_web(ROOT / a.out)
        print("Wrote", website(ROOT / "runs" / "_site"))
        return
    from newscross.news import load_day
    if a.command == "news":
        for d in a.days or s.train_days:
            for x in load_day(d, s.pool):
                print(f"  {x['id']:>4} {x['topic']:16} {len(x['text']):5}  {x['paper']}: {x['title']}")
        return
    if a.command == "simulate":
        from newscross.demo import simulate
        s.layouts = 40
        return simulate(s)
    from newscross.loop import Run
    if a.command == "demo":
        from newscross.demo import StandIn, news
        s.layouts = 150
        out = ROOT / "runs" / "_demo"
        shutil.rmtree(out, ignore_errors=True)
        run = Run(out, s, StandIn("too easy"), news)
        run.train(s.train_days)
        run.final(s.final_days)
        run.compare(s.final_days, a.takes, ablation=True)
        print(f"\nDone. Results are in {out}")
        return
    from newscross.llm import NoAnswer, OpenAI, OutOfBudget
    run = Run(ROOT / a.out, s, OpenAI(s.budget_usd), lambda d: load_day(d, s.pool))
    try:
        if a.command == "models":
            from newscross import models
            result = models.climb(run.llm, s, run.news, a.days or s.spare_days, path=ROOT / a.out / "models.json", start=a.start)
            print(f"\nUse: {result['use'] or 'none was good enough'}. This test cost ${run.llm.spent:.3f}.")
        elif a.command == "train":
            run.train(a.days or s.train_days)
        elif a.command == "final":
            run.final(a.days or s.final_days)
        else:
            run.compare(a.days or s.fair_days, a.takes, ablation=a.ablation)
    except OutOfBudget as e:
        if a.command != "models":
            run.close(a.command)         # the bill of a run that stopped early belongs in the books too
        sys.exit(str(e))
    except NoAnswer as e:
        sys.exit(f"Stopped, nothing was made up to fill the gap: {e}. Run the same command again, it goes on from here.")


if __name__ == "__main__":
    main()
