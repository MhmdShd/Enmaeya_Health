"""
WHO PDF Downloader
------------------
Reads who_reports_by_country_filtered.xlsx, visits each WHO publication page,
finds the primary PDF download link, and downloads it to ./who_pdfs/

Usage:
    python who_pdf_downloader.py
"""

import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

# ── Config ─────────────────────────────────────────────────────────────────────
EXCEL_FILE = Path(r"C:\Users\FatimaAl-Khishen\Downloads\who_reports_by_country_filtered.xlsx")
OUTPUT_DIR = Path(r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\who_pdfs")
HEADERS    = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0.0.0 Safari/537.36"
}
DELAY = 1.5


# ── Helpers ────────────────────────────────────────────────────────────────────

def slugify(text: str, max_len: int = 80) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text).strip()
    text = re.sub(r"[\s_-]+", "_", text)
    return text[:max_len]


def find_pdf_url(html: str, page_url: str) -> str | None:
    """
    WHO pages have PDFs at:
      1. iris.who.int/server/api/core/bitstreams/.../content  (main download button)
      2. apps.who.int/iris/bitstream/handle/.../*.pdf
      3. cdn.who.int/media/docs/.../*.pdf
    Return the first match found, priority in that order.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Priority 1: iris.who.int bitstream content link (the Download button)
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "iris.who.int/server/api/core/bitstreams/" in href and href.endswith("/content"):
            return href

    # Priority 2: any .pdf link on apps.who.int or cdn.who.int
    for a in soup.find_all("a", href=True):
        href = a["href"]
        full = urljoin(page_url, href)
        if full.lower().endswith(".pdf") and (
            "apps.who.int" in full or "cdn.who.int" in full or "iris.who.int" in full
        ):
            return full

    # Priority 3: any .pdf link anywhere on page
    for a in soup.find_all("a", href=True):
        href = a["href"]
        full = urljoin(page_url, href)
        if full.lower().endswith(".pdf"):
            return full

    return None


def download_file(url: str, dest: Path) -> bool:
    try:
        r = requests.get(url, headers=HEADERS, timeout=60, stream=True, allow_redirects=True)
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        size_kb = dest.stat().st_size // 1024
        print(f"     ✓ {dest.name} ({size_kb} KB)")
        return True
    except Exception as e:
        print(f"     ✗ Download failed: {e}")
        if dest.exists():
            dest.unlink()
        return False


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(EXCEL_FILE)
    print(f"Loaded {len(df)} rows\n")

    # Find columns
    url_col   = next((c for c in df.columns if c.strip().lower() == "link"), None)
    title_col = next((c for c in df.columns if c.strip().lower() == "title"), None)

    if url_col is None:
        print("ERROR: 'link' column not found. Columns:", list(df.columns))
        return

    # Deduplicate by URL — same report may appear for multiple countries
    seen_urls  = set()
    downloaded = 0
    skipped    = 0
    failed     = 0
    no_pdf     = 0

    for idx, row in df.iterrows():
        url   = str(row.get(url_col, "")).strip()
        title = str(row.get(title_col, f"row_{idx}")).strip() if title_col else f"row_{idx}"

        if not url or not url.startswith("http"):
            skipped += 1
            continue

        if url in seen_urls:
            # Same publication, different country row — skip duplicate
            skipped += 1
            continue
        seen_urls.add(url)

        slug = slugify(title)
        dest = OUTPUT_DIR / f"{slug}.pdf"

        if dest.exists():
            print(f"[{idx+1}] EXISTS: {dest.name}")
            skipped += 1
            continue

        print(f"[{idx+1}] {title[:65]}")
        print(f"     {url}")

        # Fetch publication page
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
        except Exception as e:
            print(f"     ✗ Page fetch failed: {e}")
            failed += 1
            time.sleep(DELAY)
            continue

        pdf_url = find_pdf_url(r.text, url)

        if not pdf_url:
            print("     — No PDF found")
            no_pdf += 1
            time.sleep(DELAY)
            continue

        print(f"     PDF: {pdf_url[:80]}...")

        # Handle filename collision
        counter = 1
        while dest.exists():
            dest = OUTPUT_DIR / f"{slug}_{counter}.pdf"
            counter += 1

        if download_file(pdf_url, dest):
            downloaded += 1
        else:
            failed += 1

        time.sleep(DELAY)

    print(f"\nDone.")
    print(f"  Downloaded : {downloaded}")
    print(f"  Skipped    : {skipped}  (already exists / duplicate / no URL)")
    print(f"  No PDF     : {no_pdf}")
    print(f"  Failed     : {failed}")
    print(f"  Saved to   : {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
