"""company_scope="default": every call is pinned to the user's default company.

Without a company context, an API call in Odoo 17+ sees every company the user is
allowed in, so multi-company users got records of all their companies mixed.
"""

import pytest

from odoo_mcp import odoo_client as oc


def _client(monkeypatch, scope, company=(1, "Main Co")):
    calls = []

    def fake_once(self, model, method, args, kwargs):
        calls.append((model, method, args, kwargs))
        if (model, method) == ("res.users", "context_get"):
            return {"uid": 2, "lang": "es_ES"}
        if (model, method) == ("res.users", "read"):
            return [{"id": 2, "company_id": list(company) if company else False}]
        return []

    monkeypatch.setattr(oc.OdooClient, "_execute_once", fake_once)
    monkeypatch.setattr(oc.OdooClient, "_connect", lambda self: None, raising=False)
    client = oc.OdooClient.__new__(oc.OdooClient)
    client.lang = None
    client.uid = None
    client.privacy = None
    client.company_scope = scope
    client._default_company_ids = None
    return client, calls


def test_default_scope_pins_allowed_company_ids(monkeypatch):
    client, calls = _client(monkeypatch, "default")
    client._execute("account.move", "search_read", [[]])
    model, method, _, kwargs = calls[-1]
    assert (model, method) == ("account.move", "search_read")
    assert kwargs["context"]["allowed_company_ids"] == [1]


def test_default_company_is_read_once(monkeypatch):
    client, calls = _client(monkeypatch, "default")
    client._execute("account.move", "search_read", [[]])
    client._execute("res.partner", "search_count", [[]])
    lookups = [c for c in calls if c[0] == "res.users"]
    assert len(lookups) == 2  # context_get + read, only the first time


def test_caller_company_context_wins(monkeypatch):
    client, calls = _client(monkeypatch, "default")
    client._execute(
        "account.move", "search_read", [[]], context={"allowed_company_ids": [3]}
    )
    assert calls[-1][3]["context"]["allowed_company_ids"] == [3]
    assert not [c for c in calls if c[0] == "res.users"]


def test_all_scope_sends_no_company_context(monkeypatch):
    client, calls = _client(monkeypatch, "all")
    client._execute("account.move", "search_read", [[]])
    assert "context" not in calls[-1][3]


def test_user_without_default_company_fails_closed(monkeypatch):
    client, _ = _client(monkeypatch, "default", company=None)
    with pytest.raises(ValueError, match="no default company"):
        client._execute("account.move", "search_read", [[]])


def test_unknown_scope_is_refused():
    with pytest.raises(ValueError, match="company_scope"):
        oc.OdooClient(
            url="http://x.test",
            db="d",
            username="u",
            password="p",
            company_scope="first",
        )
