
import csv
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://analyst-assessment-production.up.railway.app"
HOME_URL = BASE_URL + "/"
DIRECTORY_URL = BASE_URL + "/communities"

HEADERS = {
    "User-Agent": "Mozilla/5.0 BellhavenAssignmentScraper/1.0"
}

OUTPUT_FILE = Path(__file__).resolve().parent.parent / "data" / "bellhaven_locations.csv"


def get_soup(url):
    """Download a webpage and return its BeautifulSoup object."""
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def is_community_url(url):
    """Identify individual community detail pages."""
    path = urlparse(url).path.rstrip("/")
    return path.startswith("/communities/") and path != "/communities"


def find_community_links(soup):
    """Find links to individual community pages."""
    links = set()

    for anchor in soup.find_all("a", href=True):
        full_url = urljoin(BASE_URL, anchor["href"])

        if is_community_url(full_url):
            links.add(full_url)

    return links


def get_all_community_urls():
    """Collect community URLs from the homepage and all directory pages."""
    community_urls = set()

    # Include communities featured on the homepage.
    home_soup = get_soup(HOME_URL)
    community_urls.update(find_community_links(home_soup))

    # Visit every directory page using its Next link.
    next_url = DIRECTORY_URL
    visited_pages = set()

    while next_url and next_url not in visited_pages:
        visited_pages.add(next_url)

        print(f"Reading directory: {next_url}")
        soup = get_soup(next_url)

        community_urls.update(find_community_links(soup))

        next_url = None

        for anchor in soup.find_all("a", href=True):
            if "next" in anchor.get_text(" ", strip=True).lower():
                next_url = urljoin(BASE_URL, anchor["href"])
                break

    return sorted(community_urls)


def extract_location(url):
    """Extract community information from its detail page."""
    soup = get_soup(url)

    heading = soup.find("h1")
    name = heading.get_text(" ", strip=True) if heading else ""

    # Extract readable text while preserving line boundaries.
    text = soup.get_text("\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    address = ""
    city = ""
    state = ""
    zip_code = ""
    care_offerings = ""

    try:
        address_index = lines.index("Address")
        address = lines[address_index + 1]

        city_state_zip = lines[address_index + 2]

        match = re.match(
            r"^(.*?),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)$",
            city_state_zip
        )

        if match:
            city = match.group(1)
            state = match.group(2)
            zip_code = match.group(3)

        care_index = lines.index("Care Offerings")
        administrator_index = lines.index("Administrator")

        care_offerings = " ".join(
            lines[care_index + 1:administrator_index]
        )

    except (ValueError, IndexError) as error:
        print(f"Warning: Could not fully parse {url}: {error}")

    return {
        "name": name,
        "address": address,
        "city": city,
        "state": state,
        "zip_code": zip_code,
        "care_offerings": care_offerings,
        "source_url": url
    }


def main():
    print("Starting Bellhaven website scraper...\n")

    urls = get_all_community_urls()
    print(f"\nFound {len(urls)} community pages.\n")

    locations = []

    for number, url in enumerate(urls, start=1):
        try:
            print(f"Scraping {number}/{len(urls)}: {url}")

            location = extract_location(url)
            locations.append(location)

            time.sleep(0.3)

        except requests.RequestException as error:
            print(f"Request failed for {url}: {error}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "name",
        "address",
        "city",
        "state",
        "zip_code",
        "care_offerings",
        "source_url"
    ]

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(locations)

    print("\nScraping completed!")
    print(f"Communities saved: {len(locations)}")
    print(f"Output file: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
