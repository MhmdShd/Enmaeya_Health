"""
OECD PDF Downloader  (Playwright edition)
==========================================
Uses a real Chromium browser so OECD never sees a bot.

Requirements:
    pip install playwright openpyxl
    playwright install chromium

Usage:
    python oecd_pdf_downloader.py

PDFs are saved to ./oecd_pdfs/ next to this script.
If a captcha appears the browser window stays open so you can
solve it manually – then press Enter in the terminal to continue.
"""

import re, sys, time, shutil
from pathlib import Path

import openpyxl
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ── Config ────────────────────────────────────────────────────────────────────

EXCEL_PATH  = r"C:\Users\FatimaAl-Khishen\Downloads\OECD_Health_Publications_filtered (1).xlsx"
OUTPUT_DIR  = Path(r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\oecd_pdfs")
OECD_BASE   = "https://www.oecd.org"
PAUSE_SECS  = 2          # polite delay between publications
HEADLESS    = False      # False = visible browser (needed for captcha solving)

# ── Helpers ───────────────────────────────────────────────────────────────────

def safe_filename(title: str) -> str:
    name = re.sub(r'[\\/*?:"<>|]', "", title)
    name = re.sub(r'\s+', "_", name.strip())
    return name[:120] + ".pdf"


def load_keep_rows(excel_path: str) -> list[dict]:
    wb = openpyxl.load_workbook(excel_path)
    ws = wb.active
    headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]
    rows = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        record = dict(zip(headers, row))
        if str(record.get("Decision", "")).strip().upper() == "KEEP":
            rows.append(record)
    return rows


CAPTCHA_SIGNALS = [
    "captcha", "cf-challenge", "challenge-form",
    "are you human", "checking your browser", "access denied",
    "just a moment"
]

def looks_like_captcha(page_text: str) -> bool:
    low = page_text.lower()
    return any(sig in low for sig in CAPTCHA_SIGNALS)


def extract_pdf_href(page) -> str | None:
    """Try multiple strategies to find the PDF link on the page."""

    # Strategy 1: look for the download button div
    try:
        locator = page.locator("div.cmp-content-language-picker__download a[href$='.pdf']")
        if locator.count() > 0:
            href = locator.first.get_attribute("href")
            if href:
                return href if href.startswith("http") else OECD_BASE + href
    except Exception:
        pass

    # Strategy 2: any <a> whose href ends in .pdf and looks like a publication
    for a in page.locator("a[href$='.pdf']").all():
        try:
            href = a.get_attribute("href") or ""
            if "/dam/oecd/" in href or "/publications/" in href:
                return href if href.startswith("http") else OECD_BASE + href
        except Exception:
            continue

    # Strategy 3: scan page HTML for the pdf path pattern
    html = page.content()
    m = re.search(r'href="(/content/dam/oecd/[^"]+\.pdf)"', html)
    if m:
        return OECD_BASE + m.group(1)

    return None


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    print(f"Output folder : {OUTPUT_DIR.resolve()}\n")

    rows = load_keep_rows(EXCEL_PATH)
    print(f"Found {len(rows)} KEEP row(s)\n")

    summary = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=HEADLESS,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
            accept_downloads=True,
        )
        page = context.new_page()

        for i, row in enumerate(rows, 1):
            title = str(row.get("title", f"publication_{i}")).strip()
            url   = str(row.get("publication_link", "")).strip()
            dest  = OUTPUT_DIR / safe_filename(title)

            print(f"[{i}/{len(rows)}] {title[:80]}")
            print(f"  URL : {url}")

            if not url:
                print("  ✗ No URL – skipped")
                summary.append((title, "SKIPPED – no URL"))
                continue

            if dest.exists():
                print(f"  ✓ Already downloaded – skipped")
                summary.append((title, "OK (already existed)"))
                continue

            # ── Navigate ──────────────────────────────────────────────────
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                page.wait_for_timeout(2_000)   # let JS render
            except PWTimeout:
                print("  ✗ Page load timed out")
                summary.append((title, "FAILED – timeout"))
                continue
            except Exception as e:
                print(f"  ✗ Navigation error: {e}")
                summary.append((title, f"FAILED – {e}"))
                continue

            # ── Captcha check ─────────────────────────────────────────────
            if looks_like_captcha(page.content()):
                print("  ⚠  Captcha detected – solve it in the browser window,")
                input("     then press Enter here to continue… ")

            # ── Extract PDF link ──────────────────────────────────────────
            pdf_url = extract_pdf_href(page)
            if not pdf_url:
                print("  ✗ PDF link not found on page")
                manual = input("    Paste PDF URL manually (or Enter to skip): ").strip()
                if manual:
                    pdf_url = manual
                else:
                    summary.append((title, "FAILED – PDF link not found"))
                    continue

            print(f"  PDF : {pdf_url}")

            # ── Download ──────────────────────────────────────────────────
            try:
                with page.expect_download(timeout=60_000) as dl_info:
                    # Open the PDF URL in the same page; triggers download
                    page.goto(pdf_url, timeout=60_000)

                download = dl_info.value
                tmp = download.path()           # temp path Playwright saved to
                if tmp:
                    shutil.copy(tmp, dest)
                    download.delete()
                    print(f"  ✓ Saved : {dest.name}")
                    summary.append((title, "OK"))
                else:
                    # Browser opened the PDF inline instead of downloading
                    # Fall back to fetching the bytes via the browser's fetch API
                    raise RuntimeError("No download path – PDF opened inline")

            except Exception:
                # Fallback: use the browser's XMLHttpRequest to grab the bytes
                try:
                    pdf_bytes = page.evaluate(
                        """async (url) => {
                            const r = await fetch(url, {credentials: 'include'});
                            if (!r.ok) throw new Error('HTTP ' + r.status);
                            const buf = await r.arrayBuffer();
                            return Array.from(new Uint8Array(buf));
                        }""",
                        pdf_url
                    )
                    dest.write_bytes(bytes(pdf_bytes))
                    print(f"  ✓ Saved (via fetch): {dest.name}")
                    summary.append((title, "OK (fetch)"))
                except Exception as e2:
                    print(f"  ✗ Download failed: {e2}")
                    summary.append((title, f"FAILED – {e2}"))

            time.sleep(PAUSE_SECS)

        browser.close()

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "═" * 65)
    print("SUMMARY")
    print("═" * 65)
    for t, status in summary:
        icon = "✓" if status.startswith("OK") else "✗"
        print(f"  {icon}  [{status}]  {t[:60]}")
    ok_count = sum(1 for _, s in summary if s.startswith("OK"))
    print(f"\n  {ok_count}/{len(summary)} downloaded successfully")
    print(f"  Folder: {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()