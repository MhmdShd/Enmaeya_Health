"""
Save the Children (US) - health library  https://www.savethechildren.org/us/about-us/resource-library/health-library
(Selenium: most of the list only appears in a browser)

One page of sections; every resource link with its section and year is kept.
"""

import re
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from helpers import make_driver, row, wait_out_challenge

URL = "https://www.savethechildren.org/us/about-us/resource-library/health-library"


class Savethechildren:
    ORG = "Save the Children"

    def __init__(self):
        self.min_year = 2000
        self.headless = False
        self.driver = None
        self.jobs = []

    def run(self):
        print("[Savethechildren] reading the Save the Children health library")
        try:
            self.driver = make_driver(self.headless)
            self.driver.get(URL)
            time.sleep(8)
            if not wait_out_challenge(self.driver, max_wait=40):
                return self.jobs
            soup, seen = BeautifulSoup(self.driver.page_source, "html.parser"), set()
            for sec in soup.find_all("div", class_="text-long"):
                h3, ul = sec.find("h3"), sec.find("ul")
                if not ul:
                    continue
                for li in ul.find_all("li", recursive=False):
                    a = li.find("a", href=True)
                    if not a:
                        continue
                    link = urljoin(URL, a["href"])
                    if link in seen:
                        continue
                    seen.add(link)
                    m = re.search(r"\b(19|20)\d{2}\b", li.get_text(" ", strip=True))
                    self.jobs.append(row(self.ORG, h3.get_text(strip=True) if h3 else "Health Library", a.get_text(" ", strip=True),
                                         link, m.group(0) if m else "", URL, "", link if ".pdf" in link.lower() else ""))
            print(f"  [Savethechildren] {len(self.jobs)} resources")
        except KeyboardInterrupt:
            print(f"[Savethechildren] stopped by user - keeping {len(self.jobs)} resources")
        finally:
            if self.driver:
                try:
                    self.driver.quit()
                except Exception:
                    pass
                self.driver = None
        return self.jobs


if __name__ == "__main__":
    from main import run_single
    run_single("Savethechildren")
