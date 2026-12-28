"""Step 1 of Artist Match. Collects possible matches from Wikidata for charted artists.

The answer key: Wikidata lists many artists' Spotify IDs, and the charts carry the same IDs. Artists with no ID there can't be scored.
Run: python3 projects/collect_names.py (about 2 minutes, needs internet). match_names.py does the test.
"""
import collections, concurrent.futures as cf, csv, json, pathlib, time, urllib.parse, urllib.request

DATA = pathlib.Path(__file__).parent / "data"
SONGS, OUT = DATA / "raw/track_origins.csv", DATA / "name_candidates.json"
BATCH = 150


def ask(query):
    body = urllib.parse.urlencode({"query": query, "format": "json"}).encode()
    for wait in (3, 10, 30, 60):
        try:
            q = urllib.request.Request("https://query.wikidata.org/sparql", body, {"User-Agent": "music-catalog-matching-study/1.0", "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(q, timeout=90) as r:
                return [{k: v["value"] for k, v in row.items()} for row in json.load(r)["results"]["bindings"]]
        except Exception as problem:
            last = problem
            time.sleep(wait)
    raise last


def artists():
    """Every charted artist: name, home country if the charts show one, and chart points."""
    out = {}
    with open(SONGS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            a = out.setdefault(r["artist_id"], {"id": r["artist_id"], "name": r["artist"], "home": r["origin_market_code"].strip("_") if r["has_home_market"] == "1" else "", "points": 0.0})
            a["points"] += float(r["chart_points"])
    return sorted(out.values(), key=lambda a: a["id"])


def batches(items, size=BATCH):
    items = list(items)
    return [items[i:i + size] for i in range(0, len(items), size)]


def values(items):
    return " ".join(items)


def main():
    everyone, tail = artists(), lambda row, k: row[k].rsplit("/", 1)[1]
    quote = lambda s: json.dumps(s, ensure_ascii=False)
    key, found, about = collections.defaultdict(set), collections.defaultdict(dict), {}
    with cf.ThreadPoolExecutor(4) as pool:
        run = lambda template, items: (r for rows in pool.map(ask, [template % values(b) for b in batches(items)]) for r in rows)
        for r in run("SELECT ?id ?item { VALUES ?id { %s } ?item wdt:P1902 ?id }", [quote(a["id"]) for a in everyone]):
            key[r["id"]].add(tail(r, "item"))
        known = [a for a in everyone if key[a["id"]]]
        print(f"{len(known):,} of {len(everyone):,} artists have an answer key", flush=True)
        names = [f"{quote(n)}@{lang}" for n in sorted({a["name"] for a in known}) for lang in ("en", "mul")]
        # An item whose main name matches is a stronger candidate than one where it is only listed as another name.
        for field, main_name in (("skos:altLabel", 0), ("rdfs:label", 1)):
            for r in run("SELECT ?name ?item { VALUES ?name { %s } ?item " + field + " ?name }", names):
                found[r["name"]][tail(r, "item")] = main_name
        items = sorted({q for options in found.values() for q in options})
        print(f"{len(items):,} possible matches", flush=True)
        ask_for = ["wd:" + q for q in items if q.startswith("Q")]
        for r in run("SELECT ?item ?links { VALUES ?item { %s } ?item wikibase:sitelinks ?links }", ask_for):
            about[tail(r, "item")] = {"size": int(r["links"]), "kinds": set(), "countries": set()}
        for r in run("SELECT ?item ?k { VALUES ?item { %s } ?item wdt:P31|wdt:P106 ?k }", ask_for):
            about[tail(r, "item")]["kinds"].add(tail(r, "k"))
        for r in run("SELECT ?item ?c { VALUES ?item { %s } ?item wdt:P27|wdt:P495 [ wdt:P297 ?c ] }", ask_for):
            about[tail(r, "item")]["countries"].add(r["c"].lower())
    for a in known:
        a["right"] = sorted(key[a["id"]])
        a["options"] = [{"q": q, "main": m, "size": about[q]["size"], "kinds": sorted(about[q]["kinds"]), "countries": sorted(about[q]["countries"])}
                        for q, m in sorted(found[a["name"]].items()) if q in about]
    OUT.write_text(json.dumps({"charted": len(everyone), "artists": known}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved {OUT.name}")


if __name__ == "__main__":
    main()
