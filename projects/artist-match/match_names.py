"""Artist Match. When can a computer link an artist to a database by itself, and when should a person check?

Two artists can share a name. Link the wrong one and the credits, and possibly the money, go to a stranger.
A small model scores every possible match, plus "none of these". It learns from half the artists, picks its confidence rule
on a fifth, and is scored once on the rest. Spotify IDs are the answer key; the model never sees them.
Run: python3 projects/match_names.py (seconds, no installs). Add "repeat" to redo it on 20 other splits (about a minute). collect_names.py gathers the data.
"""
import concurrent.futures as cf, csv, json, math, pathlib, random, sys

DATA = pathlib.Path(__file__).parent / "data"
IN, OUT, GROUPS, MISTAKES = DATA / "name_candidates.json", DATA / "match_rules.csv", DATA / "match_groups.csv", DATA / "match_mistakes.csv"
REPEATS = DATA / "match_repeats.csv"
SEED, LIMIT, MAX_WRONG = 3, 25, 1.0  # MAX_WRONG was set before testing: at most 1 wrong link in 100 made without a person
MUSIC = set("""Q177220 Q753110 Q2252262 Q639669 Q215380 Q36834 Q488205 Q183945 Q55960555 Q130857 Q855091 Q822146 Q9212979 
Q486748 Q60723829 Q5741069 Q2643890 Q386854 Q158852 Q806349 Q15981151 Q584301 Q12800682 Q1198887 Q1259917 
Q216337 Q56816954 Q7628270 Q641066 Q9648008 Q281643 Q2088357 Q10816969 Q109940 Q131186 Q42998 Q105756498 Q1076502""".split())
NOT_ARTIST = {"Q4167410", "Q101352", "Q202444", "Q11879590", "Q12308941", "Q3409032", "Q22808320"}  # disambiguation and name pages
FEATURES = ["music", "main name", "size", "same country", "different country", "person or band, not music", "name page", "music and size"]


def describe(artist, c):
    kinds = set(c["kinds"])
    music, size = bool(kinds & MUSIC), math.log1p(c["size"]) / 3
    known = bool(artist["home"] and c["countries"])
    same = known and artist["home"] in c["countries"]
    return [music, c["main"], size, same, known and not same, "Q5" in kinds and not music, bool(kinds & NOT_ARTIST), music * size]


def prepare(artist, hide=False):
    """hide=True removes the right answer, as when the artist isn't in the database and only namesakes are."""
    options = [c for c in artist["options"] if not (hide and c["q"] in artist["right"])]
    options = sorted(options, key=lambda c: (not set(c["kinds"]) & MUSIC, -c["main"], -c["size"]))[:LIMIT]
    rows = [[float(v) for v in describe(artist, c)] for c in options]
    right = [i for i, c in enumerate(options) if c["q"] in artist["right"]]
    return {"artist": artist, "options": options, "rows": rows, "right": right, "hidden": hide}


def chances(w, rows):
    """Chance of each option being right. The last one is 'none of these', scored by a single number, w[-1]."""
    s = [sum(a * b for a, b in zip(w, r)) for r in rows] + [w[-1]]
    top = max(s)
    e = [math.exp(v - top) for v in s]
    t = sum(e)
    return [v / t for v in e]


def learn(cases, rounds=220, step=0.6, keep=0.0005):
    """Multinomial logistic regression, trained by gradient ascent with momentum."""
    n = len(FEATURES)
    w, speed = [0.0] * (n + 1), [0.0] * (n + 1)
    for _ in range(rounds):
        g = [0.0] * (n + 1)
        for c in cases:
            p = chances(w, c["rows"])
            good = c["right"] or [len(c["rows"])]
            total = sum(p[i] for i in good)
            for i, chance in enumerate(p):
                pull = (chance / total if i in good else 0) - chance
                if i == len(c["rows"]):
                    g[n] += pull
                else:
                    for j, v in enumerate(c["rows"][i]):
                        if v:
                            g[j] += pull * v
        for j in range(n + 1):
            speed[j] = 0.8 * speed[j] + step * (g[j] / len(cases) - keep * w[j])
            w[j] += speed[j]
    return w


def decide(w, case):
    """(confidence, picked the right one?, the pick). A pick of 'none' always goes to a person, so its confidence is 0."""
    p = chances(w, case["rows"])
    i = max(range(len(p)), key=p.__getitem__)
    return (0.0, False, None) if i == len(case["rows"]) else (p[i], i in case["right"], case["options"][i])


def famous(case):
    """The simple rule to beat: always link the best-known musician with that name."""
    o = [i for i, c in enumerate(case["options"]) if set(c["kinds"]) & MUSIC]
    if not o:
        return 0.0, False, None
    i = max(o, key=lambda i: case["options"][i]["size"])
    return 1.0, i in case["right"], case["options"][i]


def only_one(case):
    """A cautious rule: link only when exactly one musician has that name."""
    o = [i for i, c in enumerate(case["options"]) if set(c["kinds"]) & MUSIC]
    return (1.0, o[0] in case["right"], case["options"][o[0]]) if len(o) == 1 else (0.0, False, None)


def interval(k, n):
    if not n:
        return 0, 100
    p, z = k / n, 1.96
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0, 100 * (mid - half)), 100 * (mid + half)


def score(results, bar):
    auto = [r for r in results if r[0] >= bar and r[2]]
    wrong = sum(not r[1] for r in auto)
    return {"cases": len(results), "auto": len(auto), "wrong": wrong, "auto_share": 100 * len(auto) / len(results), "wrong_share": 100 * wrong / len(auto) if auto else 0}


def choose_bar(results, limit=MAX_WRONG):
    """The lowest confidence that keeps wrong links within the limit."""
    for bar in [x / 1000 for x in range(300, 1000, 5)]:
        s = score(results, bar)
        if s["auto"] and s["wrong_share"] <= limit:
            return bar
    return 1.01


def alphabet(name):
    return "Latin letters" if all(ord(c) < 0x250 for c in name if c.isalpha()) else "Other scripts"


def split(artists, seed=SEED):
    """By name, so two artists who share a name never sit on both sides."""
    names = sorted({a["name"].lower() for a in artists})
    random.Random(seed).shuffle(names)
    place = {n: i / len(names) for i, n in enumerate(names)}
    return [[a for a in artists if lo <= place[a["name"].lower()] < hi] for lo, hi in ((0, .5), (.5, .7), (.7, 1))]


def again(seed):
    """The whole test on a different split, once for each limit used when setting the rule."""
    train, tune, test = split(json.loads(IN.read_text(encoding="utf-8"))["artists"], seed)
    train, tune, test = ([prepare(a, h) for a in group for h in (False, True)] for group in (train, tune, test))
    w = learn(train)
    tuned, tested = [decide(w, c) for c in tune], [decide(w, c) for c in test]
    return [[seed, limit, bar := choose_bar(tuned, limit), f"{(s := score(tested, bar))['auto_share']:.1f}", f"{s['wrong_share']:.2f}"] for limit in (1.0, 0.5)]


def repeat():
    with cf.ProcessPoolExecutor(4) as pool:
        rows = [r for result in pool.map(again, range(100, 120)) for r in result]
    with open(REPEATS, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["split", "limit_used_to_set_rule", "confidence", "share_alone", "share_wrong"], *rows])
    for limit in (1.0, 0.5):
        wrong = [float(r[4]) for r in rows if r[1] == limit]
        print(f"rule set at {limit}%: {sum(w <= MAX_WRONG for w in wrong)} of {len(wrong)} tests stayed within {MAX_WRONG}% wrong, average {sum(wrong) / len(wrong):.2f}%")


def main():
    data = json.loads(IN.read_text(encoding="utf-8"))
    train, tune, test = split(data["artists"])
    both = lambda group: [prepare(a, h) for a in group for h in (False, True)]
    w = learn(both(train))
    print({k: round(v, 2) for k, v in zip(FEATURES + ["none of these"], w)})
    bars = {"listed": choose_bar([decide(w, prepare(a)) for a in tune]), "half missing": choose_bar([decide(w, c) for c in both(tune)])}
    print("confidence needed:", bars)
    worlds = {"listed": [prepare(a) for a in test], "half missing": both(test)}
    rows = []
    for world, cases in worlds.items():
        for rule, found, bar in (("Best-known namesake", [famous(c) for c in cases], .5), ("Only one namesake", [only_one(c) for c in cases], .5),
                                 ("Model, no limit", [decide(w, c) for c in cases], 0), ("Model with a person", [decide(w, c) for c in cases], bars[world])):
            s = score(found, bar)
            low, high = interval(s["wrong"], s["auto"])
            rows.append([world, rule, f"{bar:.3f}", s["cases"], s["auto"], s["wrong"], f"{s['auto_share']:.1f}", f"{s['wrong_share']:.2f}", f"{low:.2f}", f"{high:.2f}"])
            print(*rows[-1], sep=" | ")
        found = [decide(w, c) for c in cases]
        for b in range(30, 100, 2):
            s = score(found, b / 100)
            rows.append([world, "curve", b / 100, s["cases"], s["auto"], s["wrong"], f"{s['auto_share']:.1f}", f"{s['wrong_share']:.2f}", "", ""])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["world", "rule", "confidence", "artists", "linked_alone", "wrong", "share_alone", "share_wrong", "low", "high"], *rows])
    middle = sorted(a["points"] for a in test)[len(test) // 2]
    kinds = {"Name": lambda a: alphabet(a["name"]), "Chart success": lambda a: "Top half" if a["points"] >= middle else "Bottom half"}
    groups, mistakes, cases = [], [], worlds["half missing"]
    for kind, label in kinds.items():
        for value in sorted({label(a) for a in test}):
            s = score([decide(w, c) for c in cases if label(c["artist"]) == value], bars["half missing"])
            low, high = interval(s["wrong"], s["auto"])
            groups.append([kind, value, s["cases"], s["auto"], s["wrong"], f"{s['auto_share']:.1f}", f"{s['wrong_share']:.2f}", f"{low:.2f}", f"{high:.2f}"])
            print(*groups[-1], sep=" | ")
    for c in cases:
        p, ok, pick = decide(w, c)
        if pick and p >= bars["half missing"] and not ok:
            mistakes.append([c["artist"]["name"], c["artist"]["home"], "not in the database (simulated)" if c["hidden"] else "in the database" if c["right"] else "under another name", f"https://www.wikidata.org/wiki/{pick['q']}", f"https://www.wikidata.org/wiki/{c['artist']['right'][0]}", f"{p:.3f}"])
    with open(GROUPS, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["group", "value", "artists", "linked_alone", "wrong", "share_alone", "share_wrong", "low", "high"], *groups])
    with open(MISTAKES, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["artist", "home", "right_answer_was", "linked_to", "right_one", "confidence"], *sorted(mistakes, key=lambda m: -float(m[-1]))])
    print(f"{len(data['artists']):,} artists: {len(train):,} to learn, {len(tune):,} to set the rule, {len(test):,} to test. {len(mistakes)} mistakes saved.")


if __name__ == "__main__":
    repeat() if "repeat" in sys.argv else main()
