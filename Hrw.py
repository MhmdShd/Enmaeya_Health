"""
Human Rights Watch - publications on health  https://www.hrw.org/publications?topic[]=9689

Read page by page (?page=N), newest first. hrw.org often refuses plain requests; the pages are then
read through Chrome.
"""

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import PagedList

BASE = "https://www.hrw.org"


class Hrw(PagedList):
    ORG = "Human Rights Watch"
    LISTS = [("Health", BASE + "/publications?created=&keyword=&topic%5B0%5D=9689&page={page}")]
    NEED = "li.media-list__item"

    def parse(self, html):
        out = []
        for it in BeautifulSoup(html, "html.parser").select("li.media-list__item"):
            a = it.select_one("h3.media-block__title a[href]")
            if not a:
                continue
            d = it.select_one("span.media-block__date")
            sub = it.select_one('[data-field="field-report-subtitle"]')
            desc = it.select_one('[data-field="field-shared-teaser"]')
            title = a.get_text(" ", strip=True) + (": " + sub.get_text(" ", strip=True) if sub else "")
            out.append({"title": title, "link": urljoin(BASE, a["href"]), "date": d.get_text(strip=True) if d else "",
                        "desc": desc.get_text(" ", strip=True) if desc else ""})
        return out


if __name__ == "__main__":
    from main import run_single
    run_single("Hrw")
