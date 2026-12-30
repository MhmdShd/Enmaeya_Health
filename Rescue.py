"""
International Rescue Committee - reports matching "health"  https://www.rescue.org/reports?search=health

Search results are not sorted by date, so every page is read each run (about 55 pages, quick).
Reports not collected before are opened once for their summary and PDF link.
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import Fetcher, PagedList

BASE = "https://www.rescue.org"


class Rescue(PagedList):
    ORG = "IRC"
    LISTS = [("Reports", BASE + "/reports?search=health%20&page={page}")]
    NEED = "li.rpll-one-column-list__item"
    STOP_AT_KNOWN = False

    def last_page(self, html):
        a = BeautifulSoup(html, "html.parser").select_one("li.pager__item--last a[href]")
        m = re.search(r"page=(\d+)", a["href"]) if a else None
        return int(m.group(1)) if m else None

    def parse(self, html):
        out = []
        for it in BeautifulSoup(html, "html.parser").select("li.rpll-one-column-list__item"):
            t = it.select_one(".rplc-teaser-basic")
            a = t.select_one("a.rplc-teaser-basic__wrapper-link[href]") if t else None
            if not a:
                continue

            def txt(sel):
                el = t.select_one(sel)
                return el.get_text(" ", strip=True) if el else ""
            out.append({"title": txt(".rplc-teaser-basic__title"), "link": urljoin(BASE, a["href"]),
                        "date": txt(".rplc-teaser-basic__date"), "type": txt(".rplc-teaser-basic__slug"),
                        "desc": txt(".rplc-teaser-basic__summary")})
        return out

    def run(self):
        super().run()
        known = getattr(self, "known_urls", set()) or set()
        new = [r for r in self.jobs if r["Link"] not in known]
        if not new:
            return self.jobs
        print(f"  [Rescue] opening {len(new)} new reports for their summary and PDF")
        web = Fetcher(self, delay=0.8)
        try:
            for r in new:
                try:
                    soup = BeautifulSoup(web.get(r["Link"]), "html.parser")
                except Exception as e:
                    print(f"  [Rescue] could not open {r['Link']}: {e}")
                    continue
                text = " ".join(p.get_text(" ", strip=True) for p in soup.select("p.rpla-paragraph--body"))
                if text and not r["Description"]:
                    r["Description"] = text[:3000]
                pdf = soup.find("a", href=lambda x: x and ".pdf" in x.lower())
                if pdf:
                    r["PDF Link"] = urljoin(BASE, pdf["href"])
        except KeyboardInterrupt:
            print("[Rescue] stopped by user")
        finally:
            web.close()
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Rescue")
