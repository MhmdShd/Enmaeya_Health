import os
import re
import time
import pandas as pd
import requests

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

excel_file = r"C:\Users\FatimaAl-Khishen\Downloads\weforum_publications_filtered.xlsx"
download_folder = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\weforum_pdfs"

os.makedirs(download_folder, exist_ok=True)

df = pd.read_excel(excel_file)

chrome_options = Options()
chrome_options.add_argument("--start-maximized")

driver = webdriver.Chrome(options=chrome_options)

for _, row in df.iterrows():

    if str(row["Decision"]).strip().upper() != "KEEP":
        continue

    page_url = row["link"]

    try:
        print(f"\nOpening: {page_url}")

        driver.get(page_url)

        time.sleep(3)

        pdf_button = driver.find_element(
            By.CSS_SELECTOR,
            "div.report__download a"
        )

        pdf_url = pdf_button.get_attribute("href")

        if not pdf_url:
            print("No PDF found")
            continue

        print("PDF:", pdf_url)

        response = requests.get(
            pdf_url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=60
        )

        response.raise_for_status()

        filename = pdf_url.split("/")[-1]

        filename = re.sub(r'[<>:"/\\\\|?*]', "_", filename)

        filepath = os.path.join(download_folder, filename)

        with open(filepath, "wb") as f:
            f.write(response.content)

        print(f"Saved: {filename}")

    except Exception as e:
        print(f"Failed: {page_url}")
        print(e)

driver.quit()

print("Done")