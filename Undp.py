"""
UNDP - health publications  https://www.undp.org/publications?... (Selenium)

The list page with the health topic and SDG filters (the same address and filters the old script
used), newest first. "View More" is pressed until no new cards appear or until 2 presses bring only
publications already collected. New publications are opened once for their date and abstract.
"""

import random
import time

from bs4 import BeautifulSoup

from helpers import make_driver, row, wait_out_challenge

URL = ("https://www.undp.org/publications?combine=&field_topics_target_id%5B7236%5D=7236&field_sdg_target_id%5B7071%5D=7071"
       "&field_sdg_target_id%5B7051%5D=7051&field_sdg_target_id%5B7081%5D=7081&field_sdg_target_id%5B7076%5D=7076"
       "&field_sdg_target_id%5B7061%5D=7061&sort_by=field_display_date_value")
FORM = "/html/body/div[1]/div/main/div/div/div[1]/article/div/div[2]/div/div[1]/div/div/form/div[2]/div[2]"
CLICKS = [FORM + "/fieldset[1]/div/div/div/button", FORM + "/fieldset[1]/div/div/div/ul/li[11]/input",
          FORM + "/fieldset[2]/div/div/div/button", FORM + "/fieldset[2]/div/div/div/ul/li[2]/div/input",
          FORM + "/fieldset[2]/div/div/div/ul/li[6]/div/input", FORM + "/fieldset[2]/div/div/div/ul/li[3]/div/input"]
CARDS_JS = """
const out = [];
document.querySelectorAll('div.content-card').forEach(c => {
    const a = c.querySelector('a[href]');
    if (!a) return;
    const h = c.querySelector('div.content-caption h5, h5, h4');
    out.push({title: (h ? h.textContent : a.textContent).trim(), link: a.href});
});
return out;
"""
MORE = ("//a[contains(.,'View More')] | //a[contains(.,'Load More')] | "
        "//button[contains(.,'View More')] | //button[contains(.,'Load More')]")


class Undp:
    ORG = "UNDP"

    def __init__(self, max_clicks=100):
        self.max_clicks = max_clicks
        self.min_year = 2015
        self.headless = False
        self.driver = None
        self.jobs = []

    def run(self):
        from selenium.webdriver.common.by import By
        print("[Undp] reading UNDP health publications")
        known = getattr(self, "known_urls", set()) or set()
        try:
            self.driver = make_driver(self.headless)
            self.driver.get(URL)
            time.sleep(6)
            if not wait_out_challenge(self.driver, max_wait=40):
                return self.jobs
            for xp in CLICKS:                                   # the extra filters the old script picked
                try:
                    self.driver.execute_script("arguments[0].click();", self.driver.find_element(By.XPATH, xp))
                    time.sleep(2)
                except Exception:
                    pass
            time.sleep(6)
            known_clicks, seen_n = 0, 0
            for i in range(self.max_clicks):
                cards = self.driver.execute_script(CARDS_JS) or []
                batch = cards[seen_n:]
                seen_n = len(cards)
                known_clicks = known_clicks + 1 if batch and all(c["link"] in known for c in batch) else 0
                if known and known_clicks >= 2:
                    print("  [Undp] reached publications collected in earlier runs - stopping here")
                    break
                buttons = self.driver.find_elements(By.XPATH, MORE)
                if not buttons:
                    break
                try:
                    self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", buttons[-1])
                    time.sleep(random.uniform(3, 5))
                except Exception:
                    break
                if len(self.driver.execute_script(CARDS_JS) or []) == seen_n:
                    break
            seen = set()
            for c in self.driver.execute_script(CARDS_JS) or []:
                if c["link"] in seen or not c["title"]:
                    continue
                seen.add(c["link"])
                self.jobs.append(row(self.ORG, "Health Publications", c["title"], c["link"], "", URL))
            new = [r for r in self.jobs if r["Link"] not in known]
            print(f"  [Undp] {len(self.jobs)} publications, opening {len(new)} new ones for their date and abstract")
            for r in new:
                try:
                    self.driver.get(r["Link"])
                    time.sleep(3)
                    page = BeautifulSoup(self.driver.page_source, "html.parser")
                    d, ab = page.select_one("div.publication-card__title h6"), page.select_one("div.publication-card__title div.coh-wysiwyg")
                    if d:
                        r.update(row(self.ORG, r["Series"], r["Title"], r["Link"], d.get_text(" ", strip=True), URL,
                                     "", "", "", ab.get_text(" ", strip=True) if ab else ""))
                except KeyboardInterrupt:
                    raise
                except Exception:
                    continue
        except KeyboardInterrupt:
            print(f"[Undp] stopped by user - keeping {len(self.jobs)} publications")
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
    run_single("Undp")
