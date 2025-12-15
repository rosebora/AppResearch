#!/usr/bin/env python3
import csv
import re
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

url = "https://appfigures.com/top-apps/ios-app-store/united-states/iphone/weather"

options = Options()
options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")  # 👈 attach to running Chrome

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()), options=options
)

try:
    driver.get(url)
    time.sleep(3)

    # Scroll to load more apps
    last_height = driver.execute_script("return document.body.scrollHeight")
    for _ in range(4):  # scroll a few times just in case
        driver.execute_script(
            'window.scrollTo({left: 0, top: document.body.scrollHeight, behavior: "smooth"});'
        )
        time.sleep(2)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

    page_source = driver.page_source
    soup = BeautifulSoup(page_source, "html.parser")

    pattern = re.compile(r"^\d+\s*\.\s*")
    app_names = []

    for a_tag in soup.find_all("a", href=True):
        text = a_tag.get_text(strip=True)
        if pattern.match(text):
            app_name = pattern.sub("", text)
            app_names.append(app_name)

    # Take the first 100 (since you're logged in now)
    app_names_free = app_names[:100]

    with open("weather2.csv", "w", newline="", encoding="utf-8") as csvfile:
        csv_writer = csv.writer(csvfile)
        csv_writer.writerow(["Rank", "App Name"])
        for idx, name in enumerate(app_names_free, start=1):
            csv_writer.writerow([idx, name])

    print(f"Exported {len(app_names_free)} app names to health_fitness.csv")

finally:
    driver.quit()
