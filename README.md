# Health publications

Weekly collection of health publications and reports (titles, links, dates, countries, abstracts)
from international organisations, NGOs and research networks, for the Enmaeya project (Hariri Foundation).
Same structure as the Jobs, Economy, Education and Environment scrapers.

| File | Source |
| --- | --- |
| `Reliefweb.py` | ReliefWeb latest updates, with country, source and type |
| `Who.py` | WHO publications, with the countries each one covers (WHO's public data feed) |
| `Oecd.py` | OECD health publications, 9 health policy topics |
| `Worldbank.py` | World Bank Open Knowledge Repository, subject Health (public API) |
| `Unescwa.py` | UN ESCWA publications (public JSON feed) |
| `Undp.py` | UNDP health publications (health topic and SDG filters) |
| `Iom.py` | IOM publications on migration health |
| `Wef.py` | World Economic Forum publications |
| `Hrw.py` | Human Rights Watch publications on health |
| `Rescue.py` | International Rescue Committee reports on health |
| `Emphnet.py` | EMPHNET research papers and annual reports |
| `Caritas.py` | Caritas articles and stories |
| `Amel.py` | Amel Association publications |
| `Arabbarometer.py` | Arab Barometer publications on health and wellbeing |
| `Savethechildren.py` | Save the Children health library |

## How it works

- `main.py` runs every source listed under `"operational"` in `config.json`, 4 at a time.
- Each source keeps **one Excel file** (`Who.xlsx`, `Hrw.xlsx`, ...) with the columns First Seen, Last Seen,
  Organization, Series, Title, Link, Date, Year, Document Type, Country / Region, Authors, Description,
  PDF Link, Source Page. Each run adds new publications (*First Seen* = that day) and updates *Last Seen* for
  the ones found again. Nothing is deleted.
- The first run of a source starts from the file its old script wrote (`hrw_publications.xlsx`,
  `reliefweb_publications.xlsx`, ...), so nothing collected before is lost.
- Publications already collected are not opened again, and lists that show the newest first stop after
  2 pages of publications we already have.
- `logs/scraper_log.txt` gets one line per event: *started*, *N found, N new links collected*,
  *finished* or *FAILED* (with the error), and a line for the start and end of each run.
- `config.json`: `min_year` (default 2020; a source can have its own under `params`), `parallel_sites`,
  `headless` (true = no Chrome windows), and per-source settings under `params`.

## Run

```
python -m pip install -r requirements.txt
python main.py                  # all sources
python main.py Who Hrw          # only some
python Hrw.py                   # one source on its own
```

Automatic weekly run on GitHub: `.github/workflows/weekly.yml` (Monday morning).

## Adding a source

Create `<Name>.py` with a class `<Name>` whose `run()` returns a list of dicts made with `helpers.row(...)`
(lists split into pages can simply extend `helpers.PagedList`), then add `"<Name>"` to `"operational"`.

The PDF download scripts are in `pdf_downloaders/`; the PDFs themselves stay on the laptop and are not
uploaded to GitHub.
