"""
World Economic Forum - all publications  https://www.weforum.org/publications/?page=N

Newest first; stops at publications older than min_year or after 2 pages of known ones.
weforum.org refuses plain requests, so the pages are read through Chrome.
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import PagedList

BASE = "https://www.weforum.org"
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATE = re.compile(rf"\d{{1,2}}\s+{MONTH}\s+\d{{4}}|{MONTH}\s+\d{{1,2}},\s+\d{{4}}")       # 30 Nov 2026, Nov 30, 2026


class Wef(PagedList):
    ORG = "WEF"
    LISTS = [("Publications", BASE + "/publications/?page={page}")]
    NEED = "article a[href*='/publications/']"
    FIRST_PAGE = 1
    DELAY = 2.0

    def parse(self, html):
        out = []
        for art in BeautifulSoup(html, "html.parser").select("article"):
            links = [a for a in art.select("a[href*='/publications/']")
                     if "/series/" not in a["href"] and a.get_text(strip=True)]
            if not links:
                continue
            a = max(links, key=lambda x: len(x.get_text(strip=True)))
            t = art.select_one("time")
            date = t.get_text(" ", strip=True) if t else ""
            if not date:
                m = DATE.search(art.get_text(" "))
                date = m.group(0) if m else ""
            kind = art.select_one("div.wef-0 a, a[href*='/publications/series/']")
            pdf = art.select_one("a[href*='.pdf']")
            named = art.select_one(".content-card-xo__title-text")          # else the longest link text
            out.append({"title": (named or a).get_text(" ", strip=True), "link": urljoin(BASE, a["href"]), "date": date,
                        "type": kind.get_text(" ", strip=True) if kind else "", "pdf": pdf["href"] if pdf else ""})
        # every page repeats a row of featured reports without a date; they are in the dated list as well
        return [o for o in out if o["date"]] or out


if __name__ == "__main__":
    from main import run_single
    run_single("Wef")
