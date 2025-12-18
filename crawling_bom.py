import requests
from bs4 import BeautifulSoup
import random
import time
import re
import pandas as pd
import numpy as np
import os

from pandas.errors import OutOfBoundsDatetime

   
def clean_text(s):
    # keep numbers, letters, hyphens, and parenthesis only
    s = s.replace('See full company information', '')
    s = s.replace("(Wide)", '')
    s = re.sub(r'\s{2,}', ' ', s)
    return re.sub(r'[^A-Za-z0-9\-\(\)]', '', s).strip()

def try_parse_date(s, year=2025):

    try:
        # If there's no year, append default year
        if s and re.match(r"[A-Za-z]+\s+\d{1,2}$", s):
            s = f"{s}, {year}"
        return pd.to_datetime(s, errors="coerce")
    except OutOfBoundsDatetime:
        return pd.NaT
    
home_path = os.getcwd()
debugging = True
if debugging:
    home_path += '/Crawling Lab'
ids = pd.read_csv(f'{home_path}/imdb_ids.csv')
#ids = pd.read_csv(f'{home_path}/Crawling Lab/imdb_ids.csv')

# Load the initial values from imdb_scraped_data.csv if it exists, otherwise create an empty DataFrame
#csv_path = f'{home_path}/Crawling Lab/box_office_mojo_data.csv'
#csv_path2 = f'{home_path}/Crawling Lab/box_office_mojo_daily_data.csv'
#csv_path3 = f'{home_path}/Crawling Lab/box_office_mojo_misc_data.csv'
#csv_path4 = f'{home_path}/Crawling Lab/box_office_mojo_cat_misc_data.csv'
csv_path = f'{home_path}/box_office_mojo_data.csv'
csv_path2 = f'{home_path}/box_office_mojo_daily_data.csv'
csv_path3 = f'{home_path}/box_office_mojo_misc_data.csv'
csv_path4 = f'{home_path}/box_office_mojo_cat_misc_data.csv'

start_idx = 0

initial_cat_columns = set([column.strip() for column in pd.read_csv(csv_path).columns]) if os.path.exists(csv_path) else set()
initial_daily_columns = set([column.strip() for column in pd.read_csv(csv_path2).columns]) if os.path.exists(csv_path2) else set()

print(f'Initial Columns Categorical = {initial_cat_columns}\n Initial Columns Daily = {initial_daily_columns}')
# Determine IDs already processed by checking main and misc CSVs
done_ids = set()

if os.path.exists(csv_path):
    done_df = pd.read_csv(csv_path)
    # Prefer IMDB id if available, else Title
    if 'imdb_id' in done_df.columns:
        done_ids.update(done_df['imdb_id'])
    elif 'Title' in done_df.columns:
        done_ids.update(done_df['Title'])

if os.path.exists(csv_path3):
    # Box Office Mojo "misc" CSV contains varying columns: possibly multiple header rows, 
    # and the ID column can appear in different positions due to per-row header saving.
    ids_found = set()
    with open(csv_path3, 'r', encoding='utf-8') as f:
        for line in f:
            # Remove newline and leading/trailing spaces
            fields = [x.strip() for x in line.strip().split(',')]
            # Check if this is a header row (look for column names)
            if any(x.lower() in ("imdb_id", "id") for x in fields):
                continue  # skip headers; data rows will also have fields
            # Try to find imdb id in fields, which may be in any column
            for val in fields:
                # Only match valid imdb ID pattern (case-insensitive)
                if re.fullmatch(r"tt\d{7,9}", val.strip(), re.IGNORECASE):
                    ids_found.add(val.strip())
                    break  # One id per row is enough
    done_ids.update(ids_found)

# Build ids_to_scrape as those in ids.csv but not already done
ids_list = list(ids['imdb_id'])
ids_to_scrape = []
start_idx = 0
for i, imdbid in enumerate(ids_list):
    if str(imdbid) not in done_ids:
        ids_to_scrape.append(imdbid)
        start_idx = i
        break
else:
    # If all ids done, nothing to scrape
    ids_to_scrape = []

if not (os.path.exists(csv_path) or os.path.exists(csv_path3)):
    # If neither file exists, scrape all from start
    ids_to_scrape = ids['imdb_id']
    start_idx = 0

for id in ids['imdb_id'][start_idx:]:
    different_fields = False
    different_cat_fields = False
    print(f'Movie ID: {id}')
    movie_url = f"https://www.boxofficemojo.com/title/{id}/"
    headers = { "Accept-Language": "en-US,en;q=0.5", "User-Agent": "Mozilla/5.0" }
    response = requests.get(movie_url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    # Find the "Domestic" release link in the table and fetch that page
    domestic_link = None
    table = soup.find("table", class_="a-bordered a-horizontal-stripes a-size-base-plus")

    if table:
        found_domestic_link = False
        for index, row in enumerate(table.find_all("tr")):
            cols_th = row.find_all("th")
            cols_td = row.find_all("td")
            cols = cols_td if cols_td else cols_th
            if cols:
                area = cols[0].get_text(strip=True)
                # Handle case where "Release Group" is on the page
                if area == "Release Group":
                    correct_row = table.find_all('tr')[1]
                    link_tag = correct_row.find("a", href=True)
                    if link_tag and "/releasegroup/" in link_tag['href']:
                        # Click the "Original Release" link
                        original_release_url = f"https://www.boxofficemojo.com{link_tag['href']}"
                        original_release_resp = requests.get(original_release_url, headers=headers)
                        original_release_soup = BeautifulSoup(original_release_resp.text, "html.parser")
                        original_table = original_release_soup.find("table", class_="a-bordered a-horizontal-stripes mojo-table releases-by-region")
                        # Now, within the original_release_table, look for "Domestic"
                        if original_table:
                             domestic = original_table.find_all("tr")[2].find('a', href=True)
                             if domestic and "/release/" in domestic['href']:
                                 domestic_link = domestic['href']
                                 found_domestic_link = True
                                 break
                               # domestic_url = f"https://www.boxofficemojo.com{link_tag['href']}"
                               # domestic_resp = requests.get(domestic_url, headers=headers)
                                #domestic_soup = BeautifulSoup(domestic_resp.text, "html.parser")
                                #domestic_table = domestic_soup.find("table", class_="a-bordered a-horizontal-stripes a-size-base a-span12 mojo-body-table mojo-table-annotated scrolling-data-table")
                                        
                          # Break the Release Group row
                elif area == "Domestic":
                    link_tag = cols[0].find("a", href=True)
                    if link_tag and link_tag["href"].startswith("/release/"):
                        domestic_link = link_tag["href"]
                        found_domestic_link = True
                    break
        # Safety check: if no Domestic link found after "Release Group", it will fallback as before

    if domestic_link:
        release_url = f"https://www.boxofficemojo.com{domestic_link}"
        release_resp = requests.get(release_url, headers=headers)
        release_soup = BeautifulSoup(release_resp.text, "html.parser")
    else:
        print("No domestic release link found.")
        sleep_duration = random.randint(1, 10)
        print(f"Sleeping for {sleep_duration} seconds to avoid detection...")
        time.sleep(sleep_duration)
        continue

    table = release_soup.find("div", class_="a-section a-spacing-none mojo-summary-values mojo-hidden-from-mobile")
    categories = table.find_all("div", class_="a-section a-spacing-none")

    category_map = {
        clean_text(category.find_all("span")[0].text.strip()):
            clean_text(category.find_all("span")[1].text.strip())
        for category in categories[:-1]
    }
    if (not initial_cat_columns):
        initial_cat_columns = set(category_map.keys())
# Else if daily_map keys don't match the initial columns, create another csv path
    elif set(category_map.keys()) != initial_cat_columns:
        different_cat_fields = True
    
    gross_stats = release_soup.find("div", class_='a-section a-spacing-none mojo-performance-summary-table')
    stats = gross_stats.find_all('div', class_="a-section a-spacing-none")
    metrics = {re.sub(r'[^a-zA-Z]', '', category.find_all("span")[0].text.strip()): re.sub(r'[^0-9.]', '', category.find_all("span")[2].text.strip()) for category in stats}
    
    try:
        table = release_soup.find("div", id = 'table') 
        daily_table = table if table is not None else release_soup.find('div', class_= "a-section mojo-h-scroll")
        columns = daily_table.find('tr')
        daily_map = {column.text.strip(): [] for column in columns.find_all(['span','a'])[1:] if column and column.text.strip()}
            # If this is the first iteration, set initial columns to daily_map
        if isinstance(initial_daily_columns, set) and len(initial_daily_columns) == 0:
            initial_daily_columns = set(daily_map.keys())
        # Else if daily_map keys don't match the initial columns, create another csv path
        elif not (set(daily_map.keys()) == initial_daily_columns and len(daily_map.keys()) == len(initial_daily_columns)):
            print(f'Different fields for movie {id} adding to misc file...')
            different_fields = True

        for tr in daily_table.find_all('tr')[1:]:
            for value, key in zip(tr.find_all('td')[0:], daily_map.keys()):
                daily_map[key].append(value.text.strip())
    except Exception as e:
        import sys
        exc_type, exc_obj, exc_tb = sys.exc_info()
        print(f"Exception occurred: {e} (line {exc_tb.tb_lineno})")
        # Create an initial empty dictionary with blank values (empty lists) based on initial_daily_columns
        daily_map = {col: [] for col in initial_daily_columns}

    combined_map = {}
    if isinstance(category_map, dict):
        combined_map.update(category_map)
    if isinstance(metrics, dict):
        combined_map.update(metrics)
    # Convert category_map to a single flat dictionary and make into a DataFrame
    flat_info = {}
    for key, value in combined_map.items():
        flat_info[key] = value
    category_df = pd.DataFrame([flat_info])

    # Convert daily_map to a DataFrame after ensuring consistent lengths per column
    max_len = max(len(v) for v in daily_map.values()) if daily_map else 0
    for k in daily_map:
        if len(daily_map[k]) < max_len:
            daily_map[k] += [None] * (max_len - len(daily_map[k]))

    daily_df = pd.DataFrame(daily_map)
    # Convert 'Date' column in daily_df to datetime
    if "Date" in daily_df.columns:
        # Try to infer year intelligently, but if year is missing, set a default, e.g., 2025
        # This will work for dates like "Sep 12"
    
        category_df['ID'] = id
        category_df.fillna(np.nan, inplace=True)
        category_df['Genres'] = category_df['Genres'].str.replace('\n', ' ')
        if not different_cat_fields:
            category_df.to_csv(csv_path, mode= 'a' if os.path.exists(csv_path) else 'w', index=False, header=False if os.path.exists(csv_path) else True)

        else:
            category_df.to_csv(csv_path4, mode= 'a' if os.path.exists(csv_path4) else 'w', index=False, header=True if os.path.exists(csv_path4) else True)

        daily_df["Date"] = daily_df["Date"].apply(lambda x: try_parse_date(x))
        daily_df.set_index('Date', inplace=True)
        daily_df['ID'] = id
        daily_df.fillna(np.nan, inplace=True)
        if not different_fields:
            daily_df.to_csv(csv_path2, mode= 'a' if os.path.exists(csv_path2) else 'w', index=True, header = False if os.path.exists(csv_path2) else True)
        
        else:
            daily_df.to_csv(csv_path3, mode= 'a' if os.path.exists(csv_path3) else 'w', index=True, header = True if os.path.exists(csv_path3) else True)

        sleep_duration = random.randint(1, 10)
        print(f"Sleeping for {sleep_duration} seconds to avoid detection...")
        time.sleep(sleep_duration)
        del daily_df
        del category_df