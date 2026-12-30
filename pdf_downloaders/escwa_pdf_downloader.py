"""
UNESCWA PDF Downloader
----------------------
Reads an Excel file, takes the pdf_url column, and downloads each PDF
to ./escwa_pdfs/

Usage:
    python escwa_pdf_downloader.py [path_to_excel.xlsx]

If no argument given, looks for unescwa_publications.xlsx next to this script.
"""

import sys
import time
from pathlib import Path

import pandas as pd
import requests

# ── Config ─────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path(r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\escwa_pdfs")
HEADERS    = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0.0.0 Safari/537.36"
}
DELAY = 1.0


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    # Determine input file
    if len(sys.argv) > 1:
        excel_path = Path(sys.argv[1])
    else:
        excel_path = Path(r"C:\Users\FatimaAl-Khishen\Downloads\unescwa_publications_filtered.xlsx")

    if not excel_path.exists():
        print(f"ERROR: File not found: {excel_path}")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(excel_path)
    print(f"Loaded {len(df)} rows from {excel_path.name}")
    print(f"Columns: {list(df.columns)}\n")

    # Find pdf_url column (case-insensitive)
    pdf_col = None
    for col in df.columns:
        if "pdf" in col.lower() and "url" in col.lower():
            pdf_col = col
            break
    if pdf_col is None:
        # fallback: look for any column with .pdf values
        for col in df.columns:
            sample = df[col].dropna().astype(str)
            if sample.str.contains(r"\.pdf", na=False).any():
                pdf_col = col
                break

    if pdf_col is None:
        print("ERROR: Could not find a pdf_url column.")
        sys.exit(1)

    print(f"Using PDF column: '{pdf_col}'\n")

    downloaded = 0
    skipped    = 0
    failed     = 0

    for idx, row in df.iterrows():
        pdf_url = str(row.get(pdf_col, "")).strip()
        title   = str(row.get("title", f"row_{idx}")).strip()

        if not pdf_url or not pdf_url.startswith("http"):
            print(f"[{idx+1}] SKIP (no PDF URL): {title[:60]}")
            skipped += 1
            continue

        # Use the filename from the URL
        filename = Path(pdf_url.split("?")[0]).name
        if not filename.lower().endswith(".pdf"):
            filename += ".pdf"

        dest = OUTPUT_DIR / filename

        if dest.exists():
            print(f"[{idx+1}] EXISTS: {filename}")
            skipped += 1
            continue

        print(f"[{idx+1}] Downloading: {filename}")
        try:
            r = requests.get(pdf_url, headers=HEADERS, timeout=60, stream=True)
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
            size_kb = dest.stat().st_size // 1024
            print(f"     ✓ {size_kb} KB")
            downloaded += 1
        except Exception as e:
            print(f"     ✗ FAILED: {e}")
            failed += 1

        time.sleep(DELAY)

    print(f"\nDone. Downloaded: {downloaded} | Skipped: {skipped} | Failed: {failed}")
    print(f"Saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
