import requests
import time
import pandas as pd
import csv
import json

INPUT = 'quantum_authors.csv'
OUTPUT = 'quantum_author_affiliations.csv'

CURRENT_YEAR = 2025

OPENALEX_DOMAIN = 'https://api.openalex.org'

##################################################
# OpenAlex API Helpers
##################################################

def openalex_get(url: str, params: dict = None, timeout: int = 1) -> dict:
    '''
    get OpenAlex data, decode json, and be polite
    '''
    headers = {
        'Accept': "application/json",
        "User-Agent": "quantumrankings/0.1 (contact: harivardhineedi@gmail.com)"
    }
    try:
        r = requests.get(url, params=params, headers=headers, timeout=timeout)
        r.raise_for_status()
    except Exception as e:
        print(e)
        return None
    return r.json()

def fetch_author_by_orcid(orcid_url: str) -> dict:
    data = openalex_get(f"{OPENALEX_DOMAIN}/authors/{orcid_url}")
    if data == None:
        return None # Faculty not found
    return data

def fetch_author_by_name(name: str) -> dict:
    data = openalex_get(f"{OPENALEX_DOMAIN}/authors", params={"search": name})
    if data == None:
        return None # Faculty not found
    for i, result in enumerate(data['results']):
        for j, topic in enumerate(result['topics']):
            if 'quantum' in topic['display_name'].lower():
                return data['results'][i]
    
    return None # Faculty not found

def get_author_affiliations(author_data: dict) -> list[str]:
    affiliations = author_data['affiliations']

    # Find most recent affiliation year and number of years
    most_recent_year = 0
    number_of_years = 0

    for i, affiliation in enumerate(affiliations):
        if affiliation['years'][0] > most_recent_year:
            most_recent_year = affiliation['years'][0]
            number_of_years = len(affiliation['years'])
        if affiliation['years'][0] == most_recent_year and len(affiliation['years']) >= number_of_years:
            number_of_years = len(affiliation['years'])
    
    if most_recent_year < CURRENT_YEAR - 2: # If most recent affiliation is too old, exclude this person
        return []
    
    # Find all affiliations in the most recent year
    #   - If any affiliation is a company, exclude this person
    
    relevant_affiliations = []

    for i, affiliation in enumerate(affiliations):
        if affiliation['years'][0] != most_recent_year:
            continue
        if len(affiliation['years']) != number_of_years:
            continue
        if affiliation['institution']['type'] == 'company':
            return []
        if affiliation['institution']['type'] == 'facility':
            continue
        relevant_affiliations.append([affiliation['institution']['display_name'], affiliation['institution']['country_code']])
    
    return relevant_affiliations



if __name__ == "__main__":
    df = pd.read_csv(INPUT, dtype={"orcid": str}, keep_default_na=False)

    

    for row in df.itertuples(index=False):
        name = row.authorName
        orcid = row.orcid

        print(name, orcid)

        if not name or pd.isna(name):
            continue

        author_data = None

        if pd.notna(orcid) and orcid:
            author_data = fetch_author_by_orcid(orcid)
        
        if author_data == None:
            author_data = fetch_author_by_name(name)

        if author_data == None:
            continue

        affiliations = get_author_affiliations(author_data)

        print(affiliations)

        if not affiliations:
            print(2)
            continue

        new_row = [name, json.dumps(affiliations), orcid]

        with open(OUTPUT, "a", newline="", encoding="utf-8") as f:

            writer = csv.writer(f)

            writer.writerow(new_row)


