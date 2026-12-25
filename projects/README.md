# Two data projects

| Project | Run | Data |
|---|---|---|
| **Missing Song IDs**: which songs lack the codes used to pay writers | `python3 projects/missing_ids.py` | MusicBrainz (CC0) |
| **Who Gets Heard?**: whose music one major orchestra plays | `python3 projects/who_gets_heard.py` | New York Philharmonic archive and Wikidata (CC0) |

Python 3 only, nothing to install. `missing_ids.py` continues from the saved CSV; delete that file to collect everything again.

**Limits.** MusicBrainz is built by volunteers, so a code missing there may exist elsewhere. The orchestra project covers one orchestra, and about 4% of its 2020s pieces couldn't be matched to a composer record.
