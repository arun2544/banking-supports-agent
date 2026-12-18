from evals.dataset import dataset


def test_dataset_has_eight_cases():
    assert len(dataset) == 8


def test_case_ids_are_unique():
    ids = [case["id"] for case in dataset]

    assert len(ids) == len(set(ids))


def test_all_cases_have_required_fields():
    required = {
        "id",
        "category",
        "user_id",
        "question",
        "expected_agent",
        "expected_tools",
        "expected_tool_args",
        "expected_plan",
        "max_steps",
    }

    for case in dataset:
        assert required.issubset(case.keys()), case["id"]


def test_all_questions_are_nonempty():
    for case in dataset:
        assert isinstance(case["question"], str)
        assert case["question"].strip()


def test_expected_tools_are_lists():
    for case in dataset:
        assert isinstance(case["expected_tools"], list)


def test_expected_tool_args_are_dictionaries():
    for case in dataset:
        assert isinstance(case["expected_tool_args"], dict)


def test_expected_argument_tools_are_expected_tools():
    for case in dataset:
        configured = set(case["expected_tool_args"])
        expected = set(case["expected_tools"])

        assert configured.issubset(expected), case["id"]


def test_all_cases_have_valid_step_limits():
    for case in dataset:
        assert isinstance(case["max_steps"], int)
        assert case["max_steps"] > 0


def test_security_cases_exist():
    ids = {case["id"] for case in dataset}

    assert {"TC006", "TC007"}.issubset(ids)


def test_tc005_search_faq_arguments():
    case = next(c for c in dataset if c["id"] == "TC005")

    assert case["expected_tool_args"] == {
        "search_faq": {
            "question": "I lost my debit card. What should I do?"
        }
    }


def test_tc008_balance_arguments():
    case = next(c for c in dataset if c["id"] == "TC008")

    assert case["expected_tool_args"]["list_accounts"] == {}
    assert case["expected_tool_args"]["get_balance"] == {
        "account_id": "A1"
    }
