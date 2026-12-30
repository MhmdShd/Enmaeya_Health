"""
Health publications - runs every source in config.json "operational" and keeps ONE Excel
file per source (Who.xlsx, Oecd.xlsx, ...), same structure as the Jobs scrapers.

Each source lives in <Name>.py with a class <Name> whose run() returns a list of dicts
(columns: see helpers.COLUMNS).

- Sources run AT THE SAME TIME ("parallel_sites" in config.json, default 4).
- Every run MERGES into <Source>.xlsx: new publications are added with First Seen = today,
  publications found again get Last Seen = today. Nothing is deleted.
- Publications already collected are skipped, and sources that list the newest first stop
  after 2 pages of publications we already have.
- The first run of each source starts from the file(s) its old script wrote (see LEGACY below).
- Every run writes to logs/scraper_log.txt: started / N found, N new / finished or FAILED.

Run all:          python main.py
Run some:         python main.py Who Hrw
Ctrl+C stops and still saves what each running source collected.
"""

import builtins
import importlib
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import PatternFill

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
from helpers import COLUMNS, LinkSet, join_values, link_key  # noqa: E402

DEFAULT_PARALLEL = 4
# the files the old one-off scripts wrote; each source's first run starts from them
#   source: [(file, sheet, organization, {new column: old column ("a|b" = first one filled)}, series column or "=fixed")]
LEGACY = {
    "Amel": [("amel_publications.csv", None, "Amel Association", {"Title": "title", "Link": "url", "Date": "datetime|date",
              "Document Type": "category"}, "=Publications")],
    "Arabbarometer": [("arabbarometer_publications.xlsx", 0, "Arab Barometer", {"Title": "title", "Link": "link", "Date": "date",
                       "Document Type": "categories", "Description": "description"}, "post_type")],
    "Caritas": [("caritas_articles.csv", None, "Caritas", {"Title": "title", "Link": "url", "Date": "date", "Document Type": "categories",
                 "Country / Region": "region", "Description": "excerpt"}, "=Articles and Stories")],
    "Emphnet": [("emphnet_publications.xlsx", 0, "EMPHNET", {"Title": "title", "Link": "link", "Date": "publication_date",
                 "Document Type": "category", "Authors": "authors", "Description": "full_abstract|short_abstract"}, "=Research"),
                ("emphanet_reports.xlsx", 0, "EMPHNET", {"Title": "title", "Link": "pdf_link", "PDF Link": "pdf_link",
                 "Date": "publication_date", "Description": "description"}, "=Annual Reports")],
    "Hrw": [("hrw_publications.xlsx", 0, "Human Rights Watch", {"Title": "title", "Link": "link", "Date": "date",
             "Description": "description"}, "=Health")],
    "Iom": [("iom_publications.xlsx", 0, "IOM", {"Title": "title", "Link": "link", "Date": "year_of_publication",
             "Description": "abstract|snippet", "Country / Region": "country|region", "PDF Link": "pdf_link"}, "=Migration Health")],
    "Oecd": [("OECD_Health_Publications.xlsx", 0, "OECD", {"Title": "title", "Link": "publication_link", "Date": "publication_date",
              "Description": "snippet"}, "topic")],
    "Reliefweb": [("reliefweb_publications.xlsx", 0, "ReliefWeb", {"Title": "title", "Link": "url", "Date": "date", "Document Type": "type",
                   "Authors": "source", "Country / Region": "country"}, "=Updates")],
    "Rescue": [("rescue_publications.xlsx", 0, "IRC", {"Title": "title", "Link": "link", "Date": "date", "Document Type": "report_type",
                "Description": "abstract|short_summary", "PDF Link": "pdf_link"}, "=Reports")],
    "Savethechildren": [("save_the_children_health_library.csv", None, "Save the Children", {"Title": "title", "Link": "link",
                         "Date": "year"}, "category")],
    "Undp": [("UNDP_Health_Publications.xlsx", 0, "UNDP", {"Title": "title", "Link": "publication_link", "Date": "date",
              "Description": "abstract"}, "=Health Publications")],
    "Unescwa": [("unescwa_publications.xlsx", 0, "UN ESCWA", {"Title": "title", "Link": "pub_url", "Date": "date", "Document Type": "type",
                 "Country / Region": "country", "Description": "cluster", "PDF Link": "pdf_url"}, "=Publications")],
    "Wef": [("weforum_publications.xlsx", 0, "WEF", {"Title": "title", "Link": "link", "Description": "abstract"}, "=Publications")],
    "Worldbank": [("worldbank_health.xlsx", 0, "World Bank", {"Title": "title", "Link": "link", "Date": "date", "Authors": "authors",
                   "Description": "full_abstract|short_abstract"}, "=Open Knowledge Repository - Health")],
}
LEGACY_DATE = "2026-06-29"      # the day those files were made: "First Seen" of everything in them
LOG_FILE = os.path.join(BASE_DIR, "logs", "scraper_log.txt")

_print_lock, _log_lock = threading.Lock(), threading.Lock()
_original_print = builtins.print


def _prefixed_print(*args, **kwargs):
    name = threading.current_thread().name.split("_")[0]
    text = " ".join(str(a) for a in args)
    if name != "MainThread" and not text.lstrip().startswith("["):
        text = f"[{name}] {text.lstrip()}"
    with _print_lock:
        _original_print(text, **{k: v for k, v in kwargs.items() if k in ("end", "flush")})


def log_line(site, text):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with _log_lock, open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} | {site:14} | {text}\n")


def load_config():
    with open(os.path.join(BASE_DIR, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def _today():
    return datetime.now().strftime("%Y-%m-%d")


def _clean(v):
    if v is None or (isinstance(v, float) and v != v):
        return ""
    return str(v).strip()


def excel_safe(v):
    return ILLEGAL_CHARACTERS_RE.sub("", v)[:32000] if isinstance(v, str) else v


def key_of(r):
    return link_key(_clean(r.get('Link')))


# ---------------------------------------------------------------- the source files
def legacy_rows(name):
    """Rows of the old output file(s) of this source (only used when <name>.xlsx does not exist yet)."""
    out = []
    for fname, sheet, org, cols, series in LEGACY.get(name, []):
        path = os.path.join(BASE_DIR, fname)
        if not os.path.exists(path):
            continue
        try:
            df = (pd.read_csv(path, dtype=str) if fname.endswith(".csv") else pd.read_excel(path, sheet_name=sheet, dtype=str)).fillna("")
        except Exception as e:
            print(f"   could not read the old file {fname}: {e}")
            continue
        n = 0
        for r in df.to_dict("records"):
            new = {c: "" for c in COLUMNS}
            for c, old in cols.items():
                v = next((_clean(r.get(k)) for k in old.split("|") if _clean(r.get(k)) and _clean(r.get(k)).lower() != "nan"), "")
                v = re.sub(r"^(\d{4})\.0$", r"\1", v)                      # 2023.0 -> 2023
                new[c] = v if c in ("PDF Link", "Link") else re.sub(r"\s+", " ", v)
            if not new["Link"] or new["Link"].lower() == "nan":
                continue
            new["Organization"] = org
            new["Series"] = series[1:] if series.startswith("=") else (_clean(r.get(series)) or "Other")
            m = re.search(r"\b(19|20)\d{2}\b", new["Date"])
            new["Year"] = m.group(0) if m else ""
            new["First Seen"] = new["Last Seen"] = LEGACY_DATE
            out.append(new)
            n += 1
        print(f"   {name}: starting from the old file {fname} ({n} rows)")
    return out


def load_existing(name, output_dir):
    path = os.path.join(output_dir, f"{name}.xlsx")
    if os.path.exists(path):
        df = pd.read_excel(path, dtype=str).fillna("")
        recs = [{k: _clean(v) for k, v in r.items()} for r in df.to_dict("records")]
    else:
        recs = legacy_rows(name)
    rows = {}
    for r in recs:
        if not _clean(r.get("Link")):
            continue
        k = key_of(r)
        if k in rows:                   # the same publication twice (http and https): keep one row
            one = rows[k]
            seen = [d for d in (one.get("First Seen"), r.get("First Seen")) if d]
            last = [d for d in (one.get("Last Seen"), r.get("Last Seen")) if d]
            one["Country / Region"] = join_values(one.get("Country / Region"), r.get("Country / Region"))
            for c, v in r.items():
                if v and not one.get(c):
                    one[c] = v
            one["First Seen"], one["Last Seen"] = min(seen, default=""), max(last, default="")
        else:
            rows[k] = r
    return rows


def write_excel(df, path):
    """Write one source's sheet; the rows a person has to check ("Decision" = CHECK, see review.py) in yellow."""
    df = df.apply(lambda col: col.map(excel_safe))
    folder, name = os.path.split(path)
    tmp = os.path.join(folder, f"~tmp_{name}")
    with pd.ExcelWriter(tmp, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)
        if "Decision" in df.columns:
            sheet = next(iter(writer.sheets.values()))
            yellow = PatternFill("solid", start_color="FFFF00")
            for n, decision in enumerate(df["Decision"], start=2):
                if str(decision).strip().upper() == "CHECK":
                    for cell in sheet[n]:
                        cell.fill = yellow
    try:
        os.replace(tmp, path)
    except PermissionError:
        path = os.path.join(folder, f"{name[:-5]}_UNSAVED_{datetime.now():%Y-%m-%d_%H-%M}.xlsx")
        os.replace(tmp, path)
        print(f"   !! {name} is open in Excel - saved to {os.path.basename(path)} instead")
    return path


def known_urls(name, output_dir):
    return LinkSet(r["Link"] for r in load_existing(name, output_dir).values())


def save_merged(items, name, output_dir):
    """Merge this run's publications into <name>.xlsx. Returns (path, new_count)."""
    rows = load_existing(name, output_dir)
    today, new = _today(), 0
    for it in items or []:
        it = {k: _clean(v) for k, v in it.items()}
        if not it.get("Link"):
            continue
        k = key_of(it)
        if k in rows:
            rows[k]["Last Seen"] = today
            for c, v in it.items():
                if c == "Country / Region":
                    rows[k][c] = join_values(rows[k].get(c), v)
                elif v and not rows[k].get(c):
                    rows[k][c] = v
        else:
            it["First Seen"], it["Last Seen"] = today, today
            rows[k] = it
            new += 1
    if not rows:
        return "", 0
    order = ["First Seen", "Last Seen"] + COLUMNS
    df = pd.DataFrame(list(rows.values()))
    df = df.reindex(columns=order + [c for c in df.columns if c not in order]).fillna("")
    df = df.sort_values(["Year", "Date", "First Seen"], ascending=False, kind="stable")
    os.makedirs(output_dir, exist_ok=True)
    path = write_excel(df, os.path.join(output_dir, f"{name}.xlsx"))
    return path, new


# ---------------------------------------------------------------- running
def make_scraper(name, config):
    cls = getattr(importlib.import_module(name), name)
    params = dict(config.get("params", {}).get(name, {}))
    min_year = params.pop("min_year", config.get("min_year", 2020))      # a source can have its own
    scraper = cls(**params)
    scraper.min_year = int(min_year)
    scraper.headless = bool(config.get("headless", False))
    return scraper


def output_dir_of(config):
    d = config.get("output_dir") or "."
    return d if os.path.isabs(d) else os.path.join(BASE_DIR, d)


def run_single(name):
    """Used when a source file is run on its own:  python Hrw.py"""
    config = load_config()
    out = output_dir_of(config)
    s = make_scraper(name, config)
    s.known_urls = known_urls(name, out)
    log_line(name, "started (single run)")
    items = s.run() or []
    path, new = save_merged(items, name, out)
    log_line(name, f"{len(items)} found, {new} new links collected")
    log_line(name, f"finished -> {os.path.basename(path) or 'nothing saved'}")
    print(f"{name}: {len(items)} found, {new} new -> {path or 'nothing saved'}")


def main():
    builtins.print = _prefixed_print
    config = load_config()
    out = output_dir_of(config)
    parallel = int(config.get("parallel_sites", DEFAULT_PARALLEL))
    names = sys.argv[1:] or config.get("operational", [])
    print(f"Running {len(names)} sources, {parallel} at a time (publications from {config.get('min_year', 2020)} on)...\n")
    log_line("RUN", f"run started - {len(names)} sources, {parallel} at a time")
    scrapers, started, summary = {}, {}, {}

    def work(name):
        threading.current_thread().name = name
        started[name] = time.time()
        log_line(name, "started")
        s = make_scraper(name, config)
        s.known_urls = known_urls(name, out)
        if s.known_urls:
            print(f"{len(s.known_urls)} publications already in {name}.xlsx")
        scrapers[name] = s
        items = s.run() or []
        path, new = save_merged(items, name, out) if items else ("", 0)
        log_line(name, f"{len(items)} found, {new} new links collected")
        return items, path, new

    ex = ThreadPoolExecutor(max_workers=parallel)
    futures = {ex.submit(work, n): n for n in names}
    try:
        for fut in as_completed(futures):
            name = futures[fut]
            mins = round((time.time() - started.get(name, time.time())) / 60, 1)
            try:
                items, path, new = fut.result()
                summary[name] = (len(items), new, mins, os.path.basename(path) or "-")
                log_line(name, f"scraper finished in {mins} min -> {os.path.basename(path) or 'nothing saved'}")
                print(f"=== {name} done: {len(items)} found, {new} new, in {mins} min")
            except Exception as e:
                msg = str(e).splitlines()[0][:200] if str(e) else type(e).__name__
                summary[name] = (0, 0, mins, f"FAILED: {msg}")
                log_line(name, f"scraper FAILED after {mins} min: {msg}")
                print(f"!! {name} failed: {msg}")
    except KeyboardInterrupt:
        print("\nStopped by you - saving what the running sources have collected so far...")
        for name, s in scrapers.items():
            if name in summary:
                continue
            items = list(getattr(s, "jobs", []) or [])
            if items:
                _, new = save_merged(items, name, out)
                log_line(name, f"stopped by user - {new} new links collected (partial save)")
            d = getattr(s, "driver", None)
            if d is not None:
                try:
                    d.quit()
                except Exception:
                    pass
        builtins.print = _original_print
        os._exit(1)

    ex.shutdown(wait=True)
    builtins.print = _original_print
    print("\n" + "=" * 70)
    print(f"{'Source':16}{'Found':>8}{'New':>8}{'Min':>7}   File")
    print("-" * 70)
    tf = tn = 0
    for n in names:
        f, nw, m, p = summary.get(n, (0, 0, 0, "not run"))
        tf, tn = tf + f, tn + nw
        print(f"{n:16}{f:>8}{nw:>8}{m:>7}   {p}")
    print("-" * 70)
    print(f"{'TOTAL':16}{tf:>8}{tn:>8}")
    log_line("RUN", f"run finished - {tf} found, {tn} new links collected")


if __name__ == "__main__":
    main()
