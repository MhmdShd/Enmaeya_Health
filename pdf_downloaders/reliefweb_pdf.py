"""
ReliefWeb PDF Downloader (Playwright edition)
=============================================
Reads your Excel file, finds rows where Decision == "KEEP",
visits each ReliefWeb URL, extracts the PDF attachment link,
and downloads the PDF.

Requirements:
    pip install playwright openpyxl
    playwright install chromium

Usage:
    python reliefweb_pdf_downloader.py

PDFs are saved to ./reliefweb_pdfs/ next to this script.
"""

import re, time, shutil
from pathlib import Path

import openpyxl
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ── Config ────────────────────────────────────────────────────────────────────

EXCEL_PATH  = r"C:\Users\FatimaAl-Khishen\Downloads\reliefweb_publications_filtered (1).xlsx"
OUTPUT_DIR  = Path(r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\reliefweb_pdfs")
RW_BASE     = "https://reliefweb.int"
PAUSE_SECS  = 2
HEADLESS    = False   # visible browser – needed if captcha ever appears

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


CAPTCHA_SIGNALS = ["captcha", "cf-challenge", "just a moment", "checking your browser", "access denied"]

def looks_like_captcha(html: str) -> bool:
    low = html.lower()
    return any(s in low for s in CAPTCHA_SIGNALS)


def extract_pdf_href(page) -> str | None:
    """
    Find the PDF attachment link inside:
      section.rw-attachment a[href$='.pdf']
    Falls back to any /attachments/... href ending in .pdf.
    """
    # Primary: attachment section
    try:
        loc = page.locator("section.rw-attachment a[href$='.pdf']")
        if loc.count() > 0:
            href = loc.first.get_attribute("href")
            if href:
                return href if href.startswith("http") else RW_BASE + href
    except Exception:
        pass

    # Fallback: any link to /attachments/ ending in .pdf
    for a in page.locator("a[href$='.pdf']").all():
        try:
            href = a.get_attribute("href") or ""
            if "/attachments/" in href:
                return href if href.startswith("http") else RW_BASE + href
        except Exception:
            continue

    # Regex fallback on raw HTML
    m = re.search(r'href="(/attachments/[^"]+\.pdf)"', page.content())
    if m:
        return RW_BASE + m.group(1)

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
            url   = str(row.get("url", "")).strip()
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
                page.wait_for_timeout(2_000)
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
                print("  ⚠  Captcha – solve it in the browser, then press Enter…")
                input()

            # ── Find PDF link ─────────────────────────────────────────────
            pdf_url = extract_pdf_href(page)

            if not pdf_url:
                # Some ReliefWeb entries have no attachment (inline HTML only)
                abstract = str(row.get("abstract", ""))
                if "Download" not in abstract and "PDF" not in abstract:
                    print("  ℹ  No PDF attachment on this page (inline content only) – skipped")
                    summary.append((title, "SKIPPED – no PDF attachment"))
                else:
                    print("  ✗ PDF link not found on page")
                    manual = input("    Paste PDF URL manually (or Enter to skip): ").strip()
                    if manual:
                        pdf_url = manual
                    else:
                        summary.append((title, "FAILED – PDF link not found"))
                        continue
                if not pdf_url:
                    continue

            print(f"  PDF : {pdf_url}")

            # ── Download via browser fetch (inherits session/cookies) ──────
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
                print(f"  ✓ Saved : {dest.name}")
                summary.append((title, "OK"))
            except Exception as e:
                # Fallback: try Playwright download trigger
                try:
                    with page.expect_download(timeout=60_000) as dl_info:
                        page.goto(pdf_url, timeout=60_000)
                    dl = dl_info.value
                    tmp = dl.path()
                    if tmp:
                        shutil.copy(tmp, dest)
                        dl.delete()
                        print(f"  ✓ Saved (download): {dest.name}")
                        summary.append((title, "OK (download)"))
                    else:
                        raise RuntimeError("No download path")
                except Exception as e2:
                    print(f"  ✗ Both methods failed: {e2}")
                    summary.append((title, f"FAILED – {e2}"))

            time.sleep(PAUSE_SECS)

        browser.close()

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "═" * 65)
    print("SUMMARY")
    print("═" * 65)
    for t, status in summary:
        icon = "✓" if status.startswith("OK") else ("ℹ" if "SKIPPED" in status else "✗")
        print(f"  {icon}  [{status}]  {t[:60]}")
    ok  = sum(1 for _, s in summary if s.startswith("OK"))
    skp = sum(1 for _, s in summary if "SKIPPED" in s)
    fail= sum(1 for _, s in summary if s.startswith("FAILED"))
    print(f"\n  ✓ {ok} downloaded  |  ℹ {skp} skipped  |  ✗ {fail} failed")
    print(f"  Folder: {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()