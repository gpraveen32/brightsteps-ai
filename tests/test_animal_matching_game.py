from animal_matching_game import (
    GAME_ACTIVE_KEY,
    GAME_FEEDBACK_KEY,
    GAME_FEEDBACK_KIND_KEY,
    GAME_ROUND_INDEX_KEY,
    current_round,
    exit_game,
    next_animal,
    restart_game,
    select_animal,
    start_game,
)


FICTIONAL_PREFERENCES = {
    "age": 6,
    "interests": ["Animals"],
    "communication_preference": "Pictures",
}


def test_start_game_initializes_first_target_and_three_choices() -> None:
    state = {"child_preferences": FICTIONAL_PREFERENCES}

    start_game(state)

    game_round = current_round(state)
    assert state[GAME_ACTIVE_KEY] is True
    assert state[GAME_ROUND_INDEX_KEY] == 0
    assert game_round is not None
    assert game_round.target.name == "Cat"
    assert len(game_round.choices) == 3
    assert state["child_preferences"] == FICTIONAL_PREFERENCES


def test_matching_selection_shows_gentle_correct_feedback() -> None:
    state: dict[str, object] = {}
    start_game(state)

    assert select_animal(state, "Cat") is True
    assert state[GAME_FEEDBACK_KEY] == "You found a match!"
    assert state[GAME_FEEDBACK_KIND_KEY] == "success"


def test_incorrect_choices_allow_unlimited_retries_without_penalty() -> None:
    state: dict[str, object] = {}
    start_game(state)

    assert select_animal(state, "Dog") is False
    assert state[GAME_FEEDBACK_KEY] == "Let's try another picture."
    assert select_animal(state, "Bird") is False
    assert state[GAME_ROUND_INDEX_KEY] == 0
    assert select_animal(state, "Cat") is True


def test_next_animal_advances_and_clears_feedback() -> None:
    state: dict[str, object] = {}
    start_game(state)
    select_animal(state, "Dog")

    next_animal(state)

    game_round = current_round(state)
    assert state[GAME_ROUND_INDEX_KEY] == 1
    assert game_round is not None
    assert game_round.target.name == "Dog"
    assert GAME_FEEDBACK_KEY not in state


def test_restart_returns_to_first_animal_and_clears_feedback() -> None:
    state: dict[str, object] = {}
    start_game(state)
    next_animal(state)
    select_animal(state, "Dog")

    restart_game(state)

    game_round = current_round(state)
    assert state[GAME_ROUND_INDEX_KEY] == 0
    assert game_round is not None
    assert game_round.target.name == "Cat"
    assert GAME_FEEDBACK_KEY not in state


def test_exit_stops_game_and_preserves_parent_preferences() -> None:
    state = {"child_preferences": FICTIONAL_PREFERENCES}
    start_game(state)
    next_animal(state)

    exit_game(state)

    assert state[GAME_ACTIVE_KEY] is False
    assert current_round(state) is None
    assert state["child_preferences"] == FICTIONAL_PREFERENCES


def test_entering_and_leaving_game_never_changes_saved_preferences() -> None:
    original_preferences = dict(FICTIONAL_PREFERENCES)
    state = {"child_preferences": original_preferences}

    start_game(state)
    next_animal(state)
    restart_game(state)
    exit_game(state)

    assert state["child_preferences"] == original_preferences
