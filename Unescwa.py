"""
UN ESCWA - publications  (public JSON feed, no browser)  https://www.unescwa.org/api/publications?page=N

100 publications a page, newest first, with type, country, cluster, focus area and PDF link.
"""

import time

import requests

from helpers import HEADERS, reached_known, recent, row, year_of

BASE = "https://www.unescwa.org"
API = BASE + "/api/publications?page={}"
PAGE = BASE + "/publications"


def _abs(u):
    u = (u or "").split(",")[0].split("\n")[0].strip()
    return BASE + u if u.startswith("/") else u


class Unescwa:
    ORG = "UN ESCWA"

    def __init__(self, max_pages=60, delay=0.5):
        self.max_pages = max_pages
        self.delay = delay
        self.min_year = 2015
        self.headless = False
        self.driver = None
        self.jobs = []

    def run(self):
        print("[Unescwa] reading the ESCWA publications feed (newest first)")
        s, seen = requests.Session(), set()
        s.headers.update(HEADERS)
        try:
            for page in range(self.max_pages):
                r = s.get(API.format(page), timeout=60)
                r.raise_for_status()
                items = r.json() if r.text.lstrip().startswith("[") else []
                if not items:
                    break
                page_rows, years = [], []
                for it in items:
                    link = _abs(it.get("view_node"))   # kept as the feed gives it, so links match the old file
                    date = it.get("field_date", "") or ""
                    years.append(year_of(date))
                    if not link or link in seen or not recent(date, self.min_year):
                        continue
                    seen.add(link)
                    desc = "; ".join(x for x in (it.get("field_cluster"), it.get("field_focus_area"), it.get("field_sdgs")) if x)
                    page_rows.append(row(self.ORG, "Publications", it.get("title", "").replace("&amp;", "&"), link, date, PAGE,
                                         (it.get("field_publication_type") or "").replace("&amp;", "&"), _abs(it.get("field_publication_files")),
                                         "", desc, it.get("field_country", "")))
                self.jobs.extend(page_rows)
                print(f"  [Unescwa] page {page + 1}: {len(page_rows)} kept (total {len(self.jobs)})")
                years = [y for y in years if y]
                if years and max(years) < self.min_year:
                    break
                if reached_known(self, page_rows):
                    break
                time.sleep(self.delay)
        except KeyboardInterrupt:
            print(f"[Unescwa] stopped by user - keeping {len(self.jobs)} publications")
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Unescwa")
