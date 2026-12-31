"""Offline demo: made-up news and stand-in models, so the whole loop runs in seconds with no key and no cost.

It also lets us test the learning itself. The stand-in players follow a hidden rule for how likely they
are to solve a word. The creator never sees that rule, only the plays, exactly as in the real run."""
import hashlib
import json
import math
import random
import re
from .beliefs import LEVELS
from .config import PERSONAS

BANK = """
sports|WICKET|Last-ball {} seals a one-run win|It fell on the final ball to settle the match|It falls, but nobody helps it up
sports|SPINNER|Young {} takes six on debut|Slow bowler who took six in a first match|Turning up for work is the whole job
sports|GOALIE|Captain praises {} after shootout|Last player to beat in a shootout|Wears gloves in any weather
sports|MEDAL|Teen sprinter wins first {}|A teenage sprinter won her first one|Worn round the neck, never bought
sports|PITCH|Dry {} worries both teams|Strip of ground that worried two captains|Twenty-two yards of argument
sports|RACKET|Champion snaps {} in final|What the champion broke during the final|Strung along, then swung
sports|STADIUM|New {} opens with night game|It opened with a match under lights|Bowl that holds forty thousand
sports|PENALTY|Late {} decides the derby|Kick from the spot that settled a derby|Twelve yards and a long walk
sports|COACH|Hockey side names new {}|Person newly hired to train the hockey side|Also a way to travel in a train
sports|RELAY|Quartet breaks record in Pune|Race for four that saw a national record|Where a dropped baton ends dreams
sports|UMPIRE|Tense finish after disputed call|Official whose late call was disputed|Raises a finger without being rude
sports|CENTURY|Opener bats all day in Chennai|Score of a hundred made by an opener|Also what a very old person has seen
sports|KEEPER|Two stumpings turn the semi-final|Gloved player who made two stumpings|Crouches behind you all day
sports|TROPHY|Bengal lift the cup after nine years|Silver prize that Bengal lifted|It needs a cabinet of its own
sports|MARATHON|Runners brave the fog in Delhi|Forty-two kilometre race run in fog|Named after a battle, still feels like one
sports|BOWLER|Knee injury rules out fast star|Player who delivers the ball in cricket|A round hat, or a cricket specialist
sports|CHESS|Schoolgirl beats grandmaster online|Board game a schoolgirl won online|War with sixteen on each side
sports|LEAGUE|Kabaddi teams get longer season|Competition whose season grew longer|Jules Verne counted twenty thousand
sports|TACKLE|Defender hailed for clean stop|Move a defender uses to win the ball|Fishing gear, or a sliding challenge
sports|INNINGS|Rain washes out second day|Team's turn to bat, cut short by rain|Looks plural, counts as one
entertainment|TRAILER|Space drama {} breaks record|Two-minute preview that broke a record|Follows a truck, comes before a film
entertainment|ALBUM|Band drops surprise {} at midnight|Surprise midnight release with 11 songs|Once held photographs
entertainment|SINGER|{} adds five tour dates|Performer who added five tour dates|Old sewing machine name
entertainment|SEQUEL|Studio confirms {} to monsoon hit|Follow-up to last monsoon's hit|Second helping of a story
entertainment|DANCER|Street {} joins big musical|Street performer hired for a musical|Reindeer with rhythm
entertainment|ACTOR|{} to direct first film|Performer about to direct for the first time|Paid to be someone else
entertainment|COMEDY|Small-town {} tops the weekend|Light film that led the weekend|Laughter is the plot
entertainment|FESTIVAL|Goa {} opens with silent film|Goa event that opened with a silent film|Many screenings, little sleep
entertainment|LYRICS|Poet's {} go viral|Words of a song that spread online|What you hum when you forget them
entertainment|COSTUME|Museum shows royal {}|Outfit from a royal drama, now on display|Dressing up at work
entertainment|DIRECTOR|Debut feature shot in 20 days|Person who called the shots for 20 days|Says one word to start, one to stop
entertainment|GUITAR|Rare instrument sells at auction|Six-stringed instrument sold at auction|Has a neck but no head for heights
entertainment|SCREEN|Old Kolkata hall reopens|Big white sheet back in use in Kolkata|Silver in cinema, cracked on phones
entertainment|VILLAIN|Star swaps hero roles for darker part|Bad character a star will now play|Every hero needs one
entertainment|DUET|Rivals record together at last|Song for two, sung by old rivals|It takes a pair
entertainment|STUDIO|Fans queue outside for a glimpse|Place where films are shot|Small flat, or big film factory
entertainment|SITAR|Teen prodigy tours Europe|Long-necked string instrument on tour|Its strings hum in sympathy
entertainment|CAMERA|Student film shot on old equipment|Device used to shoot a student film|It never lies, they say
entertainment|PUPPET|Children's show returns to TV|Figure on strings in a children's show|Someone else pulls its strings
entertainment|TICKET|Weekend shows sold out in hours|Slip you need for a sold-out show|Speeding earns one too
current_affairs|BUDGET|City {} raises school funding|Yearly spending plan that helped schools|Everyone makes one in January
current_affairs|MERGER|Airlines agree {} terms|Deal joining two rival airlines|Two become one, with lawyers
current_affairs|TARIFF|New {} on steel imports|Tax placed on imported steel|Border price tag
current_affairs|METRO|Pune {} adds a third line|City rail network with a new third line|Runs under traffic and over it
current_affairs|ROCKET|Private {} reaches orbit|Private launch vehicle that reached orbit|Salad leaf with ambition
current_affairs|BALLOT|Villages return to paper {}|Paper vote used again in villages|Secret by law
current_affairs|STARTUP|Farm {} raises funds|Young farm company that raised money|Garage first, office later
current_affairs|BRIDGE|Longest sea {} opens to traffic|Sea crossing that opened to traffic|Card game or crossing
current_affairs|MINISTER|{} visits flood-hit district|Cabinet member who visited a flooded district|Serves in church or in cabinet
current_affairs|CHIP|First home-made {} rolls out|Tiny silicon part now made at home|Best with ketchup or with code
current_affairs|TREATY|Neighbours settle old river row|Signed deal that settled a river row|Peace on paper
current_affairs|SENSEX|Markets close at a new high|Mumbai share index at a new high|Thirty companies in one number
current_affairs|SOLAR|Desert plant powers a whole town|Kind of power a desert plant makes|Only works the day shift
current_affairs|CENSUS|Counting begins in eight states|Head count that began in eight states|Everybody counts in it
current_affairs|HARBOUR|Cargo ships get deeper berths|Place where cargo ships dock|To hold a grudge, or a ship
current_affairs|DRONE|Medicines reach hill clinic by air|Pilotless flyer carrying medicines|A bee with no job
current_affairs|LOAN|Banks ease rules for students|Money banks lend to students|It comes back bigger
current_affairs|PATENT|Lab wins rights to new battery|Legal right a lab won for its battery|Shiny leather, or an idea with a fence
current_affairs|EXPORT|Mango growers find new buyers|Selling mangoes to other countries|Goods with a passport
current_affairs|QUANTUM|Bengaluru lab builds new computer|Type of computer a Bengaluru lab built|A leap that is actually tiny
other|MONSOON|{} arrives a week early|Rainy season that came a week early|Umbrella sellers love it
other|TIGER|Camera spots {} in new forest|Big cat seen in a new forest|Its stripes are never repeated
other|RECIPE|Grandmother's {} wins contest|Cooking instructions that won a contest|A pinch of this, a promise of that
other|LANTERN|Village lights ten thousand lamps|Paper light seen in a village display|Glows, and sometimes flies
"""


def bank():
    out = {}
    for line in BANK.strip().splitlines():
        topic, answer, title, easy, hard = line.split("|")
        out[answer] = {"topic": topic, "title": title.format(answer.lower()), "easy": easy, "hard": hard,
                       "medium": hard if len(easy) % 2 else easy}
    return out


WORDS_KNOWN = bank()


def news(day):
    rng, stories = random.Random(day), []
    for topic, n in (("sports", 13), ("entertainment", 13), ("current_affairs", 13), ("other", 3)):
        names = [a for a, w in WORDS_KNOWN.items() if w["topic"] == topic]
        for a in rng.sample(names, n):
            w = WORDS_KNOWN[a]
            stories.append({"id": f"n{len(stories) + 1}", "title": w["title"], "topic": topic, "paper": "Made-up Times",
                            "url": f"https://example.com/{day}/{a.lower()}", "published_date": day,
                            "text": f"{w['easy']}. The {a.lower()} was the talk of the day. " + "More details followed. " * 5})
    return stories


# Hidden truth for the stand-in players: weights on the same kind of facts, unknown to the creator.
WORLDS = {
    "too easy": {"base": 0.6, "own": 2.2, "head": 1.8, "level": 0.4},
    "too hard": {"base": -2.2, "own": 2.4, "head": 0.6, "level": 0.9},
    "clue-driven": {"base": -0.6, "own": 1.2, "head": 0.4, "level": 1.7},
    "guessable": {"base": -1.4, "own": 2.2, "head": 1.6, "level": 0.4, "guess": 2.4},      # some clues need no paper
}


def no_paper_needed(answer, clue):
    """In the made-up worlds, about 4 clues in 10 can be solved by general knowledge."""
    return int(hashlib.sha256(f"guess{answer}{clue}".encode()).hexdigest()[:8], 16) % 10 < 4


class StandIn:
    """Answers the model calls with simple rules instead of a language model."""

    def __init__(self, world="too easy", salt=0):
        self.w, self.salt = WORLDS[world], salt

    def json(self, role, model, effort, system, user, shape, salt=""):
        return getattr(self, role)(system, user, salt)

    def creator_proposes(self, system, user, salt):
        items = []
        for block in user.split("### story ")[1:]:
            sid, title = block.split("\n")[:2]
            a = next(a for a, w in WORDS_KNOWN.items() if w["title"] == title)
            w = WORDS_KNOWN[a]
            items.append({"story": sid, "answer": a, "full": a, "evidence": f"The {a.lower()} was the talk of the day.",
                          "easy": w["easy"], "medium": w["medium"], "hard": w["hard"], "fame": 1, "fun": 3})
        return {"items": items}

    def creator_checks(self, system, user, salt):
        ids = re.findall(r"### item (\d+)", user)
        return {"items": [{"id": i, "facts": [], "supported": True, "fair": True, "gives_away": False, "reads_well": True, "reason": ""} for i in ids]}

    def creator_guesses(self, system, user, salt):
        out = []
        for i, clue in re.findall(r"^(\d+)\. \(\d+ letters\) (.*)$", user, re.M):
            a = next((a for a, w in WORDS_KNOWN.items() if clue in (w["easy"], w["hard"])), None)
            out.append({"id": i, "guess": a if a and no_paper_needed(a, clue) else ""})
        return {"items": out}

    def creator_edits(self, system, user, salt):
        return {"items": []}                   # the demo keeps its first drafts

    def editor_judges(self, system, user, salt):
        return {"items": [{"id": i, "true_to_story": True, "fair": True, "gives_away": False, "nice": 4, "reason": ""}
                          for i in re.findall(r"### item (\S+)", user)]}

    def creator_reflects(self, system, user, salt):
        s = json.loads(user)["solved_out_of_8"]
        return {"diagnosis": [f"{k} solved {v}" for k, v in s.items()], "new_rules": [], "drop_rules": []}

    def player_reads(self, system, user, salt):
        return {"notes": [t.split("\n")[0] for t in user.split("## ")[1:]]}

    def player_moves(self, system, user, salt):
        persona = next(p for p in PERSONAS if p.split("_")[0] in system[:60].lower())
        heads = user.split("HEADLINES YOU GLANCED AT")[1].split("OPEN WORDS")[0].upper()
        moves = []
        for wid, n, clue in re.findall(r"^(\d+[AD]) \((\d+) letters, [^)]*\): (.*)$", user.split("OPEN WORDS")[1].split("SOLVED")[0], re.M):
            a = next(a for a, w in WORDS_KNOWN.items() if clue in (w["easy"], w["hard"]))
            w = WORDS_KNOWN[a]
            level = 1 if clue == w["easy"] else -1
            z = self.w["base"] + self.w["own"] * (PERSONAS[persona][0] == w["topic"]) + self.w["head"] * (a in heads) + self.w["level"] * level
            z += self.w.get("guess", 0.0) * no_paper_needed(a, clue)
            u = int(hashlib.sha256(f"{persona}{a}{clue}{salt}{self.salt}{len(heads)}".encode()).hexdigest()[:8], 16) / 16 ** 8
            moves.append((1 / (1 + math.exp(-z)) - u, wid, a))
        gap, wid, a = max(moves)
        return {"word": wid, "guess": a if gap > 0 else "", "basis": "memory" if gap > 0 else "none", "confidence": 50, "thought": "Demo move"}


def one_life(args):
    """One creator's life in one hidden world: 5 training days, then v0 and the learned creator on 3 new days."""
    from .coach import learn
    from .creator import Creator, new_state
    from .player import Player
    settings, world, t = args
    llm = StandIn(world, t)
    player = Player(llm, settings)

    def go(state, day):
        stories = news(day)
        puzzle, why = Creator(llm, settings, state).make(stories, day, "sim", lambda *_: None)
        return puzzle, why, [player.play(p, puzzle, player.read(p, stories)) for p in PERSONAS]
    first = state = new_state()
    for n in range(5):
        puzzle, why, plays = go(state, f"train-{t}-{n}")
        state, _ = learn(llm, settings, state, puzzle, why, plays)
    return world, {name: [p["words_solved"] for n in range(3) for p in go(st, f"test-{t}-{n}")[2]]
                   for name, st in (("first", first), ("learned", state))}


def simulate(settings, trials=10):
    """Does the learning step itself work? Many made-up lives of the creator in three hidden worlds."""
    from concurrent.futures import ProcessPoolExecutor
    from .beliefs import miss_distance
    res = {w: {"first": [], "learned": []} for w in WORLDS}
    with ProcessPoolExecutor() as ex:
        for world, scores in ex.map(one_life, [(settings, w, t) for w in WORLDS for t in range(trials)]):
            for k, v in scores.items():
                res[world][k] += v
    for world, r in res.items():
        print(f"{world:12} " + "   ".join(
            f"{k}: {sum(v) / len(v):.1f} words, {sum(miss_distance(x) == 0 for x in v) / len(v):.0%} on target, "
            f"{sum(map(miss_distance, v)) / len(v):.2f} away" for k, v in r.items()))
