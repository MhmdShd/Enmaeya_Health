"""
Shared helpers for the health scrapers (one place, so every scraper behaves the same).

- make_driver()          Chrome for Selenium, with the settings that got past the sites' bot checks
- check_block() / wait_out_challenge()   spot a "Just a moment..." / "Access denied" page and wait it out
- polite_sleep()         a random pause, so page loads don't look like a robot
- year_of() / recent()   the year in a date text, and "is it from MIN_YEAR on?"
- row()                  one publication in the standard columns
- LinkSet / link_key()   recognise a link we already have, also when only http/https differs
- reached_known()        stop paging once 2 pages in a row hold only publications we already have
- Fetcher                plain requests first; when a site refuses them, the same page through Chrome

main.py gives each scraper:
    self.known_urls  links already saved in that source's Excel file
    self.min_year    from config.json ("min_year", default 2020)
    self.headless    from config.json ("headless", default false)
"""

import os
import random
import re
import time

from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
}

COLUMNS = ["Organization", "Series", "Title", "Link", "Date", "Year", "Document Type", "Country / Region",
           "Authors", "Description", "PDF Link", "Source Page"]

KNOWN_PAGES_BEFORE_STOP = 2

BLOCK_MARKERS = [
    "just a moment", "checking your browser", "attention required", "access denied",
    "verify you are human", "are you a robot", "cf-error", "captcha", "unusual traffic",
    "403 forbidden", "temporarily blocked", "rate limit exceeded", "sorry, you have been blocked",
    "incapsula", "request unsuccessful",
]


# ------------------------------------------------------------------ browser
def make_driver(headless=False, stealth=True):
    """stealth=True hides the automation flags (most sites);
    stealth=False is the plain setup that imf.org lets through."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    options = Options()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    if headless:
        options.add_argument("--headless=new")
    if hasattr(os, "geteuid") and os.geteuid() == 0:      # Linux servers running as root
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
    if stealth:
        options.add_argument(f"user-agent={HEADERS['User-Agent']}")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(90)
    if stealth:
        try:
            driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument",
                                   {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"})
        except Exception:
            pass
    return driver


def check_block(driver):
    """-> {blocked, marker, snippet}"""
    try:
        title = driver.title or ""
        body = driver.execute_script("return document.body ? document.body.innerText.slice(0, 500) : '';") or ""
    except Exception:
        return {"blocked": False, "marker": None, "snippet": ""}
    text = f"{title} {body}"
    for m in BLOCK_MARKERS:
        if m in text.lower():
            return {"blocked": True, "marker": m, "snippet": text.strip()[:200]}
    return {"blocked": False, "marker": None, "snippet": ""}


def wait_out_challenge(driver, max_wait=20, step=5):
    """True when the page is (or becomes) a normal page; False when a block does not clear."""
    info = check_block(driver)
    if not info["blocked"]:
        return True
    print(f"  blocked page ({info['marker']!r}) - waiting for it to clear...")
    waited = 0
    while info["blocked"] and waited < max_wait:
        time.sleep(step)
        waited += step
        info = check_block(driver)
    if info["blocked"]:
        print("  still blocked - this site is refusing automated visits right now")
        return False
    return True


def check_block_response(resp):
    """Same idea for a plain requests response."""
    if getattr(resp, "status_code", None) in (403, 429, 503, 520, 521, 522):
        return True
    if getattr(resp, "status_code", None) == 202 and len(resp.text or "") < 2000:   # a bot check page
        return True
    body = (resp.text or "")[:500].lower()
    return any(m in body for m in BLOCK_MARKERS)


def polite_sleep(base=4):
    time.sleep(base + random.uniform(1.0, 3.0))


# ------------------------------------------------------------------ data
def year_of(value):
    m = re.search(r"\b(19|20)\d{2}\b", str(value or ""))
    return int(m.group(0)) if m else None


def recent(date_text, min_year):
    """Keep it when the year is unknown or >= min_year."""
    y = year_of(date_text)
    return y is None or y >= min_year


def clean(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def row(org, series, title, link, date="", source_page="", doc_type="", pdf="", authors="", description="", country=""):
    date = clean(date)
    return {
        "Organization": org, "Series": series, "Title": clean(title), "Link": str(link or "").strip(),
        "Date": date[:10] if re.match(r"\d{4}-\d\d-\d\dT", date) else date,
        "Year": year_of(date) or "", "Document Type": clean(doc_type), "Country / Region": clean(country),
        "Authors": clean(authors),
        "Description": clean(description), "PDF Link": str(pdf or "").strip(), "Source Page": source_page,
    }


def link_key(link):
    """The same page gets the same key: http and https, capitals in the site's name and a slash at the
    end make no difference. Only for comparing; the Excel files keep the links as they are."""
    m = re.match(r"https?://([^/?#]+)(.*)$", str(link or "").strip(), re.I | re.S)
    return f"https://{m.group(1).lower()}{m.group(2).rstrip('/')}" if m else str(link or "").strip()


class LinkSet(set):
    """A set of links that compares them by link_key()."""

    def __init__(self, links=()):
        super().__init__(link_key(u) for u in links)

    def __contains__(self, link):
        return super().__contains__(link_key(link))


def known(scraper, link):
    return link in (getattr(scraper, "known_urls", None) or set())


def reached_known(scraper, page_rows):
    """For lists that show the newest first: True after KNOWN_PAGES_BEFORE_STOP pages in a row
    that hold only publications saved in earlier runs."""
    urls = getattr(scraper, "known_urls", None) or set()
    if not urls or not page_rows:
        return False
    if all(r["Link"] in urls for r in page_rows):
        scraper._known_pages = getattr(scraper, "_known_pages", 0) + 1
    else:
        scraper._known_pages = 0
    if scraper._known_pages >= KNOWN_PAGES_BEFORE_STOP:
        print("  reached publications collected in earlier runs - stopping here")
        return True
    return False


# ------------------------------------------------------------------ pages
class Fetcher:
    """get(url) -> page HTML.  Uses requests; if the site refuses (403 / bot page), switches to
    Chrome for the rest of the run.  Call close() at the end (the scrapers do it in finally).
    self.url is the address of the last page, after redirects."""

    def __init__(self, scraper, delay=1.5):
        import requests
        self.scraper = scraper
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.use_browser = False
        self.url = ""

    def get(self, url, params=None, need=None):
        """need: a CSS selector the page must contain; when plain requests get a page without it
        (the list is drawn by JavaScript), the page is read through Chrome instead."""
        if params:
            from urllib.parse import urlencode
            url = f"{url}{'&' if '?' in url else '?'}{urlencode(params)}"
        time.sleep(self.delay + random.uniform(0, 1))
        if not self.use_browser:
            try:
                r = self.session.get(url, timeout=45)
                if not check_block_response(r):
                    r.raise_for_status()
                    if not need or BeautifulSoup(r.text, "html.parser").select_one(need):
                        self.url = r.url
                        return r.text
                    print("  the list is drawn by JavaScript - switching to Chrome")
                else:
                    print(f"  site refused a plain request (status {r.status_code}) - switching to Chrome")
            except Exception as e:
                if getattr(getattr(e, "response", None), "status_code", 0) not in (403, 429, 503, 520, 521, 522):
                    raise
                print("  site refused a plain request - switching to Chrome")
            self.use_browser = True
        if getattr(self.scraper, "driver", None) is None:
            self.scraper.driver = make_driver(getattr(self.scraper, "headless", False))
        self.scraper.driver.get(url)
        time.sleep(3)
        if not wait_out_challenge(self.scraper.driver, max_wait=40):
            return ""
        if need:
            for _ in range(15):
                if self.scraper.driver.find_elements("css selector", need):
                    break
                time.sleep(1)
        self.url = self.scraper.driver.current_url
        return self.scraper.driver.page_source

    def close(self):
        d = getattr(self.scraper, "driver", None)
        if d is not None:
            try:
                d.quit()
            except Exception:
                pass
            self.scraper.driver = None


def join_values(a, b):
    """'Lebanon; Jordan' + 'Jordan; Syria' -> 'Lebanon; Jordan; Syria'"""
    parts = [p.strip() for p in f"{a or ''};{b or ''}".split(";") if p.strip()]
    return "; ".join(dict.fromkeys(parts))


def add_row(store, r):
    """Keep one row per link in `store` (a dict); a link found again under another country only
    adds that country. Returns True when the link is new to this run."""
    old = store.get(r["Link"])
    if old is None:
        store[r["Link"]] = r
        return True
    old["Country / Region"] = join_values(old.get("Country / Region"), r.get("Country / Region"))
    return False


# ------------------------------------------------------------------ the common "list with pages" scraper
class PagedList:
    """Base for sources that are lists split into pages (?page=N).

    A source sets ORG and LISTS = [(series, url_with_{page}, country), ...] (or overrides lists()),
    NEED = a CSS selector of one item, and parse(html) -> [{title, link, date, type, desc, pdf, authors}].
    run() reads each list page by page, newest first, and stops at: an empty page, a page it has
    already seen, publications older than min_year, the last page (last_page(html)), or 2 pages
    of publications collected in earlier runs."""

    ORG = ""
    LISTS = []
    NEED = None
    FIRST_PAGE = 0
    DELAY = 1.5
    STOP_AT_KNOWN = True          # False for lists that are not sorted newest first

    def __init__(self, max_pages=500):
        self.max_pages = max_pages
        self.min_year = 2020
        self.headless = False
        self.driver = None
        self.jobs = []
        self.store = {}

    def lists(self, web):
        return self.LISTS

    def parse(self, html):
        raise NotImplementedError

    def last_page(self, html):
        return None

    def page_url(self, url, page):
        return url.format(page=page)

    def next_link(self, html, url):
        """For lists paged by a "Next" link instead of ?page=N: return that link (or "" at the end)."""
        return None

    def one_list(self, web, series, url, country=""):
        self._known_pages = 0
        last, seen_here, nxt = None, set(), None
        name = type(self).__name__
        for page in range(self.FIRST_PAGE, self.FIRST_PAGE + self.max_pages):
            html = web.get(nxt or self.page_url(url, page), need=self.NEED)
            nxt = self.next_link(html, url)
            if nxt == "":
                last = page
            items = [i for i in self.parse(html) if i.get("link") and i.get("title")]
            if page == self.FIRST_PAGE and last is None:
                last = self.last_page(html)
            fresh = [i for i in items if i["link"] not in seen_here]
            if not fresh:
                break
            seen_here.update(i["link"] for i in fresh)
            years = [y for y in (year_of(i.get("date")) for i in fresh) if y]
            page_rows = []
            for i in fresh:
                if not recent(i.get("date"), self.min_year):
                    continue
                r = row(self.ORG, i.get("series") or series, i["title"], i["link"], i.get("date", ""), url.format(page=self.FIRST_PAGE),
                        i.get("type", ""), i.get("pdf", ""), i.get("authors", ""), i.get("desc", ""), i.get("country") or country)
                if add_row(self.store, r):
                    page_rows.append(r)
                else:
                    page_rows.append({"Link": r["Link"]})
            where = f"{series}{' / ' + country if country else ''}"
            print(f"  [{name}] {where} page {page - self.FIRST_PAGE + 1}: {len(page_rows)} items (total {len(self.store)})")
            self.jobs = list(self.store.values())
            if years and max(years) < self.min_year:
                break
            if self.STOP_AT_KNOWN and reached_known(self, page_rows):
                break
            if last is not None and page >= last:
                break

    def run(self):
        name = type(self).__name__
        print(f"[{name}] reading {self.ORG}")
        web = Fetcher(self, delay=self.DELAY)
        try:
            for item in self.lists(web):
                series, url, country = (list(item) + [""])[:3]
                try:
                    self.one_list(web, series, url, country)
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    print(f"  [{name}] {series} {country} failed: {str(e).splitlines()[0][:150] if str(e) else type(e).__name__}")
        except KeyboardInterrupt:
            print(f"[{name}] stopped by user - keeping {len(self.store)} publications")
        finally:
            web.close()
        self.jobs = list(self.store.values())
        return self.jobs
