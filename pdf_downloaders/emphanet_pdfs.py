import os
import pandas as pd
import requests


# =========================
# INPUT / OUTPUT
# =========================
FILE_PATH = r"C:\Users\FatimaAl-Khishen\Downloads\emphanet_reports_filtered.xlsx"

OUTPUT_FOLDER = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\emphanet_pdfs"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


# =========================
# LOAD DATA
# =========================
df = pd.read_excel(FILE_PATH)

# keep only KEEP rows
df = df[df["Decision"].str.upper() == "KEEP"]

pdf_links = df["pdf_link"].dropna().tolist()


# =========================
# CLEAN FILENAME
# =========================
def clean_name(name):
    name = name.split("?")[0]
    name = name.replace(".pdf", "")
    name = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
    return name.strip()[:180] + ".pdf"


# =========================
# DOWNLOAD FUNCTION
# =========================
def download_pdf(url, filename):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/pdf"
        }

        r = requests.get(
            url,
            stream=True,
            headers=headers,
            timeout=30,
            allow_redirects=True
        )

        content_type = r.headers.get("Content-Type", "")

        if "pdf" not in content_type.lower():
            print("⚠ Not a PDF:", url)
            return

        path = os.path.join(OUTPUT_FOLDER, filename)

        with open(path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        print("Downloaded ✔", filename)

    except Exception as e:
        print("Download error:", url, e)


# =========================
# MAIN LOOP
# =========================
for i, row in df.iterrows():
    url = row["pdf_link"]
    title = str(row.get("title", f"file_{i}"))

    try:
        print(f"\n[{i}] Downloading:", title)

        filename = clean_name(title + ".pdf")

        download_pdf(url, filename)

    except Exception as e:
        print("Error:", e)


print("\nDONE ✔ All KEEP PDFs downloaded")