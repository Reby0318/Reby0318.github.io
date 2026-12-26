# Artist Match

Two artists can share a name. When can a computer link one to a database by itself, and when should a person check?

Run `python3 match_names.py`. Add `repeat` to redo the test on 20 other splits. Python 3 only, nothing to install.

| File | What it holds |
|---|---|
| `data/name_candidates.json` | Charted artists and every possible match in Wikidata |
| `data/match_rules.csv` | Results for each rule and confidence line |
| `data/match_repeats.csv` | The 20 repeats |
| `data/match_mistakes.csv` | Every wrong link |

`collect_names.py` gathered the matches. It needs a chart file that isn't included here, so start from the saved JSON.

**Result.** With half the artists missing, the model made 1.3 wrong links in 100 (range 0.8 to 2.1), and the limit set before testing was 1. Over 20 repeats it stayed within the limit 10 times. The advice is to let it suggest and have a person approve.

**Limits.** Only artists with a Spotify ID on Wikidata could be scored, the missing artists are simulated, and the answer key has some mistakes. Matches come from Wikidata (CC0).
