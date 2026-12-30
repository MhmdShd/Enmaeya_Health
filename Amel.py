"""
Amel Association - publications  https://amel.org/category/publications/

WordPress archive read page by page (/page/N/), newest first.
"""

from bs4 import BeautifulSoup

from helpers import PagedList

BASE = "https://amel.org/category/publications/"


class Amel(PagedList):
    ORG = "Amel Association"
    LISTS = [("Publications", BASE + "page/{page}/")]
    NEED = "h3.entry-title a"
    FIRST_PAGE = 1

    def page_url(self, url, page):
        return BASE if page == 1 else url.format(page=page)

    def parse(self, html):
        out = []
        for meta in BeautifulSoup(html, "html.parser").select("div.td-module-meta-info"):
            a = meta.select_one("h3.entry-title a[href]")
            if not a:
                continue
            t, cat = meta.select_one("time.entry-date"), meta.select_one("a.td-post-category")
            out.append({"title": a.get_text(" ", strip=True), "link": a["href"],
                        "date": (t.get("datetime") or t.get_text(strip=True)) if t else "",
                        "type": cat.get_text(strip=True) if cat else ""})
        return out


if __name__ == "__main__":
    from main import run_single
    run_single("Amel")
