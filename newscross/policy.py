"""What a good or a bad result does to the creator. Plain code, so the same result always has the same effect.

Good sign (a reader solved 5 or 6): leave the clue writing alone for that reader. If all three are on target,
no new rule is taken at all.
Bad sign (fewer than 5, or more than 6): a new rule may only push in the direction that reader needs.

Did the last change help? Two scores from different days can't be compared: the news differs, and one round is
only 24 yes-or-no results. So every round is used as an exam for the last change. The beliefs from before it and
after it both say how likely each of those 24 results was, and the results decide which of the two was closer to
the truth. Same results, two versions: most of the luck cancels out.
- closer than before: keep the change, take full steps again.
- worse by more than its own error margin: go back to the older beliefs and take half the step from there.
- too close to call: keep the change and learn on."""
import math
from .beliefs import Beliefs
from .config import TARGET


def signal(solved):
    return "too hard" if solved < TARGET[0] else "too easy" if solved > TARGET[1] else "on target"


def rule_refused(rule, solved):
    """Why a proposed rule is not taken, or "" if the results call for it."""
    needs = {p: {"too hard": "easier", "too easy": "harder"}.get(signal(s)) for p, s in solved.items()}
    if not any(needs.values()):
        return "all three readers were on target, so nothing needed fixing"
    if rule["who"] == "everyone":            # it touches all three, so most must need it and nobody the opposite
        wants = [n for n in needs.values() if n]
        return "" if set(wants) == {rule["aim"]} and len(wants) >= 2 else "not enough readers needed that"
    need = needs[rule["who"]]
    return "" if need == rule["aim"] else f"that reader needed {need} words" if need else "that reader was already on target"


def _loss(beliefs, x, solved):
    p = min(max(beliefs.p(x), 1e-6), 1 - 1e-6)
    return -math.log(p if solved else 1 - p)


def exam(before, after, results):
    """Was `after` closer than `before` to this round's results? Each result is (features, solved)."""
    gains = [_loss(before, x, y) - _loss(after, x, y) for x, y in results]
    mean = sum(gains) / len(gains)
    error = math.sqrt(sum((g - mean) ** 2 for g in gains) / (len(gains) - 1) / len(gains))
    verdict = "better" if mean > error else "worse" if mean < -error else "too close to call"
    return {"verdict": verdict, "gain": round(mean, 4), "error": round(error, 4), "results": len(gains)}


def step(base, fitted, share):
    """Move from the base beliefs towards the newly fitted ones, all the way (1) or only part of it."""
    mix = lambda a, b: a + share * (b - a)
    return Beliefs([mix(a, b) for a, b in zip(base.mean, fitted.mean)],
                   [[mix(a, b) for a, b in zip(r, q)] for r, q in zip(base.cov, fitted.cov)])


def settle(state, fitted, results):
    """The next beliefs, what to compare them with next time, the step size, and the exam result."""
    used, older = Beliefs(**state["beliefs"]), state.get("beliefs_before_last_change")
    share, base, mark = state.get("step", 1.0), used, None
    if older:
        mark = exam(Beliefs(**older), used, results)
        if mark["verdict"] == "worse":
            base, share = Beliefs(**older), max(share / 2, 0.25)
        elif mark["verdict"] == "better":
            share = min(share * 2, 1.0)
    return step(base, fitted, share), base, share, mark
