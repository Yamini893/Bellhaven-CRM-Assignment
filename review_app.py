import json
import hashlib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

sys.path.insert(0, str(ROOT / "src"))
from crm_executor import execute_proposal

MATCH_FILE = DATA / "match_results.csv"
UNMATCHED_FILE = DATA / "unmatched_bellhaven_crm_accounts.csv"
DECISIONS_FILE = DATA / "review_decisions.json"

EXPECTED_PARENT = "Bellhaven Senior Living (Parent Account)"
EXPECTED_PARENT_ID = "0015QAPLGS3FVYEEEM"

st.set_page_config(
    page_title="Bellhaven CRM Review",
    page_icon="🏥",
    layout="wide"
)

st.title("Bellhaven CRM Review")
st.caption("Evidence-based CRM corrections with human approval.")

matches = pd.read_csv(MATCH_FILE, dtype=str, keep_default_na=False)

if UNMATCHED_FILE.exists():
    unmatched = pd.read_csv(
        UNMATCHED_FILE, dtype=str, keep_default_na=False
    )
else:
    unmatched = pd.DataFrame()

if DECISIONS_FILE.exists():
    with open(DECISIONS_FILE, "r", encoding="utf-8") as f:
        saved = json.load(f)
else:
    saved = {"decisions": []}

decisions = saved.get("decisions", [])


def number(value):
    try:
        return float(
            str(value).replace(",", "").replace("$", "").strip() or 0
        )
    except (ValueError, TypeError):
        return 0.0


def make_id(name, account_id, action):
    raw = f"{name}|{account_id}|{action}"
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


# Explicit decisions based on our evidence review.
OVERRIDES = {
    "Bellhaven of Chesterton": (
        "Correct account name",
        "Rename Chesterton Senior Commons to Bellhaven of Chesterton. "
        "The address matches and the existing parent is correct.",
        False
    ),
    "Bellhaven of Zanesville": (
        "Correct name and re-parent existing account",
        "Rename Cedar Trail of Zanesville to Bellhaven of Zanesville "
        "and change its parent to Bellhaven Senior Living. "
        "Revenue and outstanding AR are both zero.",
        False
    ),
    "Bellhaven Meadows of Findlay": (
        "Re-parent existing account",
        "The address matches. Revenue is $22,000 and outstanding AR "
        "is zero, so direct re-parenting is permitted.",
        False
    ),
    "Bellhaven of Marietta": (
        "Create new account and link old account",
        "Preserve the existing account because it has both revenue "
        "and outstanding AR. Create a new Bellhaven account and link "
        "the old account using chow_current_account.",
        False
    ),
    "Bellhaven of Tiffin": (
        "Create new account and link old account",
        "Preserve the existing account because it has both revenue "
        "and outstanding AR. Create a new Bellhaven account and link "
        "the old account using chow_current_account.",
        False
    ),
    "Bellhaven Willow Creek": (
        "Correct account name",
        "Rename Sunny Acres Retirement Home to Bellhaven Willow Creek. "
        "The address and parent match.",
        False
    ),
    "Bellhaven of Chagrin Falls": (
        "Correct account name",
        "Rename Riverbend Manor Care Center to Bellhaven of Chagrin Falls. "
        "The address and parent match.",
        False
    ),
    "Bellhaven of Ashtabula": (
        "Manual verification required",
        "The CRM street is a PO Box, not the physical website address. "
        "Do not modify the account until its identity is verified.",
        True
    ),
    "Bellhaven at Union Square": (
        "Manual verification required",
        "A similarly named CRM account exists at a different street "
        "address and under a different parent. Verify identity first.",
        True
    ),
    "Bellhaven of Kettering": (
        "Manual verification required",
        "Three CRM accounts share the website address. Their phone "
        "numbers differ. Do not choose a survivor or change records yet.",
        True
    ),
    "Amberly Manor": (
        "Create new CRM account",
        "No credible location match was found in the initial review. "
        "Perform a final CRM address search before creating.",
        True
    ),
    "Bellhaven of Batavia": (
        "Create new CRM account",
        "No credible location match was found in the initial review. "
        "Perform a final CRM address search before creating.",
        True
    ),
    "Bellhaven of Carlisle": (
        "Create new CRM account",
        "No credible location match was found in the initial review. "
        "Perform a final CRM address search before creating.",
        True
    ),
    "Bellhaven Woods of Toledo": (
        "Confirmed match — no change",
        "The account name, address, parent, and financial record already "
        "match. No CRM update is needed.",
        True
    )
}


def build_proposals():
    proposals = []

    for _, row in matches.iterrows():
        r = row.to_dict()
        name = r.get("website_name", "")
        classification = r.get("classification", "")

        if name in OVERRIDES:
            action, reason, hold = OVERRIDES[name]

            if action == "Confirmed match — no change":
                continue

        else:
            revenue = number(r.get("lifetime_revenue", 0))
            ar = number(r.get("outstanding_ar", 0))

            if classification == "Strong location and name match":
                continue

            elif classification == "Same address - parent review":
                if revenue > 0 and ar > 0:
                    action = "Create new account and link old account"
                    reason = (
                        "Both revenue history and outstanding AR exist. "
                        "Preserve the old account and link it to a new "
                        "Bellhaven account."
                    )
                else:
                    action = "Re-parent existing account"
                    reason = (
                        "The address matches and direct re-parenting "
                        "is permitted under the assignment SOP."
                    )
                hold = False

            elif classification == "Same address - account name review":
                action = "Correct account name"
                reason = "The location matches but the CRM name differs."
                hold = False

            elif classification == "No credible CRM candidate found":
                action = "Create new CRM account"
                reason = (
                    "No credible existing CRM match was found. "
                    "Verify the CRM address before creating."
                )
                hold = True

            else:
                action = "Manual verification required"
                reason = "The available evidence is insufficient."
                hold = True

        proposal_id = make_id(
            name,
            r.get("crm_account_id", ""),
            action
        )

        proposals.append({
            **r,
            "proposal_id": proposal_id,
            "proposed_action": action,
            "reason": reason,
            "hold": hold,
            "source_type": "Website location"
        })

    # Include CRM accounts not matched to website locations.
    if not unmatched.empty:
        for _, row in unmatched.iterrows():
            r = row.to_dict()
            account_id = r.get("account_id", "")
            name = r.get("name", "")

            # These records are already handled in website proposals.
            if account_id in {
                "0014DHACE6WQU3RMM5",
                "001NXP9X46CWEPSLSV",
                "0013NUZQHQUEZ8DXEG"
            }:
                continue

            if account_id == "001QU150PM4Z15UA71":
                action = "Manual duplicate review"
                reason = (
                    "A second Owosso account has the same name, "
                    "address, parent, and care type, but a different "
                    "phone number. Verify before marking a duplicate."
                )
                hold = True

            else:
                action = "Set status to Needs Review"
                reason = (
                    "This CRM account is not represented by a confirmed "
                    "website location. Preserve it and investigate."
                )
                hold = False

            proposal_id = make_id(name, account_id, action)

            proposals.append({
                "proposal_id": proposal_id,
                "website_name": "",
                "website_street": "",
                "website_city": "",
                "website_state": "",
                "website_zip": "",
                "crm_name": name,
                "crm_account_id": account_id,
                "crm_street": r.get("billing_street", ""),
                "crm_city": r.get("billing_city", ""),
                "crm_state": r.get("billing_state", ""),
                "crm_zip": r.get("billing_zip", ""),
                "crm_parent": r.get("parent_name", ""),
                "lifetime_revenue": r.get("lifetime_revenue", ""),
                "outstanding_ar": r.get("outstanding_ar", ""),
                "proposed_action": action,
                "reason": reason,
                "hold": hold,
                "source_type": "Unmatched CRM account"
            })

    return proposals


proposals = build_proposals()

decided_ids = {d["proposal_id"] for d in decisions}

pending = [
    p for p in proposals
    if p["proposal_id"] not in decided_ids
]

approved_count = sum(d["decision"] == "Approved" for d in decisions)
rejected_count = sum(d["decision"] == "Rejected" for d in decisions)

col1, col2, col3 = st.columns(3)
col1.metric("Pending reviews", len(pending))
col2.metric("Approved", approved_count)
col3.metric("Rejected", rejected_count)

st.divider()


def save_decision(proposal, decision):
    decisions.append({
        "proposal_id": proposal["proposal_id"],
        "decision": decision,
        "source_type": proposal["source_type"],
        "website_name": proposal.get("website_name", ""),
        "crm_name": proposal.get("crm_name", ""),
        "crm_account_id": proposal.get("crm_account_id", ""),
        "proposed_action": proposal["proposed_action"],
        "reason": proposal["reason"],
        "website_street": proposal.get("website_street", ""),
        "crm_street": proposal.get("crm_street", ""),
        "crm_parent": proposal.get("crm_parent", ""),
        "lifetime_revenue": proposal.get("lifetime_revenue", ""),
        "outstanding_ar": proposal.get("outstanding_ar", "")
    })

    with open(DECISIONS_FILE, "w", encoding="utf-8") as f:
        json.dump({"decisions": decisions}, f, indent=4)


if not pending:
    st.success("All available proposals have been reviewed.")

else:
    for proposal in pending:
        display_name = (
            proposal.get("website_name")
            or proposal.get("crm_name")
            or "Unidentified account"
        )

        with st.expander(
            f"{display_name} — {proposal['proposed_action']}",
            expanded=False
        ):
            left, right = st.columns(2)

            with left:
                st.subheader("Website evidence")
                st.write("Name:", proposal.get("website_name", "") or "N/A")
                st.write("Street:", proposal.get("website_street", "") or "N/A")
                st.write("City:", proposal.get("website_city", "") or "N/A")
                st.write("State:", proposal.get("website_state", "") or "N/A")
                st.write("ZIP:", proposal.get("website_zip", "") or "N/A")

            with right:
                st.subheader("CRM evidence")
                st.write("Account:", proposal.get("crm_name", "") or "No existing candidate")
                st.write("Account ID:", proposal.get("crm_account_id", "") or "New account")
                st.write("Street:", proposal.get("crm_street", "") or "N/A")
                st.write("City:", proposal.get("crm_city", "") or "N/A")
                st.write("State:", proposal.get("crm_state", "") or "N/A")
                st.write("ZIP:", proposal.get("crm_zip", "") or "N/A")
                st.write("Parent:", proposal.get("crm_parent", "") or "N/A")
                st.write("Lifetime revenue:", proposal.get("lifetime_revenue", "N/A"))
                st.write("Outstanding AR:", proposal.get("outstanding_ar", "N/A"))

            st.markdown("**Proposed action**")
            st.info(proposal["proposed_action"])

            st.markdown("**Reason and decision guidance**")
            st.write(proposal["reason"])

            if proposal["hold"]:
                st.warning(
                    "This item is on hold and cannot be approved "
                    "until additional verification is completed."
                )
            else:
                st.warning(
                    "Approval records your decision only. "
                    "CRM write-back is not enabled yet."
                )

            c1, c2 = st.columns(2)

            with c1:
                if st.button(
                    "Approve proposal",
                    key=f"approve_{proposal['proposal_id']}",
                    disabled=proposal["hold"]
                ):
                    save_decision(proposal, "Approved")
                    st.rerun()

            with c2:
                if st.button(
                    "Reject proposal",
                    key=f"reject_{proposal['proposal_id']}"
                ):
                    save_decision(proposal, "Rejected")
                    st.rerun()


st.divider()
st.subheader("Review history")

if decisions:
    history = pd.DataFrame(decisions)
    columns = [
        c for c in [
            "website_name",
            "crm_name",
            "proposed_action",
            "decision",
            "crm_account_id"
        ] if c in history.columns
    ]
    st.dataframe(history[columns], width="stretch")
else:
    st.caption("No proposals have been reviewed yet.")


st.divider()
st.subheader("Execute approved CRM changes")

execution_file = DATA / "execution_log.json"

if execution_file.exists():
    with open(execution_file, "r", encoding="utf-8") as f:
        execution_data = json.load(f)
else:
    execution_data = {"executions": []}

executed_ids = {
    item.get("proposal_id")
    for item in execution_data.get("executions", [])
}

proposal_lookup = {
    p["proposal_id"]: p for p in proposals
}

approved_decisions = [
    d for d in decisions
    if d.get("decision") == "Approved"
]

if not approved_decisions:
    st.caption("No approved proposals are available to execute.")

for decision in approved_decisions:
    pid = decision.get("proposal_id")
    proposal = proposal_lookup.get(pid)

    if pid in executed_ids:
        st.success(
            f"{decision.get('website_name') or decision.get('crm_name')}: "
            "Execution already recorded."
        )
        continue

    if not proposal:
        st.warning(
            f"Could not find the current proposal for "
            f"{decision.get('website_name') or pid}. "
            "Manual review required."
        )
        continue

    display_name = (
        proposal.get("website_name")
        or proposal.get("crm_name")
        or "Account"
    )

    st.markdown(f"**{display_name} — {proposal['proposed_action']}**")

    if proposal.get("hold"):
        st.warning("This proposal is on hold. It cannot be executed.")
        continue

    confirmed = st.checkbox(
        f"I reviewed and authorize this CRM change for {display_name}.",
        key=f"confirm_execute_{pid}"
    )

    if st.button(
        f"Execute approved change — {display_name}",
        key=f"execute_{pid}",
        disabled=not confirmed
    ):
        try:
            result = execute_proposal(proposal)
            st.success(result)
            st.rerun()
        except Exception as error:
            st.error(f"Execution stopped: {error}")

st.caption(
    "Safety: CRM changes require prior approval and a separate "
    "execution confirmation. Executed proposals cannot be executed again."
)

