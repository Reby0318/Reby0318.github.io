"""Project 2, Who gets heard? 180 years of New York Philharmonic subscription programs.

Data: New York Philharmonic performance history (CC0) and Wikidata (CC0).
Run: python3 projects/who_gets_heard.py          (about 1 minute; downloads 39 MB the first time)
"""
import collections, csv, json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = pathlib.Path(__file__).parent / "data"
RAW, PEOPLE = HERE / "raw/nyphil.json", HERE / "composers.csv"
SOURCE = "https://raw.githubusercontent.com/nyphilarchive/PerformanceHistory/main/Programs/json/complete.json"
AGENT = {"User-Agent": "MusicDataStudy/0.1 ( https://github.com/Reby0318 )"}


# The archive leaves out most accents. These spellings are the ones Wikidata knows.
SPELLINGS = {
    "Dun Tan": "Tan Dun",
    "Yi Chen": "Chen Yi",
    "Lu Wang": "Wang Lu",
    "Arvo Paert": "Arvo Pärt",
    "Antonín Dvorak": "Antonín Dvořák",
    "Franz Joseph Haydn": "Joseph Haydn",
    "Béla Bartok": "Béla Bartók",
    "Sir Edward Elgar": "Edward Elgar",
    "Modest Musorgsky": "Modest Mussorgsky",
    "Anton von Webern": "Anton Webern",
    "Zoltán Kodaly": "Zoltán Kodály",
    "Leoš Janacek": "Leoš Janáček",
    "John Corigliano Jr.": "John Corigliano",
    "Jeanne-Louise Farrenc": "Louise Farrenc",
    "Ruth Porter Crawford": "Ruth Crawford Seeger",
    "Alexander Glazunov": "Aleksandr Glazunov",
    "Mikhail Glinka": "Michail Glinka",
    "Edward A. MacDowell": "Edward MacDowell",
    "Witold Lutoslawski": "Witold Lutosławski",
    "Gabriel-Urbain Faure": "Gabriel Fauré",
    "Erich Korngold": "Erich Wolfgang Korngold",
    "Anatoli Lyadov": "Anatoly Lyadov",
    "Dmitri Kabalevsky": "Dmitry Kabalevsky",
    "Andre Ernest Modeste Gretry": "André Grétry",
    "Johann Hummel": "Johann Nepomuk Hummel",
    "Erno Dohnanyi": "Ernst von Dohnányi",
    "Thomas Ades": "Thomas Adès",
    "Peter Von Lindpaintner": "Peter Josef von Lindpaintner",
    "Miklós Rozsa": "Miklós Rózsa",
    "Felix Weingartner": "Felix von Weingartner",
    "Nikolai Miaskovsky": "Nikolai Myaskovsky",
    "Emil Nikolaus von Reznicek": "Emil von Reznicek",
    "Ilderbando Pizzetti": "Ildebrando Pizzetti",
    "Mily Alekseyevich Balakirev": "Mily Balakirev",
    "Rudolf Sieczynski": "Rudolf Sieczyński",
    "Etienne Nicolas Mehul": "Étienne Méhul",
    "Henry Charles Litolff": "Henry Litolff",
    "Adolf Von Henselt": "Adolf von Henselt",
    "Vassili Kalinnikov": "Vasily Kalinnikov",
    "Franz Von Suppe": "Franz von Suppé",
    "Giuseppe Saverio Mercadante": "Saverio Mercadante",
    "Charles-Auguste de Beriot": "Charles Auguste de Bériot",
    "Eugen D'Albert": "Eugen d'Albert",
    "Victor De Sabata": "Victor de Sabata",
    "Gottfried Von Einem": "Gottfried von Einem",
    "Georgy Kurtag": "György Kurtág",
    "Raminta Serksnyte": "Raminta Šerkšnytė",
    "Zibuokle Martinaityte": "Žibuoklė Martinaitytė",
    "Mieczyeslaw Weinberg": "Mieczysław Weinberg",
    "Joseph Chevalier de Saint-Georges Bologne": "Joseph Bologne, Chevalier de Saint-Georges",
    "Bohuslav Martinu": "Bohuslav Martinů",
    "Oscar Hernandez": "Oscar Hernández",
    "Eugène Ysaye": "Eugène Ysaÿe",
    "Francisco Tarrega": "Francisco Tárrega",
    "Edgard Varese": "Edgard Varèse",
    "Alfred Grunfeld": "Alfred Grünfeld",
    "Georges Enescu": "George Enescu",
    "Peteris Vasks": "Pēteris Vasks",
    "Hiromi Hiromi": "Hiromi Uehara",
    "Nhat Hanh Thich": "Thích Nhất Hạnh",
    "Paquito Lopez Vidal": "Paquito López Vidal",
}


def tidy(name):
    """'Tchaikovsky,  Pyotr  Ilyich' becomes 'Pyotr Ilyich Tchaikovsky'."""
    parts = [" ".join(p.split()) for p in re.sub(r"\[.*?\]|\(.*?\)", "", name).split(",")]
    name = " ".join([*parts[1:2], parts[0], *parts[2:]]).strip()
    return SPELLINGS.get(name, name)


def programs():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(SOURCE, RAW)
    for p in json.loads(RAW.read_text(encoding="utf-8"))["programs"]:
        if p["orchestra"] != "New York Philharmonic" or \
                not any(c["eventType"] == "Subscription Season" for c in p["concerts"]):
            continue
        # One row per piece per program, however many movements are listed.
        works = {w["ID"].split("*")[0]: w["composerName"] for w in p["works"]
                 if w.get("composerName") and not w["composerName"].startswith(("Traditional", "Anonymous", "Anthem"))}
        yield int(p["season"][:4]), works


def lookup(names):
    """Ask Wikidata for the gender, birth and death year of each composer name."""
    found, names = {}, sorted(names)
    for i in range(0, len(names), 120):
        values = " ".join(f"{json.dumps(n, ensure_ascii=False)}@{lang}" for n in names[i:i + 120] for lang in ("en", "mul"))
        query = f"""SELECT ?name ?p ?g (MIN(YEAR(?b)) AS ?born) (MIN(YEAR(?d)) AS ?died) (MAX(?l) AS ?links) WHERE {{
          VALUES ?name {{ {values} }} ?p rdfs:label|skos:altLabel ?name; wdt:P106 ?job; wikibase:sitelinks ?l.
          VALUES ?job {{ wd:Q36834 wd:Q753110 wd:Q1415090 wd:Q486748 wd:Q158852 wd:Q639669 }}
          OPTIONAL {{ ?p wdt:P21 ?g }} OPTIONAL {{ ?p wdt:P569 ?b }} OPTIONAL {{ ?p wdt:P570 ?d }} }} GROUP BY ?name ?p ?g"""
        body = urllib.parse.urlencode({"query": query, "format": "json"}).encode()
        for wait in (0, 5, 15):
            time.sleep(wait)
            try:
                rows = json.load(urllib.request.urlopen(urllib.request.Request(
                    "https://query.wikidata.org/sparql", body, AGENT), timeout=50))["results"]["bindings"]
                break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                rows = None
        if rows is None:
            raise SystemExit("Wikidata is busy. Try again later.")
        for r in rows:
            get = lambda k: r[k]["value"] if k in r else ""
            person = {"name": get("name"), "wikidata": get("p").split("/")[-1], "links": int(get("links") or 0),
                      "gender": {"Q6581097": "man", "Q6581072": "woman"}.get(get("g").split("/")[-1], "other" if get("g") else ""),
                      "born": get("born"), "died": get("died")}
            # Two people can share a name. Keep the better-known one.
            if person["links"] > found.get(person["name"], {"links": -1})["links"]:
                found[person["name"]] = person
        print(f"  {min(i + 120, len(names))} of {len(names)} names, {len(found)} found", flush=True)
        time.sleep(1)
    return found


def people(names):
    found = {}
    if PEOPLE.exists():
        with open(PEOPLE, encoding="utf-8") as f:
            found = {r["name"]: r for r in csv.DictReader(f)}
    todo = set(names) - set(found)
    if todo:
        new = lookup(todo)
        found.update({n: new.get(n, {"name": n}) for n in todo})
        with open(PEOPLE, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["name", "wikidata", "links", "gender", "born", "died"], restval="")
            w.writeheader()
            w.writerows(found[n] for n in sorted(found))
    return found


def main():
    rows = [(year, work, tidy(composer)) for year, works in programs() for work, composer in works.items()]
    who, first = people({r[2] for r in rows}), {}
    for year, _, name in rows:
        first[name] = min(year, first.get(name, year))
    # A composer born after (or just before) the first performance is a namesake, so drop the match.
    who = {n: p for n, p in who.items() if n in first and p.get("born") and (int(p["born"]) <= first[n] - 10)}
    heard, decades = set(), collections.defaultdict(list)
    for year, work, name in sorted(rows):
        p = who.get(name, {})
        alive = None if not p.get("born") else (not p["died"] or int(p["died"]) >= year) and year - int(p["born"]) < 105
        decades[year // 10 * 10].append((name, p.get("gender", ""), alive, work not in heard))
        heard.add(work)
    out = []
    for decade, d in sorted(decades.items()):
        top = collections.Counter(x[0] for x in d).most_common(10)
        known, dated = [x for x in d if x[1]], [x for x in d if x[2] is not None]
        out.append({"decade": decade, "pieces": len(d), "gender_known": len(known),
                    "women": sum(x[1] == "woman" for x in known), "dates_known": len(dated),
                    "living": sum(x[2] for x in dated), "top10": sum(n for _, n in top), "first_time": sum(x[3] for x in d),
                    "most_played": top[0][0]})
    with open(HERE / "who_gets_heard.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
    seasons = collections.defaultdict(list)
    for year, _, name in rows:
        if year >= 2014 and who.get(name, {}).get("gender"):
            seasons[year].append(who[name]["gender"] == "woman")
    with open(HERE / "recent_seasons.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["season", "pieces", "women"], *((f"{y}-{(y + 1) % 100:02d}", len(v), sum(v)) for y, v in sorted(seasons.items()))])
    recent = collections.Counter(tidy_name for year, _, tidy_name in rows if year >= 2010)
    with open(HERE / "top_composers.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["composer", "times_programmed_since_2010"], *recent.most_common(15)])
    for r in out:
        pc = lambda a, b: f"{100 * r[a] / r[b]:.1f}%" if r[b] else "-"
        print(r["decade"], r["pieces"], "women", pc("women", "gender_known"), "living", pc("living", "dates_known"),
              "top10", pc("top10", "pieces"), "new", pc("first_time", "pieces"), "coverage", pc("gender_known", "pieces"))


if __name__ == "__main__":
    main()
