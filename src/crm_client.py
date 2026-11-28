
import os
import json
import requests
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("CRM_API_BASE_URL")
API_TOKEN = os.getenv("CRM_API_TOKEN")

if not API_BASE_URL or not API_TOKEN:
    raise ValueError("CRM_API_BASE_URL or CRM_API_TOKEN is missing from .env")

HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}


def get_all_accounts():
    """Download all CRM accounts."""
    all_accounts = []
    page = 1
    page_size = 50

    while True:
        response = requests.get(
            f"{API_BASE_URL}/accounts",
            headers=HEADERS,
            params={"page": page, "page_size": page_size},
            timeout=30
        )
        response.raise_for_status()

        result = response.json()
        accounts = result.get("data", [])

        if not accounts:
            break

        all_accounts.extend(accounts)

        if len(accounts) < page_size:
            break

        page += 1

    return all_accounts


def get_account(account_id):
    """Retrieve one account before making a change."""
    response = requests.get(
        f"{API_BASE_URL}/accounts/{account_id}",
        headers=HEADERS,
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def update_account(account_id, changes):
    """Update an existing CRM account."""
    if not changes:
        raise ValueError("No changes supplied.")

    response = requests.patch(
        f"{API_BASE_URL}/accounts/{account_id}",
        headers=HEADERS,
        json=changes,
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def create_account(account_data):
    """Create a new CRM account."""
    if not account_data.get("name"):
        raise ValueError("Account name is required.")

    response = requests.post(
        f"{API_BASE_URL}/accounts",
        headers=HEADERS,
        json=account_data,
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def download_accounts():
    """Save CRM accounts locally as JSON and CSV."""
    all_accounts = get_all_accounts()

    Path("data").mkdir(exist_ok=True)

    with open("data/crm_accounts.json", "w", encoding="utf-8") as file:
        json.dump(all_accounts, file, indent=4)

    df = pd.DataFrame(all_accounts)
    df.to_csv("data/crm_accounts.csv", index=False)

    print("CRM download complete!")
    print("Total accounts retrieved:", len(all_accounts))


if __name__ == "__main__":
    download_accounts()
