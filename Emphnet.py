"""
EMPHNET (Eastern Mediterranean Public Health Network) - research papers and annual reports
https://emphnet.net/en/resources/research/   https://emphnet.net/en/resources/annual-reports/

Both lists are read page by page (?page=N). For research papers not collected before, the
journal page is opened once for the full abstract (Springer and similar).
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import Fetcher, PagedList

BASE = "https://emphnet.net"


class Emphnet(PagedList):
    ORG = "EMPHNET"
    LISTS = [("Research", BASE + "/en/resources/research/?year=&category=&page={page}"),
             ("Annual Reports", BASE + "/en/resources/annual-reports/?year=&country=&page={page}")]
    FIRST_PAGE = 1
    DELAY = 1.0

    def last_page(self, html):
        nums = [int(m.group(1)) for a in BeautifulSoup(html, "html.parser").select("div.pagination a[href]")
                for m in [re.search(r"page=(\d+)", a["href"])] if m]
        return max(nums) if nums else None

    def parse(self, html):
        soup, out = BeautifulSoup(html, "html.parser"), []
        for pub in soup.select("div.Publication_box"):
            t, btn = pub.select_one("div.brif"), pub.select_one("a.common-btn[href]")
            if not (t and btn):
                continue
            f = {}
            for li in pub.find_all("li"):
                txt = li.get_text(" ", strip=True)
                for k in ("Date of Publication:", "Category:", "Name of Journal:", "Authors:", "Abstract:"):
                    if txt.startswith(k) or k in txt[:len(k) + 3]:
                        f[k] = txt.replace(k, "", 1).strip()
            out.append({"title": t.get_text(" ", strip=True), "link": btn["href"].strip(), "date": f.get("Date of Publication:", ""),
                        "type": f.get("Category:", ""), "authors": f.get("Authors:", ""), "desc": f.get("Abstract:", ""),
                        "series": "Research"})
        for rep in soup.select("div.newsletters-item"):
            t, dl = rep.select_one("div.newsletters-item-title"), rep.select_one("a.download-btn[href]")
            if not (t and dl):
                continue
            d, body = rep.select_one("div.month"), rep.select_one("div.newsletters-item-body")
            link = urljoin(BASE, dl["href"])
            out.append({"title": t.get_text(" ", strip=True), "link": link, "pdf": link, "date": d.get_text(" ", strip=True) if d else "",
                        "type": "Annual report", "desc": body.get_text(" ", strip=True) if body else "", "series": "Annual Reports"})
        return out

    def run(self):
        super().run()
        known = getattr(self, "known_urls", set()) or set()
        new = [r for r in self.jobs if r["Link"] not in known and r["Series"] == "Research"]
        if not new:
            return self.jobs
        print(f"  [Emphnet] opening {len(new)} new papers for their abstract")
        web = Fetcher(self, delay=0.6)
        try:
            for r in new:
                try:
                    soup = BeautifulSoup(web.get(r["Link"]), "html.parser")
                except Exception as e:
                    print(f"  [Emphnet] could not open {r['Link']}: {str(e)[:100]}")
                    continue
                sec = soup.select_one('section[aria-labelledby="Abs1"] div.c-article-section__content') or soup.select_one("div.abstract, section.abstract")
                if sec:
                    r["Description"] = " ".join(p.get_text(" ", strip=True) for p in sec.find_all("p"))[:4000] or r["Description"]
        except KeyboardInterrupt:
            print("[Emphnet] stopped by user")
        finally:
            web.close()
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Emphnet")
