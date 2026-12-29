"""Project 1, Missing song IDs. Counts how many entries in MusicBrainz lack the codes royalties rely on.

ISWC identifies a composition and ISRC identifies a recording. Run: python3 projects/missing_ids.py (a few minutes; run again if it stops)
MusicBrainz is written by volunteers. A missing code there does not prove the code was never issued.
"""
import csv, datetime, json, pathlib, time, urllib.error, urllib.parse, urllib.request

OUT = pathlib.Path(__file__).parent / "data/missing_ids.csv"
LANGUAGES = {"English": "lang:eng", "Spanish": "lang:spa", "French": "lang:fra", "German": "lang:deu",
             "Italian": "lang:ita", "Portuguese": "lang:por", "Dutch": "lang:nld", "Swedish": "lang:swe",
             "Finnish": "lang:fin", "Japanese": "lang:jpn", "Korean": "lang:kor",
             "Chinese": "(lang:zho OR lang:cmn OR lang:yue)"}
COUNTRIES = {"United States": "US", "United Kingdom": "GB", "Germany": "DE", "France": "FR", "Japan": "JP",
             "South Korea": "KR", "Taiwan": "TW", "China": "CN", "Brazil": "BR", "Mexico": "MX", "India": "IN"}
GENRES = ["classical", "jazz", "pop", "rock", "hip hop", "electronic"]


def count(entity, query):
    url = f"https://musicbrainz.org/ws/2/{entity}?" + urllib.parse.urlencode({"query": query, "limit": 1, "fmt": "json"})
    for wait in (1.1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30):  # one request a second is the limit; wait longer when the server is busy
        time.sleep(wait)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MusicDataStudy/0.1 ( https://github.com/Reby0318 )"})
            return json.load(urllib.request.urlopen(request, timeout=20))["count"]
        except (urllib.error.URLError, TimeoutError):
            continue
    raise SystemExit("MusicBrainz is busy. Try again later; finished results are saved.")


def main():
    jobs = [("Lyrics language", n, "work", q, "iswc:T*") for n, q in LANGUAGES.items()]
    jobs += [("Release country", n, "recording", f"country:{c}", "isrc:*") for n, c in COUNTRIES.items()]
    jobs += [("Genre tag", g.capitalize(), "recording", f'tag:"{g}"', "isrc:*") for g in GENRES]
    columns = ["group", "name", "total", "with_id", "collected"]
    # Continue where the last run stopped. Delete the CSV to collect everything again.
    rows = list(csv.reader(open(OUT, encoding="utf-8")))[1:] if OUT.exists() else []
    done = {(r[0], r[1]) for r in rows}
    for group, name, entity, query, code in jobs:
        if (group, name) in done:
            continue
        total, have = count(entity, query), count(entity, f"{query} AND {code}")
        rows.append([group, name, total, have, datetime.date.today().isoformat()])
        with open(OUT, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([columns, *rows])
        print(f"{group}: {name}: {have:,} of {total:,} have a code ({100 * have / total:.0f}%)", flush=True)


if __name__ == "__main__":
    main()
