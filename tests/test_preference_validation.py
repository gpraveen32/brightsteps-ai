from preference_validation import has_selected_interest


def test_rejects_empty_interest_selection() -> None:
    assert not has_selected_interest([])


def test_accepts_one_or_more_selected_interests() -> None:
    assert has_selected_interest(["Animals"])
    assert has_selected_interest(["Music", "Nature"])
