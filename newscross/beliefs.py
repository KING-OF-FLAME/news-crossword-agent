"""What the creator believes about its players, as numbers it can plan with.

A small Bayesian logistic model of "will this persona solve this word?". The first creator starts
from what the brief says plus common sense. Every solved or missed word after that moves the numbers.
With 24 results a round there is little data, so the prior matters and uncertainty is kept: an unsure
belief is pulled towards 50/50 when the creator plans."""
import math
from .config import PERSONAS, TARGET

FEATURES = ("base", "own_topic", "in_headline", "fame", "easy_clue", "crossings", "is_sports_fan", "is_ent_fan")
PRIOR_MEAN = (-0.6, 1.8, 1.0, 0.8, 0.7, 0.6, 0.0, 0.0)
PRIOR_SD = 0.8
LEVELS = {"easy": 1.0, "medium": 0.0, "hard": -1.0}


def features(persona, topic, in_headline, fame, level, cross_share):
    own = PERSONAS[persona][0] == topic
    return (1.0, float(own), float(in_headline), fame / 2.0, LEVELS[level], cross_share,
            float(persona == "sports_fan"), float(persona == "entertainment_fan"))


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z > -60 else 0.0


def solve_linear(a, b):
    """Gauss-Jordan for several right-hand sides. a is n x n, b is n x m."""
    n = len(a)
    m = [list(a[i]) + list(b[i]) for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        d = m[i][i]
        m[i] = [v / d for v in m[i]]
        for r in range(n):
            if r != i and m[r][i]:
                f = m[r][i]
                m[r] = [v - f * w for v, w in zip(m[r], m[i])]
    return [row[n:] for row in m]


class Beliefs:
    def __init__(self, mean=None, cov=None):
        n = len(FEATURES)
        self.mean = list(mean or PRIOR_MEAN)
        self.cov = [list(r) for r in cov] if cov else [
            [PRIOR_SD ** 2 if i == j else 0.0 for j in range(n)] for i in range(n)]

    def p(self, x):
        """Chance of a solve, averaged over what the creator is still unsure about."""
        m = sum(w * v for w, v in zip(self.mean, x))
        var = sum(x[i] * x[j] * self.cov[i][j] for i in range(len(x)) if x[i] for j in range(len(x)) if x[j])
        return sigmoid(m / math.sqrt(1 + math.pi * var / 8))

    @classmethod
    def fit(cls, observations):
        """Newton steps to the most likely weights given the prior and every play so far.
        Each observation is (features, solved, weight)."""
        n = len(FEATURES)
        w, prec = list(PRIOR_MEAN), 1 / PRIOR_SD ** 2
        hess = None

        def fits(w):
            """How well the weights explain the plays and the prior (log scale, higher is better)."""
            total = -prec / 2 * sum((a - b) ** 2 for a, b in zip(w, PRIOR_MEAN))
            for x, y, weight in observations:
                z = sum(a * b for a, b in zip(w, x))
                total -= weight * math.log1p(math.exp(-abs(z))) + weight * max(-z if y else z, 0.0)
            return total

        for _ in range(60):
            grad = [prec * (PRIOR_MEAN[i] - w[i]) for i in range(n)]
            hess = [[prec if i == j else 0.0 for j in range(n)] for i in range(n)]
            for x, y, weight in observations:
                p = sigmoid(sum(a * b for a, b in zip(w, x)))
                for i in range(n):
                    if x[i]:
                        grad[i] += weight * (y - p) * x[i]
                        for j in range(n):
                            hess[i][j] += weight * p * (1 - p) * x[i] * x[j]
            step = [r[0] for r in solve_linear(hess, [[g] for g in grad])]
            now = fits(w)                       # a full step can overshoot after surprising results, so halve it until it helps
            while fits([a + b for a, b in zip(w, step)]) < now and max(map(abs, step)) > 1e-7:
                step = [v / 2 for v in step]
            w = [a + b for a, b in zip(w, step)]
            if max(map(abs, step)) < 1e-7:
                break
        eye = [[float(i == j) for j in range(n)] for i in range(n)]
        return cls(w, solve_linear(hess, eye))

    def table(self):
        """The beliefs in words a person can read: chance of a solve for typical words."""
        out = {}
        for name, own, head in (("own topic", 1, 0), ("own topic, in a headline", 1, 1),
                                ("other topic, in a headline", 0, 1), ("other topic, article only", 0, 0)):
            for level in LEVELS:
                xs = []
                for i, persona in enumerate(PERSONAS):
                    xs.append((1.0, float(own), float(head), 0.5, LEVELS[level], 0.35, float(i == 0), float(i == 1)))
                out[f"{name}, {level} clue"] = round(sum(map(self.p, xs)) / len(xs), 2)
        return out

    def dump(self):
        return {"mean": [round(v, 6) for v in self.mean], "cov": [[round(v, 6) for v in r] for r in self.cov]}


def count_distribution(ps):
    """Chance of solving exactly 0, 1, ... n of the words, given each word's own chance."""
    d = [1.0]
    for p in ps:
        n = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            n[k] += v * (1 - p)
            n[k + 1] += v * p
        d = n
    return d


def chance_on_target(ps):
    d = count_distribution(ps)
    return sum(d[TARGET[0]:TARGET[1] + 1])


def miss_distance(solved):
    """0 when 5 or 6 words are solved, otherwise how many words away from that band."""
    return max(TARGET[0] - solved, solved - TARGET[1], 0)
