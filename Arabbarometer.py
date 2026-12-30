"""
Arab Barometer - publications on health and wellbeing  https://www.arabbarometer.org/publications/?topic=health,wellbeing

The page shows a few items per survey wave with a "View more" link for each wave; every such link
is followed once.
"""

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import Fetcher, add_row, row

BASE = "https://www.arabbarometer.org"
START = BASE + "/publications/?topic=health,wellbeing"


class Arabbarometer:
    ORG = "Arab Barometer"

    def __init__(self, max_pages=60):
        self.max_pages = max_pages
        self.min_year = 2015
        self.headless = False
        self.driver = None
        self.jobs = []

    def run(self):
        print("[Arabbarometer] reading Arab Barometer health publications")
        web, store, todo, done = Fetcher(self, delay=1.0), {}, [START], set()
        try:
            while todo and len(done) < self.max_pages:
                url = todo.pop(0)
                if url in done:
                    continue
                done.add(url)
                soup = BeautifulSoup(web.get(url), "html.parser")
                for art in soup.select("article.gridlove-post"):
                    a = art.select_one("h2.entry-title a[href]")
                    if not a:
                        continue
                    d, kind, desc = art.select_one("span.updated"), art.select_one("span.meta-posttype"), art.select_one("div.entry-content")
                    cats = ", ".join(x.get_text(strip=True) for x in art.select("div.entry-category a"))
                    add_row(store, row(self.ORG, kind.get_text(strip=True) if kind else "Publications", a.get_text(" ", strip=True),
                                       urljoin(BASE, a["href"]), d.get_text(strip=True) if d else "", START, cats, "",
                                       "", desc.get_text(" ", strip=True) if desc else ""))
                for vm in soup.select("a.view-more[href]"):
                    nxt = urljoin(BASE, vm["href"])
                    if nxt not in done:
                        todo.append(nxt)
                self.jobs = list(store.values())
            print(f"  [Arabbarometer] {len(self.jobs)} publications from {len(done)} pages")
        except KeyboardInterrupt:
            print(f"[Arabbarometer] stopped by user - keeping {len(store)} publications")
        finally:
            web.close()
        self.jobs = list(store.values())
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Arabbarometer")
