
import pandas as pd
from difflib import SequenceMatcher
from pathlib import Path
import json

DATA = Path("data")

website = pd.read_csv(
    DATA / "bellhaven_locations.csv",
    dtype=str,
    keep_default_na=False
)

crm = pd.read_csv(
    DATA / "crm_accounts.csv",
    dtype=str,
    keep_default_na=False
)

EXPECTED_PARENT = "Bellhaven Senior Living (Parent Account)"


def normalize(value):
    return "".join(
        c.lower() for c in str(value) if c.isalnum()
    )


def similarity(a, b):
    return SequenceMatcher(
        None, normalize(a), normalize(b)
    ).ratio()


results = []
used_accounts = set()

for _, location in website.iterrows():
    candidates = []

    for _, account in crm.iterrows():

        city_match = (
            normalize(location["city"]) ==
            normalize(account["billing_city"])
        )

        state_match = (
            normalize(location["state"]) ==
            normalize(account["billing_state"])
        )

        zip_match = (
            normalize(location["zip_code"]) ==
            normalize(account["billing_zip"])
        )

        street_score = similarity(
            location["address"],
            account["billing_street"]
        )

        name_score = similarity(
            location["name"],
            account["name"]
        )

        # Street address is important evidence.
        same_street = street_score >= 0.80

        # Only retain geographically credible candidates.
        if city_match and state_match and (
            same_street or (zip_match and name_score >= 0.85)
        ):

            score = (
                street_score * 0.45
                + name_score * 0.30
                + (0.10 if city_match else 0)
                + (0.05 if state_match else 0)
                + (0.10 if zip_match else 0)
            )

            candidates.append({
                "account": account,
                "score": score,
                "name_score": name_score,
                "street_score": street_score,
                "same_street": same_street
            })

    candidates.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    best = candidates[0] if candidates else None

    base = {
        "website_name": location["name"],
        "website_street": location["address"],
        "website_city": location["city"],
        "website_state": location["state"],
        "website_zip": location["zip_code"]
    }

    if best is None:
        results.append({
            **base,
            "classification": "No credible CRM candidate found",
            "candidate_accounts": "[]"
        })
        continue

    account = best["account"]
    account_id = account["account_id"]

    if not best["same_street"]:
        classification = "Possible name match - address verification needed"

    elif account_id in used_accounts:
        classification = "Possible duplicate mapping - review"

    else:
        used_accounts.add(account_id)

        if account["parent_name"] == EXPECTED_PARENT:
            if best["name_score"] >= 0.85:
                classification = "Strong location and name match"
            else:
                classification = "Same address - account name review"
        else:
            classification = "Same address - parent review"

    top_candidates = []

    for candidate in candidates[:3]:
        a = candidate["account"]

        top_candidates.append({
            "account_id": a["account_id"],
            "name": a["name"],
            "street": a["billing_street"],
            "city": a["billing_city"],
            "state": a["billing_state"],
            "zip": a["billing_zip"],
            "parent": a["parent_name"],
            "name_similarity": round(candidate["name_score"], 3),
            "street_similarity": round(candidate["street_score"], 3),
            "score": round(candidate["score"], 3)
        })

    results.append({
        **base,
        "crm_account_id": account_id,
        "crm_name": account["name"],
        "crm_street": account["billing_street"],
        "crm_city": account["billing_city"],
        "crm_state": account["billing_state"],
        "crm_zip": account["billing_zip"],
        "crm_parent": account["parent_name"],
        "lifetime_revenue": account["lifetime_revenue"],
        "outstanding_ar": account["outstanding_ar"],
        "classification": classification,
        "candidate_accounts": json.dumps(top_candidates)
    })


matches = pd.DataFrame(results)
matches.to_csv(DATA / "match_results.csv", index=False)

# Identify CRM accounts under Bellhaven that were not matched
# using sufficiently strong street-address evidence.
bellhaven_accounts = crm[
    crm["parent_name"].str.contains(
        "Bellhaven Senior Living",
        case=False,
        na=False
    )
]

unmatched = bellhaven_accounts[
    ~bellhaven_accounts["account_id"].isin(used_accounts)
].copy()

unmatched.to_csv(
    DATA / "unmatched_bellhaven_crm_accounts.csv",
    index=False
)

print("\nAddress-aware matching complete!")
print("Website locations:", len(website))

print("\nClassification summary:")
print(matches["classification"].value_counts().to_string())

print(
    "\nUnmatched CRM accounts under Bellhaven parent:",
    len(unmatched)
)

print("\nFiles saved:")
print("data/match_results.csv")
print("data/unmatched_bellhaven_crm_accounts.csv")
