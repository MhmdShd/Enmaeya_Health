import os
import time
import pandas as pd
import requests

from bs4 import BeautifulSoup

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options


# =========================
# INPUT / OUTPUT
# =========================
FILE_PATH = r"C:\Users\FatimaAl-Khishen\Downloads\hrw_publications_filtered.xlsx"

OUTPUT_FOLDER = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\hrw_pdfs"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


# =========================
# LOAD DATA
# =========================
df = pd.read_excel(FILE_PATH)

df = df[df["Decision"].str.upper() == "KEEP"]

links = df["link"].dropna().tolist()


# =========================
# DRIVER SETUP
# =========================
options = Options()
# options.add_argument("--headless=new")
options.add_argument("--start-maximized")

driver = webdriver.Chrome(options=options)


# =========================
# CLEAN FILE NAME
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
            print("⚠ Not PDF:", url)
            return

        path = os.path.join(OUTPUT_FOLDER, filename)

        with open(path, "wb") as f:
            for chunk in r.iter_content(8192):
                if chunk:
                    f.write(chunk)

        print("Downloaded ✔", filename)

    except Exception as e:
        print("Download error:", url, e)


# =========================
# MAIN LOOP
# =========================
for i, row in df.iterrows():

    url = row["link"]
    title = str(row.get("title", f"file_{i}"))

    try:
        print(f"\n[{i}] Processing:", title)

        driver.get(url)
        time.sleep(4)

        soup = BeautifulSoup(driver.page_source, "html.parser")

        pdf_links = []

        # =========================
        # MAIN BLOCK (HRW DOWNLOAD MENU)
        # =========================
        download_block = soup.select_one("div.multi-header-bar__downloads")

        if download_block:
            for a in download_block.select("a[href]"):
                href = a["href"]

                if ".pdf" in href.lower():
                    if href.startswith("/"):
                        href = "https://www.hrw.org" + href

                    pdf_links.append(href)

        # =========================
        # FALLBACK: any pdf on page
        # =========================
        if not pdf_links:
            for a in soup.select("a[href*='.pdf']"):
                href = a["href"]

                if href.startswith("/"):
                    href = "https://www.hrw.org" + href

                pdf_links.append(href)

        # =========================
        # DOWNLOAD
        # =========================
        if pdf_links:
            for j, pdf in enumerate(set(pdf_links)):
                filename = clean_name(f"{i}_{j}_{title}")
                download_pdf(pdf, filename)
        else:
            print("⚠ No PDF found")

    except Exception as e:
        print("Error:", url, e)


driver.quit()

print("\nDONE ✔ HRW PDFs downloaded")