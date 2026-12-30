import pandas as pd
import os
import re
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Excel file
excel_file = r"C:\Users\FatimaAl-Khishen\Downloads\iom_publications_filtered.xlsx"

# Download folder
download_dir = r"C:\Users\FatimaAl-Khishen\OneDrive - Hariri Foundation\Desktop\Enmaeya\health\iom_pdfs"

os.makedirs(download_dir, exist_ok=True)

# Read Excel
df = pd.read_excel(excel_file)

# Keep only KEEP records
df = df[df["Decision"].astype(str).str.upper().str.contains("KEEP", na=False)]

print(f"Found {len(df)} records")

# Chrome options
options = Options()

prefs = {
    "download.default_directory": download_dir,
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "plugins.always_open_pdf_externally": True,
}

options.add_experimental_option("prefs", prefs)

driver = webdriver.Chrome(options=options)

wait = WebDriverWait(driver, 20)

for idx, row in df.iterrows():

    title = str(row["title"])
    page_url = str(row["link"])

    try:
        print(f"\nOpening: {title}")

        driver.get(page_url)

        pdf_element = wait.until(
            EC.presence_of_element_located(
                (By.XPATH, "//a[contains(@href,'.pdf')]")
            )
        )

        pdf_url = pdf_element.get_attribute("href")

        print(f"PDF found: {pdf_url}")

        driver.execute_script(
            "window.open(arguments[0]);",
            pdf_url
        )

        time.sleep(8)

        print("Downloaded")

    except Exception as e:
        print(f"FAILED: {title}")
        print(e)

driver.quit()

print("\nDONE")