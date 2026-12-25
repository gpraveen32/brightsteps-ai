import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from openai import OpenAIError
from streamlit.testing.v1 import AppTest

from activity_schemas import ActivityRecommendation, ActivityRecommendations
from activity_recommendation_service import SYSTEM_PROMPT
from animal_matching_game import (
    GAME_ACTIVE_KEY,
    GAME_ROUND_INDEX_KEY,
)
from parent_feedback import (
    FEEDBACK_OPTIONS,
    SAVED_FEEDBACK_KEY,
    FeedbackValidationError,
    feedback_context_from_saved,
    save_parent_feedback,
)

FICTIONAL_PREFERENCES = {
    "age": 6,
    "interests": ["Animals"],
    "communication_preference": "Pictures",
    "sensory_preferences": [],
    "activity_goal": "Matching",
    "activity_duration": 10,
}


def make_recommendations() -> ActivityRecommendations:
    first_activity = ActivityRecommendation(
        title="Animal picture match",
        purpose="Explore animal pictures.",
        materials_needed=["Printed animal pictures"],
        step_by_step_instructions=["Look at a picture.", "Choose a picture."],
        why_it_matches_the_childs_interests="It features animals.",
        sensory_friendly_adaptations=["Use a quiet space."],
        parent_supervision_guidance="Stay nearby and follow the child's pace.",
    )
    second_activity = first_activity.model_copy(
        update={"title": "Build an animal home"}
    )
    third_activity = first_activity.model_copy(
        update={"title": "Animal picture story"}
    )
    return ActivityRecommendations(
        activities=[first_activity, second_activity, third_activity]
    )


def test_saves_feedback_for_the_selected_activity() -> None:
    state: dict[str, object] = {}

    saved_feedback = save_parent_feedback(
        state,
        make_recommendations(),
        activity_index=1,
        feedback_option="Needed a break",
    )

    assert saved_feedback == {
        "activity_index": 1,
        "activity_title": "Build an animal home",
        "feedback_option": "Needed a break",
    }
    assert state[SAVED_FEEDBACK_KEY] == saved_feedback


def test_feedback_options_store_only_the_selected_option() -> None:
    assert FEEDBACK_OPTIONS == (
        "Enjoyed the activity",
        "Neutral",
        "Prefer another activity",
        "Needed a break",
    )
    state: dict[str, object] = {}
    recommendations = make_recommendations()

    for feedback_option in FEEDBACK_OPTIONS:
        saved_feedback = save_parent_feedback(
            state,
            recommendations,
            activity_index=0,
            feedback_option=feedback_option,
        )
        assert saved_feedback["feedback_option"] == feedback_option
        assert set(saved_feedback) == {
            "activity_index",
            "activity_title",
            "feedback_option",
        }


def test_missing_activity_selection_or_activities_is_rejected() -> None:
    with pytest.raises(FeedbackValidationError, match="Choose an activity"):
        save_parent_feedback(
            {},
            make_recommendations(),
            activity_index=None,
            feedback_option="Neutral",
        )

    with pytest.raises(FeedbackValidationError, match="Generate activities"):
        save_parent_feedback(
            {},
            None,
            activity_index=None,
            feedback_option="Neutral",
        )


def test_saved_generation_context_uses_only_activity_and_option() -> None:
    state: dict[str, object] = {}
    saved_feedback = save_parent_feedback(
        state,
        make_recommendations(),
        activity_index=2,
        feedback_option="Prefer another activity",
    )

    context = feedback_context_from_saved(saved_feedback)

    assert context.activity_title == "Animal picture story"
    assert context.feedback_option == "Prefer another activity"
    assert not hasattr(context, "comment")


def test_saving_feedback_preserves_preferences_and_matching_game_state() -> None:
    preferences = {
        "age": 6,
        "interests": ["Animals"],
        "communication_preference": "Pictures",
    }
    state: dict[str, object] = {
        "child_preferences": preferences,
        GAME_ACTIVE_KEY: True,
        GAME_ROUND_INDEX_KEY: 2,
    }

    save_parent_feedback(
        state,
        make_recommendations(),
        activity_index=0,
        feedback_option="Enjoyed the activity",
    )

    assert state["child_preferences"] == preferences
    assert state[GAME_ACTIVE_KEY] is True
    assert state[GAME_ROUND_INDEX_KEY] == 2


def test_feedback_submission_is_disabled_without_generated_activities() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run()

    assert not app.exception
    save_button = next(button for button in app.button if button.label == "Save Feedback")
    assert save_button.disabled
    assert any(
        "Generate personalized activities before saving feedback." in item.value
        for item in app.info
    )
    assert any(
        item.value
        == (
            "To generate new activities, BrightSteps AI sends the saved "
            "preferences, selected activity title, and feedback choice to "
            "OpenAI. Do not enter identifying information."
        )
        for item in app.caption
    )
    assert not app.text_area


def test_existing_session_feedback_comment_is_removed() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path))
    app.session_state[SAVED_FEEDBACK_KEY] = {
        "activity_index": 0,
        "activity_title": "Animal picture match",
        "feedback_option": "Neutral",
        "comment": "Old free-text session value.",
    }
    app.session_state["parent_feedback_comment"] = "Old widget value."

    app.run()

    assert "comment" not in app.session_state[SAVED_FEEDBACK_KEY]
    assert "parent_feedback_comment" not in app.session_state
    assert not app.text_area


def test_feedback_form_saves_selected_activity_and_confirms() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path))
    preferences = {
        "age": 6,
        "interests": ["Animals"],
        "communication_preference": "Pictures",
        "sensory_preferences": [],
        "activity_goal": "Matching",
        "activity_duration": 10,
    }
    app.session_state["child_preferences"] = preferences
    app.session_state["activity_recommendations"] = make_recommendations()
    app.session_state[GAME_ACTIVE_KEY] = True
    app.session_state[GAME_ROUND_INDEX_KEY] = 2
    app.session_state["parent_feedback_activity_select"] = 1
    app.session_state["parent_feedback_option_select"] = "Needed a break"
    app.run()
    next(button for button in app.button if button.label == "Save Feedback").click()
    app.run()

    assert app.session_state[SAVED_FEEDBACK_KEY] == {
        "activity_index": 1,
        "activity_title": "Build an animal home",
        "feedback_option": "Needed a break",
    }
    assert "parent_feedback_comment" not in app.session_state
    assert not app.text_area
    assert any(item.value == "Feedback saved for this activity." for item in app.success)
    assert app.session_state["child_preferences"] == preferences
    assert app.session_state[GAME_ACTIVE_KEY] is True
    assert app.session_state[GAME_ROUND_INDEX_KEY] == 2


def test_feedback_generation_button_calls_service_and_displays_new_activities(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path))
    original_recommendations = make_recommendations()
    new_recommendations = ActivityRecommendations(
        activities=[
            activity.model_copy(update={"title": f"New activity {index}"})
            for index, activity in enumerate(
                original_recommendations.activities,
                start=1,
            )
        ]
    )
    app.session_state["child_preferences"] = FICTIONAL_PREFERENCES
    app.session_state["activity_recommendations"] = original_recommendations
    app.session_state[SAVED_FEEDBACK_KEY] = {
        "activity_index": 1,
        "activity_title": "Build an animal home",
        "feedback_option": "Needed a break",
    }
    client = Mock()
    client.responses.parse.return_value.output_parsed = new_recommendations

    with patch(
        "activity_recommendation_service.OpenAI",
        return_value=client,
    ) as openai_client:
        app.run()
        app.button(key="generate_activities_using_feedback").click().run()

    openai_client.assert_called_once()
    request = client.responses.parse.call_args.kwargs
    assert request["text_format"] is ActivityRecommendations
    assert request["input"][0]["content"] == SYSTEM_PROMPT
    request_payload = json.loads(request["input"][1]["content"])
    assert request_payload["parent_feedback"] == {
        "activity_title": "Build an animal home",
        "feedback_option": "Needed a break",
    }
    assert "comment" not in request_payload["parent_feedback"]
    assert "comment" not in app.session_state[SAVED_FEEDBACK_KEY]
    assert app.session_state["activity_recommendations"] == new_recommendations
    assert any(
        item.value == "New activities generated using your feedback."
        for item in app.success
    )
    assert any(
        "New activity 1" in item.value
        for item in app.markdown
    )
    assert "activity_generation_notice" not in app.session_state
    assert not app.exception


def test_feedback_generation_failure_displays_clear_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path))
    app.session_state["child_preferences"] = FICTIONAL_PREFERENCES
    app.session_state["activity_recommendations"] = make_recommendations()
    app.session_state[SAVED_FEEDBACK_KEY] = {
        "activity_index": 0,
        "activity_title": "Animal picture match",
        "feedback_option": "Neutral",
    }
    client = Mock()
    client.responses.parse.side_effect = OpenAIError("private provider details")

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        app.run()
        app.button(key="generate_activities_using_feedback").click().run()

    assert client.responses.parse.called
    assert any(
        "AI recommendations could not be generated right now" in item.value
        for item in app.error
    )
    assert "private provider details" not in "\n".join(
        item.value for item in app.error
    )
    assert not app.exception
