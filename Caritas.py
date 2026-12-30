"""
Caritas Internationalis - articles and stories  https://www.caritas.org/articles-and-stories/

Read page by page (/N/), newest first: title, date, categories, region and excerpt.
"""

import re

from bs4 import BeautifulSoup

from helpers import PagedList

BASE = "https://www.caritas.org/articles-and-stories/"


class Caritas(PagedList):
    ORG = "Caritas"
    LISTS = [("Articles and Stories", BASE + "{page}/")]
    NEED = '[data-widget_type="theme-post-title.default"]'
    FIRST_PAGE = 1

    def page_url(self, url, page):
        return BASE if page == 1 else url.format(page=page)

    def last_page(self, html):
        nums = [int(m.group()) for el in BeautifulSoup(html, "html.parser").select("a.page-numbers, span.page-numbers")
                for m in [re.search(r"\d+", el.get_text(strip=True))] if m]
        return max(nums) if nums else None

    def parse(self, html):
        soup = BeautifulSoup(html, "html.parser")
        out, cur = [], None
        nodes = soup.select('[data-widget_type="theme-post-title.default"], [data-widget_type="theme-post-excerpt.default"], '
                            'li[itemprop="datePublished"], li[itemprop="about"], [data-widget_type="shortcode.default"]')
        for n in nodes:
            wt = n.get("data-widget_type")
            if wt == "theme-post-title.default":
                if cur:
                    out.append(cur)
                a = n.find("a")
                cur = {"title": a.get_text(strip=True) if a else "", "link": a.get("href", "") if a else "",
                       "date": "", "type": [], "desc": "", "country": ""}
            elif not cur:
                continue
            elif wt == "theme-post-excerpt.default":
                p = n.find("p")
                cur["desc"] = p.get_text(" ", strip=True) if p else ""
            elif n.name == "li" and n.get("itemprop") == "datePublished":
                t = n.find("time")
                cur["date"] = t.get_text(strip=True) if t else ""
            elif n.name == "li" and n.get("itemprop") == "about":
                cur["type"] += [a.get_text(strip=True) for a in n.find_all("a") if "/category/" in a.get("href", "")]
            elif wt == "shortcode.default":
                a = n.select_one("a.caritas-region-label")
                if a:
                    cur["country"] = a.get_text(strip=True)
        if cur:
            out.append(cur)
        for o in out:
            o["type"] = ", ".join(dict.fromkeys(o["type"]))
            d = re.match(r"(\d{2})/(\d{2})/(\d{4})", o["date"])
            if d:
                o["date"] = f"{d.group(3)}-{d.group(2)}-{d.group(1)}"
        return out


if __name__ == "__main__":
    from main import run_single
    run_single("Caritas")
