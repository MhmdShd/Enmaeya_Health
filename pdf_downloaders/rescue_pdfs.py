import pandas as pd
import requests
from pathlib import Path
import re
import time
import os

EXCEL_FILE = r"C:\Users\FatimaAl-Khishen\Downloads\rescue_publications_filtered.xlsx"
DOWNLOAD_DIR = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\rescue_pdfs"

Path(DOWNLOAD_DIR).mkdir(parents=True, exist_ok=True)

df = pd.read_excel(EXCEL_FILE)

# فقط السجلات التي Decision فيها KEEP
df = df[df["Decision"].astype(str).str.upper().str.contains("KEEP", na=False)]

print(f"Found {len(df)} PDFs to download")

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )
}

for idx, row in df.iterrows():

    pdf_url = str(row.get("pdf_link", "")).strip()
    title = str(row.get("title", f"file_{idx}"))

    if not pdf_url or pdf_url == "nan":
        continue

    try:
        safe_name = re.sub(r'[<>:"/\\|?*]', "_", title)
        safe_name = safe_name[:180]

        output_file = os.path.join(DOWNLOAD_DIR, f"{safe_name}.pdf")

        print(f"Downloading: {title}")

        response = requests.get(
            pdf_url,
            headers=headers,
            timeout=120,
            stream=True
        )

        response.raise_for_status()

        with open(output_file, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        print("✓ Downloaded")

        time.sleep(1)

    except Exception as e:
        print(f"✗ Failed: {title}")
        print(e)

print("Done")