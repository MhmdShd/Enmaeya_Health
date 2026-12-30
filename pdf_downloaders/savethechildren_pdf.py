import pandas as pd
import requests
import os
from urllib.parse import urljoin
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import time

# =====================
# CONFIG
# =====================
excel_path = r"C:\Users\FatimaAl-Khishen\Downloads\save_the_children_health_library_filtered.xlsx"
download_folder = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\savethechildren_pdfs"

os.makedirs(download_folder, exist_ok=True)

# =====================
# LOAD EXCEL
# =====================
df = pd.read_excel(excel_path)

# filter only KEEP
df_keep = df[df["Decision"].str.upper() == "KEEP"]

# =====================
# SELENIUM SETUP
# =====================
options = Options()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")

driver = webdriver.Chrome(options=options)

# =====================
# LOOP THROUGH LINKS
# =====================
for idx, row in df_keep.iterrows():
    page_url = row["link"]

    try:
        driver.get(page_url)
        time.sleep(3)

        # find <a> that contains /pdf/
        pdf_element = driver.find_element(By.XPATH, "//a[contains(@href, '/pdf/')]")
        pdf_href = pdf_element.get_attribute("href")

        # make full URL
        pdf_url = urljoin(page_url, pdf_href)

        print(f"[+] Downloading: {pdf_url}")

        # download PDF
        pdf_data = requests.get(pdf_url).content

        file_name = pdf_url.split("/")[-1]
        file_path = os.path.join(download_folder, file_name)

        with open(file_path, "wb") as f:
            f.write(pdf_data)

        print(f"[✔] Saved: {file_path}")

    except Exception as e:
        print(f"[X] Failed for {page_url} -> {e}")

driver.quit()