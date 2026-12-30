"""
WHO - publications  https://www.who.int/publications/i  (no browser)

The publications page is filled from WHO's own public data feed; this reads that feed directly,
newest first, 100 at a time: title, date, type, summary, PDF link and the countries each
publication is about (names taken from the page's country filter).
Stops at publications older than min_year or after 2 pages of known ones.
"""

import html as htmlmod
import json
import re
import time

import requests
from bs4 import BeautifulSoup

from helpers import HEADERS, check_block_response, reached_known, recent, row, year_of

PAGE = "https://www.who.int/publications/i"
API = ("https://www.who.int/api/hubs/publications?sf_site=15210d59-ad60-47ff-a542-7ed76645f0c7"
       "&sf_provider=OpenAccessProvider&sf_culture=en&$orderby=PublicationDateAndTime%20desc"
       "&$select=Title,ItemDefaultUrl,FormatedDate,PublicationDateAndTime,Tag,DownloadUrl,Summary,regionscountries"
       "&$top=100&$skip={skip}")


class Who:
    ORG = "WHO"

    def __init__(self, max_records=20000, delay=0.5):
        self.max_records = max_records
        self.delay = delay
        self.min_year = 2020
        self.headless = False
        self.driver = None
        self.jobs = []
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def countries(self):
        try:
            soup = BeautifulSoup(self.session.get(PAGE, timeout=60).text, "html.parser")
            el = soup.find(id="Multi-field-regionscountries")
            data = json.loads(htmlmod.unescape(el.get("data-data") or "[]")) if el else []
        except Exception:
            data = []
        names = {}

        def walk(items):
            for i in items:
                names[i.get("Id")] = i.get("Title")
                walk(i.get("items") or [])
        walk(data)
        print(f"  [Who] {len(names)} countries / areas in the filter")
        return names

    def run(self):
        print("[Who] reading WHO publications (newest first)")
        names = self.countries()
        skip, refused = 0, 0
        try:
            while skip < self.max_records:
                r = self.session.get(API.format(skip=skip), headers={"Accept": "application/json"}, timeout=60)
                if check_block_response(r) or not r.text.lstrip().startswith("{"):
                    refused += 1
                    print(f"  [Who] the feed refused the request (status {r.status_code})")
                    if refused >= 3:
                        break
                    time.sleep(15)
                    continue
                refused = 0
                items = r.json().get("value", [])
                if not items:
                    break
                page_rows, years = [], []
                for i in items:
                    date = i.get("FormatedDate") or (i.get("PublicationDateAndTime") or "")[:10]
                    years.append(year_of(date))
                    if not recent(date, self.min_year):
                        continue
                    countries = "; ".join(n for n in (names.get(g) for g in i.get("regionscountries") or []) if n)
                    summary = re.sub(r"<[^>]+>", " ", i.get("Summary") or "")
                    page_rows.append(row(self.ORG, "Publications", i.get("Title"), PAGE + "/item" + (i.get("ItemDefaultUrl") or ""),
                                         date, PAGE, i.get("Tag") or "", i.get("DownloadUrl") or "", "", summary, countries))
                self.jobs.extend(page_rows)
                print(f"  [Who] {skip + 1}-{skip + len(items)}: {len(page_rows)} kept (total {len(self.jobs)})")
                years = [y for y in years if y]
                if years and max(years) < self.min_year:
                    break
                if reached_known(self, page_rows):
                    break
                skip += len(items)
                time.sleep(self.delay)
        except KeyboardInterrupt:
            print(f"[Who] stopped by user - keeping {len(self.jobs)} publications")
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Who")
