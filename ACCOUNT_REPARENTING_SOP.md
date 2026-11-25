# Bellhaven CRM Account Re-parenting SOP

## 1. Purpose
Ensure Bellhaven CRM accounts are correctly associated with the Bellhaven Senior Living parent account while preserving financial history and auditability.

## 2. Before making changes
For every account under review:

- Verify the account name, address, city, state, and ZIP against the official Bellhaven website.
- Confirm the correct parent account.
- Inspect `lifetime_revenue` and `outstanding_ar`.
- Review potential duplicate accounts before taking action.
- Obtain reviewer approval before making any CRM changes.

## 3. Re-parenting decision

**If lifetime revenue exists AND outstanding AR is greater than zero:**

- Do not change the existing account's parent.
- Preserve the existing account and its financial history.
- Create a new account under the correct Bellhaven parent.
- Set `chow_current_account` on the old account to the new account ID.

**If there is no revenue history OR no outstanding AR:**

- Re-parent the existing account directly to the correct Bellhaven parent.
- Preserve the existing account ID and other relevant information.

## 4. Duplicate account resolution

- Do not merge or delete duplicate accounts.
- Identify the surviving account using verified business and location evidence.
- Set `duplicate_of_account` on the losing account to the surviving account ID.
- Set the losing account's status to `Inactive`.
- Record the reason in the account note.

## 5. Other account dispositions

Use the following status values:

- `Active` — verified current account.
- `Inactive` — account no longer active or confirmed duplicate.
- `Needs Review` — insufficient evidence or unresolved discrepancy.

Add a clear free-text note explaining the decision and supporting evidence.

## 6. Approval and execution controls

- Never write changes to the CRM without explicit reviewer approval.
- Require a separate execution confirmation.
- Retrieve the current CRM record before updating it.
- Verify the address and account identity before applying changes.
- Record successful and failed executions in the execution log.
- Do not execute the same proposal more than once.
- Escalate uncertain matches for manual review.

## 7. Audit and verification

After execution:

- Verify the updated account in the CRM.
- Confirm the account ID and parent relationship.
- Confirm that financial history and relevant account links are preserved.
- Retain review decisions and execution logs for audit purposes.

**Guiding principle:** Preserve financial history, avoid destructive duplicate handling, and make only evidence-supported, approved, and auditable CRM changes.