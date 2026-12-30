"""
ReliefWeb - latest updates (reports, situation reports, infographics, ...)  https://reliefweb.int/updates

Read page by page (?page=N), newest first, with country, source and type. Later runs stop after 2
pages of known updates. reliefweb.int answers plain requests with a bot check, so the pages are
read through Chrome. The first run (no earlier file) is capped by max_pages in config.json.
"""

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import PagedList

BASE = "https://reliefweb.int"


class Reliefweb(PagedList):
    ORG = "ReliefWeb"
    LISTS = [("Updates", BASE + "/updates?page={page}")]
    NEED = "article.rw-river-article"
    DELAY = 1.0

    def __init__(self, max_pages=300):
        super().__init__(max_pages)

    def parse(self, html):
        out = []
        for a in BeautifulSoup(html, "html.parser").select("article.rw-river-article"):
            t = a.select_one("h3.rw-river-article__title a[href]")
            if not t:
                continue

            def txt(sel):
                el = a.select_one(sel)
                return el.get_text(" ", strip=True) if el else ""
            d = a.select_one("dd.rw-entity-meta__tag-value--published time")
            out.append({"title": t.get_text(" ", strip=True), "link": urljoin(BASE, t["href"]),
                        "date": d.get("datetime", "") if d else "", "country": txt("p.rw-entity-country-slug a"),
                        "authors": txt("dd.rw-entity-meta__tag-value--source a"), "type": txt("dd.rw-entity-meta__tag-value--format")})
        return out


if __name__ == "__main__":
    from main import run_single
    run_single("Reliefweb")
