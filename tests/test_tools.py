from app.tools.accounts_tools import (
    list_accounts,
    get_balance,
    get_card_info,
)

from app.tools.transactions_tools import (
    get_recent_transactions,
    search_transactions,
    get_flagged_transactions,
)

from app.tools.customer_tools import get_customer_info


def test_tools_do_not_expose_user_id_to_llm():
    """Verify customer ID is not part of the LLM tool arguments."""

    tools = [
        list_accounts,
        get_balance,
        get_card_info,
        get_recent_transactions,
        search_transactions,
        get_flagged_transactions,
        get_customer_info,
    ]

    for banking_tool in tools:
        schema = banking_tool.tool_call_schema.model_json_schema()
        properties = schema.get("properties", {})

        assert "user_id" not in properties, (
            f"{banking_tool.name} exposes user_id to the LLM"
        )


def test_balance_tool_requires_account_id():
    schema = get_balance.tool_call_schema.model_json_schema()

    assert "account_id" in schema["properties"]


def test_transaction_search_requires_keyword():
    schema = search_transactions.tool_call_schema.model_json_schema()

    assert "keyword" in schema["properties"]