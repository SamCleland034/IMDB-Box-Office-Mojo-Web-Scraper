from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
import time
from ast import literal_eval
import random

# --- Scrape Basic Info using BeautifulSoup instead of Selenium ---

from bs4 import BeautifulSoup
import requests
import os
import pandas as pd

ids = pd.read_csv('imdb_ids.csv')
# Load the initial values from imdb_scraped_data.csv if it exists, otherwise create an empty DataFrame

csv_path = 'imdb_scraped_data.csv'
columns = [
    "ID",
    "Title",
    "Year",
    "Voter Count",
    "Rating",
    "Director",
    "Top Cast",
    "AI Summary",
    "Tags",
    "Featured Reviews",
]

import os

csv_path = 'imdb_scraped_data_with_id.csv'
start_idx = 0
if os.path.exists(csv_path):
    done_df = pd.read_csv(csv_path)
    done_ids = set(done_df['Title']) if 'Title' in done_df.columns else set()
    # Assuming each imdb_id corresponds uniquely to Title column in scraped csv
    ids_to_scrape = []
    for i, id in enumerate(ids['imdb_id']):
        title = None
        # Try extracting movie title for comparison (optional: can just use ordering)
        ids_to_scrape.append(id)
        if done_df.shape[0] > i:
            continue
        else:
            start_idx = i
            break
    else:
        # If all ids done, nothing to scrape
        ids_to_scrape = []
else:
    ids_to_scrape = ids['imdb_id']
    start_idx = 0

for id in ids['imdb_id'][start_idx:]:

    print(f'Running scraping for movie id: {id}')
    movie_url = "https://www.imdb.com/title/" + id
    headers = { "Accept-Language": "en-US,en;q=0.5", "User-Agent": "Mozilla/5.0" }
    response = requests.get(movie_url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    # Title
    title_tag = soup.find("h1")
    title = title_tag.text.strip() if title_tag else "N/A"

    # Year, Parent Discretion, Run Time
    year_tag = soup.find("ul", class_="ipc-inline-list ipc-inline-list--show-dividers sc-16bda17f-3 hWEpYq baseAlt baseAlt")
    year = "N/A"
    parental_discretion = "N/A"
    run_time = "N/A"

    if year_tag:
        values = year_tag.find_all('a', class_="ipc-link ipc-link--baseAlt ipc-link--inherit-color")
        length = len(values) - 1
        print(length)
        if(length > -1):
            if length > 2:
                year = values[length - 2].text.strip()
                parental_discretion = values[length - 1].text.strip()
                run_time = values[length].text.strip()
            elif length < 2 & length != -1:
                year = values[length].text.strip()
            else:
                year = values[length - 1].text.strip()
                run_time = values[length].text.strip()

    # Rating
    rating_tag = soup.find("span", class_="sc-4dc495c1-1 lbQcRY")
    rating = rating_tag.text.strip() if rating_tag else "N/A"

    # Vote Count
    vote_tag = soup.find("div", class_="sc-5cc72d56-1 iIXCRw")
    vote_count = 0
    if vote_tag:
        vote_count_tag = vote_tag.find("span", class_="vote-count")
        vote_count = vote_count_tag.text.strip()

    #Genres

    # Director
    try:
        ul = soup.find('div', class_="sc-14a487d5-11 gFSFjL")
        if ul is None:
            ul = soup.find('div', class_="sc-af040695-3 dUiZpV")
        if ul:
            directors = [director.text.strip() for director in ul.find_all("a", href=lambda href: href and "/name" in href and "/?ref_=tt_ov_1" in href)]
            writers = [writer.text.strip() for writer in ul.find_all("a", href=lambda href: href and "/name" in href and "/?ref_=tt_ov_2" in href)]
            top_cast = [star.text.strip() for star in ul.find_all("a", href=lambda href: href and "/name" in href and "/?ref_=tt_ov_3" in href)]
        else:
            directors = []
            writers = []
            top_cast = []
            
    except Exception as e:
        print(e)
        directors = []
        writers = []
        top_cast = []
    '''director = "N/A"
    director_section = soup.find("a", class_="ipc-metadata-list-item__list-content-item ipc-metadata-list-item__list-content-item--link")
    if director_section:
        director = director_section.text.strip()

    # --- Scrape Top Cast with BeautifulSoup ---


    top_cast = []
    try:
        cast_section = soup.find_all("ul", class_="ipc-inline-list ipc-inline-list--show-dividers ipc-inline-list--inline ipc-metadata-list-item__list-content baseAlt")
        for actor in cast_section[len(cast_section) - 2].find_all("a"):
            top_cast.append(actor.text.strip())'''

    # AI Summary
    try:
        summary = soup.find("div", class_="AIReviewSummary_container__grmY3")
        text_sum = summary.find('div', class_="ipc-html-content-inner-div").text.strip()
    except Exception as e:
        text_sum = ""


    # --- Tags with sentiment (positive / neutral / negative) ---
    try:
        tags_container = soup.find_all("div", class_="AIReviewSummary_container__grmY3")[1]
        tags = {}

        for chip in tags_container.find_all("button", {"data-testid": lambda x: x and x.startswith("theme-chip-")}):
            # 1. Get the tag name
            text_span = chip.find("span", class_="ipc-chip__text")
            if not text_span:
                continue
            tag_name = text_span.get_text(strip=True)

            # 2. Get sentiment from aria-label (most reliable)
            aria_label = chip.get("aria-label", "")
            if "positive sentiment" in aria_label:
                sentiment = "positive"
            elif "negative sentiment" in aria_label:
                sentiment = "negative"
            elif "neutral sentiment" in aria_label:
                sentiment = "neutral"
            else:
                # Fallback: check SVG icon class
                icon = chip.find("svg", class_=lambda c: c and "ipc-icon--theme-" in " ".join(c))
                if icon:
                    classes = " ".join(icon.get("class", []))
                    if "theme-positive" in classes:
                        sentiment = "positive"
                    elif "theme-negative" in classes:
                        sentiment = "negative"
                    else:
                        sentiment = "neutral"
                else:
                    sentiment = "unknown"

            tags[tag_name] = sentiment
    except Exception as e:
        print(f"Exception occurred: {e}")
        tags = {}
    # Featured Reviews with Ratings
    try:
        reviews = soup.find("div", class_="ipc-sub-grid ipc-sub-grid--page-span-2 ipc-sub-grid--nowrap ipc-shoveler__grid")
        featured_reviews = [{"Rating": rating.text.strip(), "Review": review.text.strip()}\
                    for rating, review in zip(reviews.find_all("span", class_="ipc-rating-star--rating"),\
                                                            reviews.find_all("div", class_="ipc-html-content-inner-div"))]
    except Exception as e:
        featured_reviews = []

    # Aggregate all relevant information into a dictionary
    data = {
        'ID': id,
        "Title": title,
        "Year": year,
        "Voter Count": vote_count,
        "Rating": rating,
        "Directors": directors,
        "Writers": writers,
        "Top Cast": top_cast,
        "AI Summary": text_sum,
        "Tags": tags,
        "Featured Reviews": featured_reviews
    }

    # Since some fields (like tags, featured_reviews) are dicts/lists, convert to strings for CSV
    data_for_df = data.copy()
    data_for_df["Tags"] = str(tags)
    data_for_df["Featured Reviews"] = str(featured_reviews)
    df = pd.DataFrame([data_for_df])
    df.to_csv(csv_path, mode='a', header=False if os.path.exists(csv_path) else True, index=False)

    sleep_duration = random.randint(1, 10)
    print(f"Sleeping for {sleep_duration} seconds to avoid detection...")
    time.sleep(sleep_duration)


# Create a single-row DataFrame and save to CSV
df.to_csv(csv_path, index=False)
print("Data saved to imdb_scraped_data.csv")


