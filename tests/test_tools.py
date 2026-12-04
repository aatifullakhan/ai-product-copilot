from app.tools import (
    create_support_ticket,
    get_account_plan,
    list_recent_invoices,
    list_tickets,
    search_docs,
)


def test_get_account_plan_known_account():
    result = get_account_plan.invoke({"account_id": "acc_001"})
    assert "Pro plan" in result
    assert "12 seats" in result


def test_get_account_plan_unknown_account():
    result = get_account_plan.invoke({"account_id": "nope"})
    assert "No account found" in result


def test_list_recent_invoices():
    result = list_recent_invoices.invoke({"account_id": "acc_002"})
    assert "inv_8001" in result


def test_search_docs_matches_keyword():
    result = search_docs.invoke({"query": "how do I set up SSO"})
    assert "SAML" in result or "OIDC" in result


def test_search_docs_no_match():
    result = search_docs.invoke({"query": "quantum teleportation"})
    assert "No matching help article" in result


def test_create_support_ticket_records_it():
    before = len(list_tickets())
    result = create_support_ticket.invoke(
        {"subject": "Can't export CSV", "description": "Export button is greyed out."}
    )
    assert "Created support ticket" in result
    assert len(list_tickets()) == before + 1
