"""Function-calling tools exposed to the in-app Copilot.

These model the kind of actions a product copilot embedded in a SaaS app
would take on a user's behalf: looking up their account, pulling recent
billing activity, searching product docs, and filing a support ticket. Data
is served from a small in-memory fixture so the whole thing runs without any
external services, which matters for both tests and the deployed demo.
"""
from __future__ import annotations

from langchain_core.tools import tool

_ACCOUNTS = {
    "acc_001": {"plan": "Pro", "seats": 12, "renewal_date": "2027-02-14"},
    "acc_002": {"plan": "Starter", "seats": 3, "renewal_date": "2026-08-01"},
}

_INVOICES = {
    "acc_001": [
        {"id": "inv_9001", "amount_usd": 480.00, "status": "paid", "date": "2026-11-01"},
        {"id": "inv_9000", "amount_usd": 480.00, "status": "paid", "date": "2026-10-01"},
    ],
    "acc_002": [
        {"id": "inv_8001", "amount_usd": 29.00, "status": "paid", "date": "2026-11-05"},
    ],
}

_DOCS = {
    "sso": "Single sign-on can be enabled under Settings > Security > SSO. "
    "SAML and OIDC are both supported on the Pro plan and above.",
    "billing": "Invoices are issued monthly on your signup anniversary. "
    "You can change your billing email under Settings > Billing.",
    "api keys": "API keys are created under Settings > Developer > API Keys. "
    "Each key can be scoped to read-only or read-write access.",
    "seats": "You can add or remove seats under Settings > Team. "
    "Seat changes are prorated on your next invoice.",
}

_TICKETS: list[dict] = []


@tool
def get_account_plan(account_id: str) -> str:
    """Look up the subscription plan, seat count and renewal date for an account id."""
    account = _ACCOUNTS.get(account_id)
    if not account:
        return f"No account found for id '{account_id}'."
    return (
        f"Account {account_id} is on the {account['plan']} plan with "
        f"{account['seats']} seats, renewing on {account['renewal_date']}."
    )


@tool
def list_recent_invoices(account_id: str) -> str:
    """List recent invoices for an account id."""
    invoices = _INVOICES.get(account_id)
    if not invoices:
        return f"No invoices found for account '{account_id}'."
    lines = [
        f"{inv['id']}: ${inv['amount_usd']:.2f} ({inv['status']}) on {inv['date']}"
        for inv in invoices
    ]
    return "; ".join(lines)


@tool
def search_docs(query: str) -> str:
    """Search the product documentation for a short help article matching the query."""
    query_lower = query.lower()
    for key, article in _DOCS.items():
        if key in query_lower or query_lower in key:
            return article
    return "No matching help article found. Try terms like 'sso', 'billing', 'api keys', or 'seats'."


@tool
def create_support_ticket(subject: str, description: str) -> str:
    """File a support ticket on the user's behalf and return its ticket id."""
    ticket_id = f"tkt_{len(_TICKETS) + 1:04d}"
    _TICKETS.append({"id": ticket_id, "subject": subject, "description": description})
    return f"Created support ticket {ticket_id}: '{subject}'."


def list_tickets() -> list[dict]:
    """Expose created tickets for tests/inspection."""
    return list(_TICKETS)


ALL_TOOLS = [get_account_plan, list_recent_invoices, search_docs, create_support_ticket]
