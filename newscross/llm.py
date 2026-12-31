"""A small OpenAI client on the standard library: structured output, retries, a disk cache and a hard budget."""
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from .config import PRICES, ROOT

URL = "https://api.openai.com/v1/responses"


class OutOfBudget(RuntimeError):
    pass


class NoAnswer(RuntimeError):
    """The model could not be reached, or what it sent can't be used. Nothing is lost: finished answers are on disk."""


def ask(llm, notes, role, model, effort, system, user, shape, salt="", backup=""):
    """One question with its safety nets: ask again once, then a backup model if one is set. What was needed is
    written to `notes`. The player never gets a backup model: another model would be another player."""
    try:
        return llm.json(role, model, effort, system, user, shape, salt=salt)
    except NoAnswer as e:
        notes.append(f"{role}: {model} gave no usable answer, asked again ({str(e)[:120]})")
    try:
        return llm.json(role, model, effort, system, user, shape, salt=f"{salt}again")
    except NoAnswer:
        if not backup:
            raise
    notes.append(f"{role}: {backup} stepped in for {model}")
    return llm.json(role, backup, effort, system, user, shape, salt=salt)


def load_key():
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "OPENAI_API_KEY":
                key = value.strip().strip("'\"")
    if not key:
        raise SystemExit("No API key. Copy .env.example to .env and paste your key after OPENAI_API_KEY=")
    return key


def schema(**props):
    """Shorthand for a strict JSON schema object."""
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


STR, INT, BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}


def enum(*values):
    return {"type": "string", "enum": list(values)}


def array(item):
    return {"type": "array", "items": item}


class OpenAI:
    """`json()` returns the parsed answer. Same question + same salt = answer from disk, so a run that
    stops half way can be started again without paying twice."""

    def __init__(self, budget_usd, cache_dir=None, key=None):
        self.key = key or load_key()
        self.budget = budget_usd
        self.cache = Path(cache_dir or ROOT / "data" / "llm_cache")
        self.cache.mkdir(parents=True, exist_ok=True)
        self.ledger = []
        self.lock = threading.Lock()

    @property
    def spent(self):
        return sum(r["usd"] for r in self.ledger)

    @property
    def worth(self):
        """What the same calls cost when none comes from disk, to compare models fairly."""
        return sum(r["full_price"] for r in self.ledger)

    def json(self, role, model, effort, system, user, shape, salt=""):
        body = {
            "model": model,
            "input": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "reasoning": {"effort": effort},
            "max_output_tokens": 30000,
            "text": {"format": {"type": "json_schema", "name": role, "strict": True, "schema": shape}},
        }
        digest = hashlib.sha256((json.dumps(body, sort_keys=True) + "|" + str(salt)).encode()).hexdigest()[:32]
        path = self.cache / f"{role}-{digest}.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            self._note(role, model, saved["usage"], cached=True)
            return saved["answer"]
        if self.spent >= self.budget:
            raise OutOfBudget(f"Stopped at the ${self.budget:.2f} budget. Run the same command again to continue.")
        reply = self._post(body)
        text = "".join(part.get("text", "") for item in reply.get("output", []) if item.get("type") == "message"
                       for part in item.get("content", []) if part.get("type") == "output_text")
        self._note(role, model, reply.get("usage", {}))
        if reply.get("status") != "completed" or not text:
            raise NoAnswer(f"status {reply.get('status')}, {reply.get('incomplete_details')}")
        try:
            answer = json.loads(text)
        except ValueError:
            raise NoAnswer("the answer was not valid JSON") from None
        path.write_text(json.dumps({"answer": answer, "usage": reply.get("usage", {})}, ensure_ascii=False), encoding="utf-8")
        return answer

    def _note(self, role, model, usage, cached=False):
        fresh, hit, out = PRICES[model]
        inp = usage.get("input_tokens", 0)
        c = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
        o = usage.get("output_tokens", 0)
        full = ((inp - c) * fresh + c * hit + o * out) / 1e6
        usd = 0.0 if cached else full
        with self.lock:
            self.ledger.append({"role": role, "model": model, "in": inp, "out": o, "usd": usd, "full_price": full, "from_disk": cached})

    def _post(self, body, tries=6):
        data = json.dumps(body).encode()
        for n in range(tries):
            req = urllib.request.Request(URL, data, {
                "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:500]
                hard = e.code in (400, 401, 403, 404) or "insufficient_quota" in detail or "spend limit" in detail.lower()
                if hard:
                    raise SystemExit(f"OpenAI said {e.code}: {detail}")
                if n == tries - 1:
                    raise NoAnswer(f"OpenAI said {e.code} {tries} times")
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if n == tries - 1:
                    raise NoAnswer(f"could not reach OpenAI: {e}")
            time.sleep(2 ** n)

    def bill(self):
        """Spend by role, for the run report."""
        out = {}
        for r in self.ledger:
            k = out.setdefault(r["role"], {"calls": 0, "from_disk": 0, "tokens_in": 0, "tokens_out": 0, "usd": 0.0})
            k["calls"] += 1
            k["from_disk"] += r["from_disk"]
            k["tokens_in"] += r["in"]
            k["tokens_out"] += r["out"]
            k["usd"] = round(k["usd"] + r["usd"], 5)
        return out
