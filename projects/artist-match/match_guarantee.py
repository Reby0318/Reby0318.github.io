"""Artist Match, part 2: can a rule be proven safe before it is used? Run: python3 projects/match_guarantee.py (about three minutes)

PLAN, written before running (December 25, 2026)
- Problem: the first rule picked the lowest confidence that looked safe on practice data. It kept the 1% limit in 10 of 20 repeats.
- Fix, from Learn then Test (Angelopoulos et al., arXiv 2110.01052, section 3.2) and SGR (Geifman and El-Yaniv, NeurIPS 2017):
  accept a confidence line only if an exact binomial test rejects "more than 1% of links are wrong" at the 10% level.
  Try lines in a fixed order, strictest first, and stop at the first one that fails.
- The order is set on the learning artists only: lines that would link 10%, 12%, 14% ... of them alone.
- The model has 9 numbers, so it needs few artists. Split: 20% learn, 50% prove, 30% test.
- One case per name when proving, so cases don't repeat an artist: half are randomly given a database without the right answer.
- Compare on 100 new splits (seeds 200 to 299): the old rule on its old split, the old rule on this split, and the proven rule.
- Then change the share of missing artists after the line is set, to see when the promise breaks.
"""
import bisect, concurrent.futures as cf, csv, json, math, random
import match_names as m

LIMIT, DOUBT, SHARES = 0.01, 0.10, (0, 25, 50, 75, 90)
OUT = m.DATA / "match_guarantee.csv"


def luck(wrong, n, limit=LIMIT):
    """Chance of seeing this few wrong links, or fewer, if the true share were exactly the limit. Small = proof of safety."""
    return sum(math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(limit) + (n - k) * math.log(1 - limit)) for k in range(wrong + 1))


def order(results):
    """Lines that link 10%, 12%, ... of these cases alone, strictest first."""
    sure = sorted((r[0] for r in results), reverse=True)
    lines = [sure[int(len(sure) * share / 100)] for share in range(10, 60, 2)]
    return [b for b in dict.fromkeys(lines) if b > 0]


def proven(lines, results):
    best = 1.01  # link nothing alone
    for bar in lines:
        links = [r for r in results if r[0] >= bar and r[2]]
        if luck(sum(not r[1] for r in links), len(links)) > DOUBT:
            break
        best = bar
    return best


def links_needed(true_share, chance=0.9):
    """How many checked links it takes to have this chance of proving the limit, if this share is really wrong."""
    n = 200
    while True:
        allowed = -1
        while luck(allowed + 1, n) <= DOUBT:
            allowed += 1
        if allowed >= 0 and luck(allowed, n, true_share) >= chance:
            return n
        n += 10


def cut(artists, seed, a, b):
    names = sorted({x["name"].lower() for x in artists})
    random.Random(seed).shuffle(names)
    place = {n: i / len(names) for i, n in enumerate(names)}
    return [[x for x in artists if lo <= place[x["name"].lower()] < hi] for lo, hi in ((0, a), (a, b), (b, 1))]


def trial(seed):
    artists, dice = json.loads(m.IN.read_text(encoding="utf-8"))["artists"], random.Random(seed)
    both = lambda group: [m.prepare(x, h) for x in group for h in (False, True)]
    out = []

    def judge(name, w, bar, test):
        listed, missing = ([m.decide(w, m.prepare(x, h)) for x in test] for h in (False, True))
        a, b = m.score(listed, bar), m.score(missing, bar)
        for share in SHARES:
            s = share / 100
            auto, wrong = (1 - s) * a["auto"] + s * b["auto"], (1 - s) * a["wrong"] + s * b["wrong"]
            out.append([seed, name, share, f"{bar:.3f}", f"{100 * auto / len(test):.1f}", f"{100 * wrong / auto:.3f}" if auto else "0"])

    learn, tune, test = cut(artists, seed, .5, .7)
    w = m.learn(both(learn))
    judge("looks safe, old split", w, m.choose_bar([m.decide(w, c) for c in both(tune)]), test)
    learn, tune, test = cut(artists, seed, .2, .7)
    w = m.learn(both(learn))
    judge("looks safe, new split", w, m.choose_bar([m.decide(w, c) for c in both(tune)]), test)
    one = list({x["name"].lower(): x for x in dice.sample(tune, len(tune))}.values())
    found = [m.decide(w, m.prepare(x, dice.random() < .5)) for x in one]
    judge("proven safe", w, proven(order([m.decide(w, c) for c in both(learn)]), found), test)
    return out


def main():
    with cf.ProcessPoolExecutor(6) as pool:
        rows = [r for result in pool.map(trial, range(200, 300)) for r in result]
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["split", "rule", "share_missing", "confidence", "share_alone", "share_wrong"], *rows])
    for name in dict.fromkeys(r[1] for r in rows):
        for share in SHARES:
            mine = [r for r in rows if r[1] == name and r[2] == share]
            wrong = [float(r[5]) for r in mine]
            print(f"{name:<24}{share:>3}% missing: within limit {sum(x <= 1 for x in wrong):>3} of {len(mine)}, average {sum(wrong) / len(wrong):.2f}% wrong, links {sum(float(r[4]) for r in mine) / len(mine):.1f}% alone, linked nothing {sum(float(r[4]) == 0 for r in mine)}")
    for true_share in (0.0025, 0.005, 0.0075):
        print(f"really wrong {100 * true_share:.2f}% of the time: about {links_needed(true_share):,} checked links to prove it")


if __name__ == "__main__":
    main()
