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
- Only new publications are collected: those already in the Excel files are not opened again, and lists that
  show the newest first stop after 2 pages of publications we already have. `http://` and `https://` links to
  the same page count as one publication.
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

## The weekly run

`.github/workflows/weekly.yml` runs every Monday morning on GitHub:

1. **Scrape** (`main.py`): adds the new publications to the Excel files.
2. **Filter** (`review.py`): Claude sorts the new publications by title and description, before anything is downloaded.
3. **Download** (`pdf_download.py`): gets the PDFs of the `KEEP` publications only, into one zip file for the week.
4. **Save**: the Excel files and the log go into the repo, the zip file is stored on GitHub (see below).

### Set it up once

1. Repo **Settings > Secrets and variables > Actions > New repository secret**: name `ANTHROPIC_API_KEY`, value a
   key from the Claude Console (https://platform.claude.com). Never put the key in a file of this repo.
2. **Actions** tab: if GitHub asks, enable workflows (they start disabled in a fork), and enable *Weekly health scrape*.
3. *Weekly health scrape* > **Run workflow** runs it right away.

Without the key the publications are still collected, and the run is shown as failed.

## Filter: KEEP, EXCLUDE, CHECK, MOVE

The result is in the `Decision` and `Decision Reason` columns of each Excel file.

| Decision | Meaning |
| --- | --- |
| `KEEP` | passes every rule; its PDF is downloaded |
| `EXCLUDE` | clearly fails a rule; the row stays in the file, nothing is deleted |
| `CHECK` | a rule could not be decided; the row is **yellow**, for a person to check |
| `MOVE TO ECONOMICS`, `MOVE TO ENVIRONMENT`, `MOVE TO EDUCATION` | a good report that belongs to another sector |

- The rules are in `review_criteria.md`. Edit that file to change them.
- A decision is never changed by the program, so you can correct any of them by hand in Excel. Change a `CHECK` to
  `KEEP` and the next run downloads its PDF. Clear the cell to have the row reviewed again.
- Settings in `config.json`, `review`: `published_since` (older publications are collected but not filtered or
  downloaded), `min_year` (the date rule), `model` (`claude-opus-5-6` is the most careful, `claude-sonnet-5-6` costs
  half, `claude-haiku-5-5` is the cheapest), `effort` (`low`, `medium`, `high`), `batch_size`, `parallel`.
- To catch up on older publications: **Run workflow** and fill in a date such as `2026-06-01`.

```
python review.py                      # new publications, all sources
python review.py Who --limit 20       # try the rules on a few rows
python review.py --since 2026-06-01   # older ones as well
```

On a laptop, sign in first: `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`

## PDFs

Each week's PDFs are in one file, such as `health_pdfs_2026-W53.zip`, with a folder per source. Above 1.9 GB a
second file `..._part2.zip` is added.

- **Where:** on a laptop in the folder `zips/`. On GitHub, in a private repo under **Releases**, where they stay. In a
  public repo everybody could download them there, so they are kept with the run instead (**Actions** > the run >
  *Artifacts*) and **GitHub deletes them after 90 days**: download them before that.
- `PDF File` says which zip has the PDF, and where in it. `PDF Note` says why a PDF is missing: *No PDF* is
  final, *Not downloaded yet* is tried again the next week.
- The same file is stored once. Files without readable text go to the folder `to_delete` in the zip.
- If the zip cannot be stored, its PDFs are not marked as downloaded, and the next run gets them again.

`python pdf_download.py` (or `python pdf_download.py Who --limit 5`) does this step on its own.

## Adding a source

Create `<Name>.py` with a class `<Name>` whose `run()` returns a list of dicts made with `helpers.row(...)`
(lists split into pages can simply extend `helpers.PagedList`), then add `"<Name>"` to `"operational"`.

The older PDF scripts, which read the hand-filtered sheets on the laptop, are in `pdf_downloaders/`.
