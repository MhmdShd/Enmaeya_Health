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
FILE_PATH = r"C:\Users\FatimaAl-Khishen\Downloads\arabbarometer_publications_filtered.xlsx"

OUTPUT_FOLDER = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\arabbarometer_pdfs"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


# =========================
# LOAD EXCEL
# =========================
df = pd.read_excel(FILE_PATH)
links = df["link"].dropna().tolist()


# =========================
# DRIVER (for HTML pages only)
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
# SAFE PDF DOWNLOAD
# =========================
def download_pdf(url, filename):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8"
        }

        r = requests.get(
            url,
            stream=True,
            headers=headers,
            timeout=30,
            allow_redirects=True
        )

        content_type = r.headers.get("Content-Type", "")

        # reject non-pdf responses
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
for i, url in enumerate(links, start=1):

    try:
        print(f"\n[{i}/{len(links)}] Processing:", url)

        # =========================
        # CASE 1: direct PDF link
        # =========================
        if ".pdf" in url.lower():
            filename = clean_name(url.split("/")[-1])
            download_pdf(url, filename)
            continue

        # =========================
        # CASE 2: HTML page
        # =========================
        driver.get(url)
        time.sleep(4)

        soup = BeautifulSoup(driver.page_source, "html.parser")

        pdf_links = []

        # 1. download-wrapper (main case)
        wrapper = soup.select_one("div.download-wrapper")
        if wrapper:
            for a in wrapper.select("a[href]"):
                href = a["href"]
                if ".pdf" in href.lower():
                    if href.startswith("/"):
                        href = "https://www.arabbarometer.org" + href
                    pdf_links.append(href)

        # 2. fallback: any pdf in page
        if not pdf_links:
            for a in soup.select("a[href*='.pdf']"):
                href = a["href"]
                if href.startswith("/"):
                    href = "https://www.arabbarometer.org" + href
                pdf_links.append(href)

        # =========================
        # DOWNLOAD ALL PDFs
        # =========================
        if pdf_links:
            for j, pdf in enumerate(set(pdf_links)):
                filename = clean_name(f"{i}_{j}_{pdf.split('/')[-1]}")
                download_pdf(pdf, filename)
        else:
            print("⚠ No PDF found")

    except Exception as e:
        print("Error:", url, e)


driver.quit()

print("\nDONE ✔ All PDFs downloaded successfully")