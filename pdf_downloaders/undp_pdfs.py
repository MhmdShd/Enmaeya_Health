"""
UNDP Publication PDF Downloader  -  Selenium edition
------------------------------------------------------
Uses a real Chrome browser (via Selenium) to bypass 403 blocks,
scrapes the <a class="download"> PDF link from each publication page,
and downloads all PDFs for rows where Decision == KEEP.

Requirements:
    pip install openpyxl selenium requests

Chrome must be installed on your machine.
ChromeDriver is managed automatically by Selenium 4.6+.

Usage:
    python download_undp_pdfs.py
"""

import os
import re
import time
import requests
import openpyxl

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ── Configuration ─────────────────────────────────────────────────────────────

XLSX_PATH  = r"C:\Users\FatimaAl-Khishen\Downloads\UNDP_Health_Publications_filtered.xlsx"
OUTPUT_DIR = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\undp_pdfs"
PAGE_WAIT  = 10   # seconds to wait for page elements to load
DELAY_SEC  = 2    # polite pause between pages

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

# ── Browser setup ─────────────────────────────────────────────────────────────

def make_driver() -> webdriver.Chrome:
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1280,900")
    opts.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    # Selenium 4.6+ auto-manages ChromeDriver - no path needed
    return webdriver.Chrome(options=opts)

# ── Helpers ───────────────────────────────────────────────────────────────────

def sanitize_filename(name: str, max_len: int = 80) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "", name)
    name = re.sub(r'\s+', " ", name).strip()
    return name[:max_len]


def find_pdf_url(driver: webdriver.Chrome, page_url: str) -> str | None:
    """
    Load a UNDP publication page with Selenium and return the PDF href
    from <a class="download" href="...pdf...">.
    Falls back to any href ending in .pdf on the page.
    """
    try:
        driver.get(page_url)

        # Wait until the download link appears (or timeout gracefully)
        try:
            WebDriverWait(driver, PAGE_WAIT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a.download[href]"))
            )
        except Exception:
            pass  # keep going even if timeout

        # Primary: <a class="download">
        for el in driver.find_elements(By.CSS_SELECTOR, "a.download[href]"):
            href = el.get_attribute("href") or ""
            if ".pdf" in href.lower():
                return href

        # Fallback: any link ending in .pdf
        for el in driver.find_elements(By.CSS_SELECTOR, "a[href]"):
            href = el.get_attribute("href") or ""
            if href.lower().endswith(".pdf"):
                return href

        return None

    except Exception as e:
        print(f"  WARNING  Browser error on {page_url}: {e}")
        return None


def download_pdf(pdf_url: str, dest_path: str) -> bool:
    """Download the PDF via requests (no auth needed for direct file URLs)."""
    try:
        resp = requests.get(pdf_url, headers=HEADERS, timeout=120, stream=True)
        resp.raise_for_status()
        with open(dest_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=16384):
                f.write(chunk)
        return True
    except requests.RequestException as e:
        print(f"  WARNING  Download failed: {e}")
        return False

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Load workbook
    wb = openpyxl.load_workbook(XLSX_PATH)
    ws = wb.active

    raw_headers = [str(c.value).strip() if c.value else "" for c in ws[1]]
    headers_lc  = [h.lower() for h in raw_headers]

    def col(name):
        try:
            return headers_lc.index(name.lower())
        except ValueError:
            raise ValueError(f"Column '{name}' not found. Available: {raw_headers}")

    idx_title    = col("title")
    idx_link     = col("publication_link")
    idx_decision = col("decision")

    rows      = list(ws.iter_rows(min_row=2, values_only=True))
    keep_rows = [
        r for r in rows
        if r[idx_decision] and str(r[idx_decision]).strip().upper() == "KEEP"
    ]

    print(f"Found {len(keep_rows)} KEEP publications out of {len(rows)} total.\n")

    print("Starting Chrome (headless)...")
    driver = make_driver()

    success, skipped, failed = 0, 0, 0
    failed_titles = []

    try:
        for i, row in enumerate(keep_rows, 1):
            title    = str(row[idx_title]).strip() if row[idx_title] else f"publication_{i}"
            page_url = str(row[idx_link]).strip()  if row[idx_link]  else ""

            print(f"\n[{i}/{len(keep_rows)}] {title[:70]}")

            if not page_url:
                print("  WARNING  No URL - skipping.")
                skipped += 1
                continue

            safe_name = sanitize_filename(title) + ".pdf"
            dest_path = os.path.join(OUTPUT_DIR, safe_name)

            if os.path.exists(dest_path):
                print("  OK  Already downloaded - skipping.")
                skipped += 1
                continue

            print(f"  -> Scraping {page_url}")
            pdf_url = find_pdf_url(driver, page_url)

            if not pdf_url:
                print("  FAIL  PDF link not found on page.")
                failed += 1
                failed_titles.append(title)
                time.sleep(DELAY_SEC)
                continue

            print(f"  -> Downloading PDF...")
            ok = download_pdf(pdf_url, dest_path)

            if ok:
                size_kb = os.path.getsize(dest_path) // 1024
                print(f"  OK  Saved: {safe_name}  ({size_kb:,} KB)")
                success += 1
            else:
                failed += 1
                failed_titles.append(title)

            time.sleep(DELAY_SEC)

    finally:
        driver.quit()
        print("\n" + "-" * 55)
        print(f"Done.  {success} downloaded  |  {skipped} skipped  |  {failed} failed")
        print(f"PDFs saved to: {OUTPUT_DIR}")
        if failed_titles:
            print("\nFailed publications:")
            for t in failed_titles:
                print(f"  - {t}")


if __name__ == "__main__":
    main()