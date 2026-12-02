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


# --- Per-request company: _meta["odoo-mcp/company_ids"] (1.6.0) -----------------------------


@pytest.fixture(autouse=True)
def _no_override():
    oc.set_company_override(None)
    yield
    oc.set_company_override(None)


def test_request_companies_win_over_the_default_company(monkeypatch):
    client, calls = _client(monkeypatch, "default")
    oc.set_company_override([3, 1])
    client._execute("account.move", "search_read", [[]])
    assert calls[-1][3]["context"]["allowed_company_ids"] == [3, 1]
    assert not [c for c in calls if c[0] == "res.users"]  # no default lookup needed


def test_request_companies_apply_even_with_scope_all(monkeypatch):
    client, calls = _client(monkeypatch, "all")
    oc.set_company_override([2])
    client._execute("account.move", "search_read", [[]])
    assert calls[-1][3]["context"]["allowed_company_ids"] == [2]


def test_caller_context_still_wins_over_the_request_companies(monkeypatch):
    client, calls = _client(monkeypatch, "default")
    oc.set_company_override([2])
    client._execute(
        "account.move", "search_read", [[]], context={"allowed_company_ids": [5]}
    )
    assert calls[-1][3]["context"]["allowed_company_ids"] == [5]


@pytest.mark.parametrize(
    "value",
    [[], "1", [0], [-1], [True], [1.5], ["1"], list(range(1, oc.MAX_COMPANY_IDS + 2))],
)
def test_bad_company_lists_are_refused(value):
    with pytest.raises(ValueError, match="odoo-mcp/company_ids"):
        oc.parse_company_ids(value)


def test_duplicates_are_dropped_keeping_the_order():
    assert oc.parse_company_ids([3, 1, 3]) == [3, 1]


class _Req:
    def __init__(self, life, meta):
        self.lifespan_context = life
        self.meta = meta


class _Life:
    def __init__(self, odoo):
        self.odoo = odoo
        self.schema_cache = {}
        self.write_approvals = {}
        self._default_instance_name = "default"

    def get_client(self, instance=None):
        return "default", self.odoo


class _Ctx:
    def __init__(self, odoo, meta=None):
        self.request_context = _Req(_Life(odoo), meta)


def test_the_meta_key_pins_the_request_and_its_absence_clears_it():
    from odoo_mcp import server_core

    server_core._resolve_odoo(_Ctx(object(), {oc.COMPANY_META_KEY: [4]}), None)
    assert oc.company_override() == [4]
    server_core._resolve_odoo(_Ctx(object(), {}), None)
    assert oc.company_override() is None


def test_a_bad_meta_value_fails_the_call():
    from odoo_mcp import server_core

    with pytest.raises(ValueError):
        server_core._resolve_odoo(_Ctx(object(), {oc.COMPANY_META_KEY: "all"}), None)


class _WriteClient:
    def __init__(self):
        self.calls = []

    def get_model_fields(self, model):
        return {"name": {"type": "char", "readonly": False}}

    def effective_company_ids(self):
        return oc.company_override()

    def execute_method(self, model, method, *args, **kwargs):
        self.calls.append((model, method, args, kwargs))
        return 101


def test_an_approved_write_runs_in_the_company_it_was_validated_in(monkeypatch):
    import importlib

    server = importlib.import_module("odoo_mcp.server")
    monkeypatch.setenv("ODOO_MCP_ENABLE_WRITES", "1")
    client = _WriteClient()
    life = _Life(client)

    def ctx(meta):
        c = _Ctx(client, meta)
        c.request_context.lifespan_context = life  # one server lifespan for both calls
        return c

    validated = server.validate_write(
        ctx({oc.COMPANY_META_KEY: [3]}), "res.partner", "create", values={"name": "Ada"}
    )
    assert validated["success"] is True, validated
    # The approval the caller sees (and its token) is unchanged: guards compare its context.
    assert "allowed_company_ids" not in (validated["approval"].get("context") or {})
    # Executed from a request that names another company: it still lands in company 3.
    oc.set_company_override([1])
    result = server.execute_approved_write(
        ctx({oc.COMPANY_META_KEY: [1]}), validated["approval"], confirm=True
    )
    assert result["success"] is True, result
    assert client.calls[-1][3]["context"]["allowed_company_ids"] == [3]
