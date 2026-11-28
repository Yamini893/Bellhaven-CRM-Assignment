import csv
import json
from pathlib import Path
from datetime import datetime, timezone

from crm_client import get_account, get_all_accounts, update_account, create_account

ROOT = Path(__file__).resolve().parent.parent
DECISIONS_FILE = ROOT / "data" / "review_decisions.json"
EXECUTION_FILE = ROOT / "data" / "execution_log.json"

BELLHAVEN_PARENT_ID = "0015QAPLGS3FVYEEEM"

CARE_TYPE_MAP = {
    "Assisted Living": "Assisted Living",
    "Short-Term Rehabilitation & Nursing": "Skilled Nursing",
    "Memory Support": "Memory Care",
    "Assisted Living Memory Support": "Assisted Living",
}


def read_json(path):
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def log_execution(proposal, status, details):
    log = read_json(EXECUTION_FILE)
    log.setdefault("executions", [])
    log["executions"].append({
        "proposal_id": proposal["proposal_id"],
        "action": proposal["proposed_action"],
        "status": status,
        "details": details,
        "timestamp": datetime.now(timezone.utc).isoformat()
    })
    save_json(EXECUTION_FILE, log)


def approved(proposal_id):
    decisions = read_json(DECISIONS_FILE).get("decisions", [])
    return any(
        d.get("proposal_id") == proposal_id
        and d.get("decision") == "Approved"
        for d in decisions
    )


def already_executed(proposal_id):
    executions = read_json(EXECUTION_FILE).get("executions", [])
    return any(e.get("proposal_id") == proposal_id for e in executions)


def clean(value):
    return str(value or "").strip().lower()


def verify_address(account, proposal):
    checks = [
        ("billing_street", "crm_street"),
        ("billing_city", "crm_city"),
        ("billing_state", "crm_state"),
        ("billing_zip", "crm_zip"),
    ]
    for current_field, expected_field in checks:
        expected = proposal.get(expected_field)
        if expected and clean(account.get(current_field)) != clean(expected):
            raise ValueError(
                f"CRM {current_field} changed since review. "
                "Execution stopped for safety."
            )



def make_new_account(proposal):
    name = proposal.get("website_name", "").strip()

    # Retrieve the care offering from the original website CSV.
    locations_file = ROOT / "data" / "bellhaven_locations.csv"
    offering = ""

    with open(locations_file, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if clean(row.get("name")) == clean(name):
                offering = row.get("care_offerings", "").strip()
                break

    care_type = CARE_TYPE_MAP.get(offering)

    if not name:
        raise ValueError("Website account name is missing.")
    if not care_type:
        raise ValueError(
            f"Care type needs manual confirmation: {offering}"
        )

    # Check the latest CRM accounts before creating anything.
    accounts = get_all_accounts()

    for account in accounts:
        same_address = (
            clean(account.get("billing_street")) == clean(proposal.get("website_street"))
            and clean(account.get("billing_city")) == clean(proposal.get("website_city"))
            and clean(account.get("billing_state")) == clean(proposal.get("website_state"))
            and clean(account.get("billing_zip")) == clean(proposal.get("website_zip"))
        )

        if same_address:
            raise ValueError(
                f"Possible existing account at this address: "
                f"{account.get('account_id')}. No account created."
            )

    payload = {
        "name": name,
        "parent_id": BELLHAVEN_PARENT_ID,
        "billing_street": proposal.get("website_street", ""),
        "billing_city": proposal.get("website_city", ""),
        "billing_state": proposal.get("website_state", ""),
        "billing_zip": str(proposal.get("website_zip", "")),
        "care_type": care_type,
    }

    result = create_account(payload)

    account_id = (
        result.get("account_id")
        or result.get("id")
        or result.get("data", {}).get("account_id")
    )

    if not account_id:
        raise ValueError(
            "No account ID returned. Check the CRM manually before retrying."
        )

    return account_id



def execute_proposal(proposal):
    proposal_id = proposal["proposal_id"]
    action = proposal["proposed_action"]

    if not approved(proposal_id):
        raise ValueError("This proposal has not been approved.")

    if already_executed(proposal_id):
        raise ValueError("This proposal already has an execution record.")

    if proposal.get("hold"):
        raise ValueError("This proposal is on hold for manual verification.")

    account_id = proposal.get("crm_account_id")

    try:
        if action == "Re-parent existing account":
            account = get_account(account_id)
            verify_address(account, proposal)
            update_account(account_id, {"parent_id": BELLHAVEN_PARENT_ID})
            details = f"Re-parented account {account_id}."

        elif action == "Correct account name":
            account = get_account(account_id)
            verify_address(account, proposal)
            update_account(account_id, {"name": proposal["website_name"]})
            details = f"Renamed account {account_id}."

        elif action == "Correct name and re-parent existing account":
            account = get_account(account_id)
            verify_address(account, proposal)
            update_account(account_id, {
                "name": proposal["website_name"],
                "parent_id": BELLHAVEN_PARENT_ID
            })
            details = f"Renamed and re-parented account {account_id}."

        elif action == "Create new CRM account":
            new_id = make_new_account(proposal)
            details = f"Created new account {new_id}."

        elif action == "Create new account and link old account":
            old_account = get_account(account_id)
            verify_address(old_account, proposal)

            if float(old_account.get("lifetime_revenue") or 0) <= 0:
                raise ValueError("Revenue history condition no longer matches.")
            if float(old_account.get("outstanding_ar") or 0) <= 0:
                raise ValueError("Outstanding AR condition no longer matches.")
            if old_account.get("chow_current_account"):
                raise ValueError("Old account already has a current-account link.")

            new_id = make_new_account(proposal)
            try:
                update_account(
                    account_id,
                    {"chow_current_account": new_id}
                )
            except Exception as link_error:
                log_execution(
                    proposal,
                    "PARTIAL - new account created, old account not linked",
                    f"New account {new_id}; link error: {link_error}"
                )
                raise ValueError(
                    f"New account {new_id} was created, but linking failed. "
                    "Do not retry; inspect CRM manually."
                )
            details = f"Created {new_id} and linked old account {account_id}."

        elif action == "Set status to Needs Review":
            account = get_account(account_id)
            verify_address(account, proposal)
            update_account(account_id, {"status": "Needs Review"})
            details = f"Set account {account_id} to Needs Review."

        else:
            raise ValueError(f"Unsupported action: {action}")

        log_execution(proposal, "COMPLETED", details)
        return details

    except Exception as error:
        if not already_executed(proposal_id):
            log_execution(proposal, "FAILED - manual inspection required", str(error))
        raise
