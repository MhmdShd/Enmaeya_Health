"""
OECD - health publications in English, 9 health policy topics  (Selenium)

Reports, policy papers and briefs, working papers on https://www.oecd.org/en/search/publications.html,
newest first. Each topic is paged with its "Next" button; later runs stop after 2 pages of known
publications (per topic). A publication listed under several topics is kept once.
"""

import time

from helpers import make_driver, reached_known, recent, row, wait_out_challenge, year_of

SEARCH = ("https://www.oecd.org/en/search/publications.html?facetTags=oecd-policy-issues%3A{}%2C"
          "oecd-content-types%3Apublications%2Fworking-papers%2Coecd-content-types%3Apublications%2Fpolicy-papers%2C"
          "oecd-content-types%3Apublications%2Freports%2Coecd-languages%3Aen%2Coecd-content-types%3Apublications%2Fpolicy-briefs"
          "&orderBy=mostRecent")
LISTS = [
    ("Chronic Diseases", SEARCH.format("pi76")),
    ("Digital Health", SEARCH.format("pi79")),
    ("Health and Work", SEARCH.format("pi53")),
    ("Healthcare Quality and Outcomes", SEARCH.format("pi80")),
    ("Health Inequality and Universal Health Coverage", SEARCH.format("pi82")),
    ("Health Spending and Financial Sustainability", SEARCH.format("pi77")),
    ("Improving Public Health", SEARCH.format("pi81")),
    ("Pharmaceuticals and Medical Technologies", SEARCH.format("pi75")),
    ("Future of Health Systems", SEARCH.format("pi78")),
]

ITEMS_JS = """
const out = [];
document.querySelectorAll('article.search-result-list-item').forEach(it => {
    const a = it.querySelector('.search-result-list-item__title a');
    if (!a) return;
    const d = it.querySelector('.search-result-list-item__date');
    const s = it.querySelector('.search-result-list-item__snippet');
    out.push({title: a.textContent.trim(), link: a.href, date: d ? d.textContent.trim() : '',
              snippet: s ? s.textContent.trim() : ''});
});
return out;
"""
NEXT = ("li.cmp-pagination__next a, .cmp-pagination__next a, a[aria-label='Next page'], "
        "button[aria-label='Next page']")
COOKIES = "#onetrust-accept-btn-handler, button[aria-label='Accept all'], .cmp-cookie-consent__accept"


class Oecd:
    ORG = "OECD"

    def __init__(self, max_pages=300):
        self.max_pages = max_pages
        self.min_year = 2017
        self.headless = False
        self.driver = None
        self.jobs = []

    def one_list(self, name, url):
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        self._known_pages = 0
        seen = set()
        for attempt in range(2):                      # a "Just a moment" check page sometimes needs a reload
            self.driver.get(url)
            try:
                WebDriverWait(self.driver, 30).until(lambda d: d.find_elements(By.CSS_SELECTOR, "article.search-result-list-item"))
                break
            except Exception:
                if wait_out_challenge(self.driver, max_wait=40):
                    break
                if attempt:
                    return
                time.sleep(20)
        for el in self.driver.find_elements(By.CSS_SELECTOR, COOKIES):
            try:
                self.driver.execute_script("arguments[0].click();", el)
                break
            except Exception:
                pass
        for page in range(1, self.max_pages + 1):
            time.sleep(2)
            items = self.driver.execute_script(ITEMS_JS) or []
            if not items:
                break
            years = [y for y in (year_of(i.get("date")) for i in items) if y]
            page_rows = [row(self.ORG, name, i["title"], i["link"], i.get("date", ""), url, "", "", "", i.get("snippet", ""))
                         for i in items if i["link"] not in seen and recent(i.get("date"), self.min_year)]
            seen.update(r["Link"] for r in page_rows)
            self.jobs.extend(page_rows)
            print(f"  [Oecd] {name} page {page}: {len(page_rows)} kept (total {len(self.jobs)})")
            if years and max(years) < self.min_year:
                break
            if reached_known(self, page_rows):
                break
            nxt = [e for e in self.driver.find_elements(By.CSS_SELECTOR, NEXT) if e.is_displayed()]
            if not nxt or nxt[0].get_attribute("aria-disabled") == "true" or "disabled" in (nxt[0].get_attribute("class") or ""):
                break
            first = items[0]["link"]
            self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", nxt[0])
            try:
                WebDriverWait(self.driver, 30).until(
                    lambda d: (d.execute_script(ITEMS_JS) or [{}])[0].get("link") not in (None, first))
            except Exception:
                print(f"  [Oecd] {name}: the next page did not load - moving on")
                break

    def run(self):
        print("[Oecd] reading OECD health publications (9 topics)")
        try:
            self.driver = make_driver(self.headless)
            for name, url in LISTS:
                try:
                    self.one_list(name, url)
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    print(f"  [Oecd] {name} failed: {str(e).splitlines()[0][:150]}")
        except KeyboardInterrupt:
            print(f"[Oecd] stopped by user - keeping {len(self.jobs)} publications")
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
    run_single("Oecd")
