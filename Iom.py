"""
IOM - publications on migration health  https://publications.iom.int/search?f[0]=topic:2612

Read page by page (&page=N). publications.iom.int refuses plain requests, so the pages are read
through Chrome. New publications are opened once for abstract, year, region, country and PDF link.
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import Fetcher, PagedList

BASE = "https://publications.iom.int"


class Iom(PagedList):
    ORG = "IOM"
    LISTS = [("Migration Health", BASE + "/search?f%5B0%5D=topic%3A2612&page={page}")]
    NEED = "div.search-item"
    STOP_AT_KNOWN = False

    def __init__(self, max_pages=30):
        super().__init__(max_pages)

    def parse(self, html):
        out = []
        for it in BeautifulSoup(html, "html.parser").select("div.search-item"):
            a, h = it.select_one("div.search-title a[href]"), it.select_one("div.search-title h2")
            if not a:
                continue
            det = it.select_one("div.search-details")
            out.append({"title": (h or a).get_text(" ", strip=True), "link": urljoin(BASE, a["href"]),
                        "desc": det.get_text(" ", strip=True).replace("Read More", "").strip() if det else ""})
        return out

    @staticmethod
    def field(soup, label):
        for f in soup.select("#details .field"):
            lab = f.select_one(".field__label")
            if lab and label.lower() in lab.get_text(strip=True).lower():
                return " | ".join(i.get_text(" ", strip=True) for i in f.select(".field__item") if i.get_text(strip=True))
        return ""

    def run(self):
        super().run()
        known = getattr(self, "known_urls", set()) or set()
        new = [r for r in self.jobs if r["Link"] not in known]
        if not new:
            return self.jobs
        print(f"  [Iom] opening {len(new)} new publications for their details")
        web = Fetcher(self, delay=1.0)
        web.use_browser = True
        try:
            for r in new:
                try:
                    soup = BeautifulSoup(web.get(r["Link"], need="#details"), "html.parser")
                except Exception as e:
                    print(f"  [Iom] could not open {r['Link']}: {str(e)[:100]}")
                    continue
                body = soup.select_one("div.group-right div.field--name-body") or soup.select_one("div.field--name-body")
                year = self.field(soup, "Year of Publication")
                if body:
                    r["Description"] = body.get_text(" ", strip=True)[:4000]
                if year:
                    r["Date"], r["Year"] = year, (re.search(r"(19|20)\d{2}", year) or [""])[0]
                r["Country / Region"] = " | ".join(x for x in (self.field(soup, "Region"), self.field(soup, "Country")) if x)
                pdf = soup.select_one("a[href$='.pdf']")
                if pdf:
                    r["PDF Link"] = urljoin(BASE, pdf["href"])
        except KeyboardInterrupt:
            print("[Iom] stopped by user")
        finally:
            web.close()
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Iom")
