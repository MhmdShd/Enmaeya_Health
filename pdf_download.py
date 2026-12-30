"""
Downloads the PDF of each publication that passed the filter (Decision = KEEP, see review.py) into one zip
file per week:  zips/health_pdfs_2026-W53.zip, with one folder per source.

- Only publications without a "PDF File" are downloaded, so nothing is downloaded twice.
- Fills these columns in <Source>.xlsx:
      PDF File        the zip file and the place in it
      PDF Note        why there is no PDF ("No PDF: ..." is final, "Not downloaded yet: ..." is tried again)
      PDF Checksum    recognises the same file when another publication has it too
      PDF Link        only when it was empty: the link that was found on the publication's page
- Clean-up rules of review_criteria.md: the same file is stored once, and files without readable text (scanned
  pictures) go to the folder to_delete in the zip.
- To download a PDF again, clear its "PDF File" and "PDF Note" cells.

New KEEP publications:   python pdf_download.py
Only some sources:       python pdf_download.py Who Hrw
Try it on a few:         python pdf_download.py Who --limit 5
"""

import argparse
import base64
import hashlib
import os
import re
import time
import zipfile
from collections import Counter
from datetime import date
from types import SimpleNamespace
from urllib.parse import unquote, urljoin, urlsplit

import pandas as pd
import pypdfium2
from bs4 import BeautifulSoup

from helpers import Fetcher, polite_sleep
from main import BASE_DIR, load_config, log_line, output_dir_of, write_excel
from review import DECISION

PDF_FILE, PDF_NOTE, CHECKSUM = "PDF File", "PDF Note", "PDF Checksum"
NO_PDF, NOT_YET = "No PDF: ", "Not downloaded yet: "
MAX_FAILED_IN_A_ROW = 5             # the site refuses us: go on with the next source
MAX_ZIP_BYTES = 1_900_000_000       # GitHub takes files up to 2 GB; a bigger week gets a second zip
MIN_LETTERS_PER_PAGE = 50           # fewer than this on average: scanned pictures, no readable text

# where each site puts the download link (from the scripts in pdf_downloaders/); any other PDF on the
# publisher's own site is the second choice
DOWNLOAD_LINKS = {
    "Arabbarometer": "div.download-wrapper a[href*='.pdf']",
    "Hrw": "div.multi-header-bar__downloads a[href*='.pdf']",
    "Oecd": "div.cmp-content-language-picker__download a[href*='.pdf']",
    "Reliefweb": "section.rw-attachment a[href*='.pdf']",
    "Savethechildren": "a[href*='/pdf/']",
    "Undp": "a.download[href*='.pdf']",
}
DRAWN_BY_JAVASCRIPT = {"Oecd", "Undp"}      # their link only appears in a browser

# a page can have several files: these are not the report itself, unless the title says so too
SIDE_FILE = re.compile(r"summary|fact ?sheet|infographic|poster|annex|appendix|appendices|press release|slides", re.I)
OTHER_LANGUAGE = re.compile(r"french|spanish|russian|chinese|portuguese|fran[cç]ais|espa[nñ]ol|"
                            r"(?<![a-z])(?:fr|fre|es|sp|spa|ru|rus|zh|cn|pt|por)(?![a-z])", re.I)


class NoPdf(Exception):
    """There is no PDF for this publication: trying again does not help."""


# ------------------------------------------------------------------ finding the PDF
def file_name(url):
    return unquote(urlsplit(url).path).rsplit("/", 1)[-1]


def best_first(links, title):
    """[(label, url)] -> urls: the full report in English or Arabic before summaries, annexes and
    translations; otherwise the publisher's own order."""
    def rank(link):
        text = f"{link[0]} {file_name(link[1])}".replace("_", " ")
        side = {m.lower() for m in SIDE_FILE.findall(text)} - {m.lower() for m in SIDE_FILE.findall(title)}
        return bool(OTHER_LANGUAGE.search(text)), len(side)
    return list(dict.fromkeys(url for _, url in sorted(links, key=rank)))


def links_on_page(html, page_url, source, title):
    soup = BeautifulSoup(html, "html.parser")

    def collect(selector):
        return [(a.get_text(" ", strip=True), urljoin(page_url, a["href"].strip())) for a in soup.select(selector)]
    links = collect(DOWNLOAD_LINKS[source]) if source in DOWNLOAD_LINKS else []
    if not links:           # the PDFs on other sites are the page's references
        site = ".".join(urlsplit(page_url).netloc.split(".")[-2:])
        links = [x for x in collect("a[href*='.pdf']") if urlsplit(x[1]).netloc.endswith(site)]
        if not links:       # a "Download" button without a link: the address is in the page's data (WEF)
            links = [("", u) for u in re.findall(r'"pdfUrl"\s*:\s*"(https?:[^"]+?\.pdf)"', html.replace("\\u002F", "/"))]
    return best_first(links, title)


def world_bank_links(fetcher, page_url, title):
    """The page is built by JavaScript; the repository's API lists the files."""
    item = page_url.rstrip("/").rsplit("/", 1)[-1]
    r = fetcher.session.get(f"https://openknowledge.worldbank.org/server/api/core/items/{item}/bundles",
                            params={"embed": "bitstreams"}, headers={"Accept": "application/json"}, timeout=60)
    r.raise_for_status()
    links = []
    for bundle in r.json().get("_embedded", {}).get("bundles", []):
        if bundle.get("name") == "ORIGINAL":
            files = bundle["_embedded"]["bitstreams"].get("_embedded", {}).get("bitstreams", [])
            links += [(f["name"], f["_links"]["content"]["href"]) for f in files if f["name"].lower().endswith(".pdf")]
    return best_first(links, title)


def find_pdfs(fetcher, source, r):
    """The addresses to try, best first."""
    for link in (r["PDF Link"], r["Link"]):
        if link.startswith("http") and (link == r["PDF Link"] or file_name(link).lower().endswith(".pdf")):
            return [link]
    if source == "Worldbank":
        urls = world_bank_links(fetcher, r["Link"], r["Title"])
    else:
        html = fetcher.get(r["Link"], need=DOWNLOAD_LINKS[source] if source in DRAWN_BY_JAVASCRIPT else None)
        if not html:
            raise RuntimeError("the site refused the visit")
        urls = links_on_page(html, fetcher.url or r["Link"], source, r["Title"])
    if not urls:
        raise NoPdf("none on the publication's page")
    return urls


# ------------------------------------------------------------------ downloading and checking it
def is_pdf(data):
    return b"%PDF-" in data[:1024]


def download_in_browser(fetcher, url, page_url):
    """For sites that only let a real browser in: a page of the same site fetches the file."""
    here, there = urlsplit(page_url), urlsplit(url)
    fetcher.use_browser = True
    fetcher.get(page_url if here.netloc == there.netloc else f"{there.scheme}://{there.netloc}/")
    driver = fetcher.scraper.driver
    driver.set_script_timeout(180)
    answer = driver.execute_async_script("""
        const done = arguments[arguments.length - 1];
        fetch(arguments[0], {credentials: 'include'}).then(r => r.blob()).then(b => {
            const reader = new FileReader();
            reader.onload = () => done(reader.result);
            reader.readAsDataURL(b);
        }).catch(e => done('failed: ' + e));""", url)
    return base64.b64decode(answer.partition(",")[2]) if answer.startswith("data:") else b""


def download(fetcher, urls, page_url):
    """Returns (url, bytes) of the first link that works."""
    missing = 0
    for url in urls:
        r = fetcher.session.get(url, timeout=120)
        if r.status_code in (404, 410):
            missing += 1
            continue
        data = r.content
        if not is_pdf(data) and (r.ok or r.status_code in (403, 429, 503)):
            data = download_in_browser(fetcher, url, page_url)
        if is_pdf(data):
            return url, data
    if missing == len(urls):
        raise NoPdf("the link does not work (page not found)")
    raise RuntimeError("the site did not give the file")


def readable(data):
    """False for scanned pictures."""
    try:
        doc = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as e:
        raise NoPdf(f"the file cannot be opened ({e})")
    try:
        enough, letters = MIN_LETTERS_PER_PAGE * len(doc), 0
        for page in doc:
            letters += sum(c.isalpha() for c in page.get_textpage().get_text_bounded())
            if letters >= enough:
                return True
        return False
    finally:
        doc.close()


# ------------------------------------------------------------------ the week's zip
def add_to_zip(folder, inside, data):
    """Add one file to this week's zip; returns the zip's name. The zip is closed after every file, so it is
    complete whenever the program stops."""
    year, week, _ = date.today().isocalendar()
    part = 1
    while True:
        name = f"health_pdfs_{year}-W{week:02}" + (f"_part{part}" if part > 1 else "") + ".zip"
        path = os.path.join(folder, name)
        if not os.path.exists(path) or os.path.getsize(path) + len(data) < MAX_ZIP_BYTES:
            break
        part += 1
    with zipfile.ZipFile(path, "a", zipfile.ZIP_STORED) as z:       # PDFs are compressed already
        if inside not in z.namelist():
            z.writestr(inside, data)
    return name


def known_files(folder, names):
    """{checksum: PDF File} of everything downloaded before."""
    seen = {}
    for name in names:
        path = os.path.join(folder, f"{name}.xlsx")
        if os.path.exists(path):
            df = pd.read_excel(path, dtype=str).fillna("")
            if CHECKSUM in df.columns:
                seen.update((c, f) for c, f in zip(df[CHECKSUM], df[PDF_FILE]) if c and f)
    return seen


def download_source(source, path, zips, headless, seen, deadline, limit):
    """Returns the counts per outcome."""
    df = pd.read_excel(path, dtype=str).fillna("")
    counts, failed = Counter(), 0
    if DECISION not in df.columns:
        return counts
    for c in (PDF_FILE, PDF_NOTE, CHECKSUM):
        if c not in df.columns:
            df[c] = ""
    todo = df[(df[DECISION].str.strip().str.upper() == "KEEP") & (df[PDF_FILE] == "") & ~df[PDF_NOTE].str.startswith(NO_PDF)]
    todo = todo.sort_values(PDF_NOTE, kind="stable")        # the ones that failed last time come last
    if limit is not None:
        todo = todo.head(limit)
    if todo.empty:
        return counts
    print(f"{source}: {len(todo)} PDFs to download")

    fetcher = Fetcher(SimpleNamespace(driver=None, headless=headless), delay=0.5)
    try:
        for i, r in todo.to_dict("index").items():
            if failed >= MAX_FAILED_IN_A_ROW or time.time() > deadline:
                counts["left for the next run"] = len(todo) - sum(counts.values())
                break
            try:
                url, data = download(fetcher, find_pdfs(fetcher, source, r), r["Link"])
                checksum, note = hashlib.sha256(data).hexdigest(), ""
                if checksum in seen:
                    note = "Clean-up: another publication has the same file"
                    counts["the same file"] += 1
                else:
                    title = re.sub(r'[\\/*?:"<>|\s]+', " ", r["Title"]).strip(" .")[:90].strip(" .") or "untitled"
                    inside = f"{source}/{title}_{checksum[:6]}.pdf"
                    if readable(data):
                        counts["saved"] += 1
                    else:
                        inside, note = f"to_delete/{inside}", "Clean-up: the file has no readable text"
                        counts["without readable text"] += 1
                    seen[checksum] = f"{add_to_zip(zips, inside, data)}/{inside}"
                df.loc[i, [PDF_FILE, PDF_NOTE, CHECKSUM]] = [seen[checksum], note, checksum]
                if not r["PDF Link"]:
                    df.loc[i, "PDF Link"] = url
                failed = 0
            except NoPdf as e:
                failed = 0
                df.loc[i, PDF_NOTE] = f"{NO_PDF}{e}"
                counts["without a PDF"] += 1
            except Exception as e:
                failed += 1
                msg = (str(e).splitlines() or [type(e).__name__])[0][:200]
                df.loc[i, PDF_NOTE] = f"{NOT_YET}{msg}"
                counts["not downloaded"] += 1
                print(f"!! {source}: no download of {r['Title'][:60]!r}: {msg}")
            polite_sleep(0)
    finally:                    # also after an error or Ctrl+C
        fetcher.close()
        write_excel(df, path)
    text = f"PDF download of {len(todo)}: " + ", ".join(f"{n} {what}" for what, n in counts.most_common())
    log_line(source, text)
    print(f"{source}: {text}")
    return counts


def main():
    config = load_config()
    settings = config["pdf_download"]
    p = argparse.ArgumentParser(description="Download the PDFs of the KEEP publications into this week's zip file")
    p.add_argument("sources", nargs="*", help="default: all in config.json")
    p.add_argument("--limit", type=int, help="at most this many publications per source")
    args = p.parse_args()

    folder = output_dir_of(config)
    zips = os.path.join(BASE_DIR, settings["folder"])       # a full path in config.json works too
    os.makedirs(zips, exist_ok=True)
    seen = known_files(folder, config["operational"])
    deadline = time.time() + 60 * float(settings["max_minutes"])
    total = Counter()
    for name in args.sources or config["operational"]:
        path = os.path.join(folder, f"{name}.xlsx")
        if os.path.exists(path):
            total += download_source(name, path, zips, bool(config.get("headless", False)), seen, deadline, args.limit)
    text = ", ".join(f"{n} {what}" for what, n in total.most_common()) or "nothing new"
    log_line("PDFs", f"download finished - {text}")
    print(f"\nPDFs: {text}")


if __name__ == "__main__":
    main()
