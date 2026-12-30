"""
World Bank - Open Knowledge Repository, subject HEALTH  (no browser)
https://openknowledge.worldbank.org/browse/subject?value=HEALTH

Reads the repository's public search API, newest first, 100 at a time: title, date, authors,
document type, country / region and abstract. Stops at publications older than min_year or
after 2 pages of publications already collected.
"""

import time

import requests

from helpers import HEADERS, check_block_response, reached_known, recent, row, year_of

BASE = "https://openknowledge.worldbank.org"
API = BASE + "/server/api/discover/search/objects"
PAGE = BASE + "/browse/subject?value=HEALTH"


def _meta(md, key, sep="; "):
    return sep.join(dict.fromkeys(x.get("value", "") for x in md.get(key, []) if x.get("value")))


class Worldbank:
    ORG = "World Bank"

    def __init__(self, max_records=30000, delay=0.5):
        self.max_records = max_records
        self.delay = delay
        self.min_year = 2015
        self.headless = False
        self.driver = None
        self.jobs = []
        self.session = requests.Session()
        self.session.headers.update({**HEADERS, "Accept": "application/json"})

    def run(self):
        print("[Worldbank] reading the Open Knowledge Repository, subject Health (newest first)")
        seen, page, refused = set(), 0, 0
        try:
            while len(self.jobs) < self.max_records:
                r = self.session.get(API, params={"sort": "dc.date.issued,DESC", "size": 100, "page": page, "f.subject": "HEALTH,equals"}, timeout=90)
                if check_block_response(r) or not r.text.lstrip().startswith("{"):
                    refused += 1
                    print(f"  [Worldbank] the API did not answer properly (status {r.status_code})")
                    if refused >= 3:
                        break
                    time.sleep(15)
                    continue
                refused = 0
                result = r.json()["_embedded"]["searchResult"]
                objs = result.get("_embedded", {}).get("objects", [])
                if not objs:
                    break
                page_rows, years = [], []
                for o in objs:
                    it = o.get("_embedded", {}).get("indexableObject", {})
                    md = it.get("metadata", {})
                    link = f"{BASE}/entities/publication/{it.get('uuid')}"
                    date = _meta(md, "dc.date.issued")
                    years.append(year_of(date))
                    if link in seen or not recent(date, self.min_year):
                        continue
                    seen.add(link)
                    country = (_meta(md, "okr.region.country") or _meta(md, "okr.region.administrative")
                               or _meta(md, "okr.region.geographical"))
                    abstract = (md.get("dc.description.abstract") or [{}])[0].get("value", "")
                    page_rows.append(row(self.ORG, "Open Knowledge Repository - Health", it.get("name", ""), link, date, PAGE,
                                         _meta(md, "dc.type"), "", _meta(md, "dc.contributor.author"), abstract, country))
                self.jobs.extend(page_rows)
                print(f"  [Worldbank] page {page + 1}/{result['page'].get('totalPages', '?')}: "
                      f"{len(page_rows)} kept (total {len(self.jobs)})")
                years = [y for y in years if y]
                if years and max(years) < self.min_year:
                    break
                if reached_known(self, page_rows):
                    break
                page += 1
                if page >= result["page"].get("totalPages", 0):
                    break
                time.sleep(self.delay)
        except KeyboardInterrupt:
            print(f"[Worldbank] stopped by user - keeping {len(self.jobs)} publications")
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Worldbank")
