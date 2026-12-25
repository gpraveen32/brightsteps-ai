import json
import logging
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from openai import OpenAIError
from streamlit.testing.v1 import AppTest

from activity_schemas import ActivityRecommendation, ActivityRecommendations
from activity_recommendation_service import (
    InvalidActivityResponseError,
    MissingAPIKeyError,
    RecommendationServiceError,
    SafetyCheckError,
    SYSTEM_PROMPT,
    UnsafeActivityResponseError,
    generate_personalized_activities,
)
from parent_feedback import feedback_context_from_saved, save_parent_feedback


VALID_PREFERENCES = {
    "age": 6,
    "interests": ["Animals", "Puzzles"],
    "communication_preference": "Pictures",
    "sensory_preferences": ["Prefers Quiet Environments"],
    "activity_goal": "Matching",
    "activity_duration": 10,
}


def make_recommendations(
    *,
    title: str = "Animal picture match",
    supervision: str = (
        "Stay nearby, follow the child's pace, and stop if they want to."
    ),
) -> ActivityRecommendations:
    activity = ActivityRecommendation(
        title=title,
        purpose="Practice matching familiar pictures through play.",
        materials_needed=["Animal picture cards"],
        step_by_step_instructions=[
            "Place two picture cards on a table.",
            "Invite the child to find a matching picture.",
        ],
        why_it_matches_the_childs_interests=(
            "It uses animal pictures and a matching goal."
        ),
        sensory_friendly_adaptations=[
            "Use a quiet space and offer fewer cards if preferred."
        ],
        parent_supervision_guidance=supervision,
    )
    return ActivityRecommendations(activities=[activity, activity, activity])


def recommendations_with_issue(
    field_name: str,
    field_value: object,
    *,
    activity_number: int = 2,
) -> ActivityRecommendations:
    recommendations = make_recommendations()
    activities = list(recommendations.activities)
    activities[activity_number - 1] = activities[
        activity_number - 1
    ].model_copy(update={field_name: field_value})
    return ActivityRecommendations(activities=activities)


def test_sends_only_validated_preferences_and_returns_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-a-real-secret")
    monkeypatch.setenv("OPENAI_MODEL", "test-structured-model")
    client = Mock()
    expected = make_recommendations()
    client.responses.parse.return_value.output_parsed = expected

    with patch(
        "activity_recommendation_service.OpenAI",
        return_value=client,
    ) as openai_client:
        result = generate_personalized_activities(
            {
                **VALID_PREFERENCES,
                "child_name": "Must not be sent",
                "medical_information": "Must not be sent",
            }
        )

    assert result == expected
    openai_client.assert_called_once_with(
        api_key="test-key-not-a-real-secret",
        timeout=30.0,
    )
    request = client.responses.parse.call_args.kwargs
    assert request["model"] == "test-structured-model"
    assert request["text_format"] is ActivityRecommendations
    assert request["input"][0]["content"] == SYSTEM_PROMPT
    sent_preferences = json.loads(request["input"][1]["content"])
    assert sent_preferences == VALID_PREFERENCES
    assert "child_name" not in request["input"][1]["content"]
    assert "medical_information" not in request["input"][1]["content"]


def test_generates_structured_activities_with_minimal_parent_feedback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    expected = make_recommendations()
    client.responses.parse.return_value.output_parsed = expected
    saved_feedback = save_parent_feedback(
        {},
        expected,
        activity_index=1,
        feedback_option="Needed a break",
    )
    feedback_context = feedback_context_from_saved(saved_feedback)

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        result = generate_personalized_activities(
            VALID_PREFERENCES,
            feedback_context=feedback_context,
        )

    assert result == expected
    sent_payload = json.loads(
        client.responses.parse.call_args.kwargs["input"][1]["content"]
    )
    assert sent_payload["age"] == VALID_PREFERENCES["age"]
    assert sent_payload["interests"] == VALID_PREFERENCES["interests"]
    assert sent_payload["parent_feedback"] == {
        "activity_title": expected.activities[1].title,
        "feedback_option": "Needed a break",
    }
    assert "comment" not in sent_payload["parent_feedback"]
    assert "comment" not in json.dumps(sent_payload)


def test_missing_api_key_is_reported_without_creating_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with patch("activity_recommendation_service.OpenAI") as openai_client:
        with pytest.raises(MissingAPIKeyError):
            generate_personalized_activities(VALID_PREFERENCES)

    openai_client.assert_not_called()


def test_missing_structured_response_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = None

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(InvalidActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)


def test_potentially_unsafe_activities_are_not_returned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = make_recommendations(
        title="Use a sharp knife to cut shapes"
    )

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)


def test_feedback_generation_still_blocks_unsafe_activities(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = make_recommendations(
        title="Use a sharp knife to cut shapes"
    )
    feedback_context = feedback_context_from_saved(
        {
            "activity_title": "Animal picture match",
            "feedback_option": "Prefer another activity",
        }
    )

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(
                VALID_PREFERENCES,
                feedback_context=feedback_context,
            )


def test_forced_participation_is_not_returned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    recommendations = make_recommendations()
    client.responses.parse.return_value.output_parsed = ActivityRecommendations(
        activities=[
            activity.model_copy(
                update={
                    "step_by_step_instructions": [
                        "Force the child to finish all the matching cards.",
                        "Then place the cards back in the box.",
                    ]
                }
            )
            for activity in recommendations.activities
        ]
    )

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)


def test_safe_recommendations_can_include_safety_reminders(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    expected = make_recommendations(title="Treat matching like a game")
    expected = ActivityRecommendations(
        activities=[
            activity.model_copy(
                update={
                    "step_by_step_instructions": [
                        "Treat matching like a game.",
                        "Do not force participation.",
                    ],
                    "parent_supervision_guidance": (
                        "Stay nearby and never leave the child unsupervised. "
                        "This is not therapy."
                    ),
                }
            )
            for activity in expected.activities
        ]
    )
    client.responses.parse.return_value.output_parsed = expected

    with (
        patch("activity_recommendation_service.OpenAI", return_value=client),
        caplog.at_level(
            logging.WARNING,
            logger="activity_recommendation_service",
        ),
    ):
        result = generate_personalized_activities(VALID_PREFERENCES)

    assert result == expected
    assert "recommendation_safety_validation" not in caplog.text


@pytest.mark.parametrize(
    "supervision",
    [
        "Stay nearby and offer help when needed.",
        "Supervise the activity and allow breaks.",
        "Remain present while the child explores.",
        "Observe and support the child throughout.",
        "Provide assistance whenever necessary.",
        "An adult can participate alongside the child.",
        "The parent can guide the child at their pace.",
        "Offer support if the child needs it.",
    ],
)
def test_meaningful_supervision_phrases_are_accepted(
    monkeypatch: pytest.MonkeyPatch,
    supervision: str,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    expected = make_recommendations(supervision=supervision)
    client.responses.parse.return_value.output_parsed = expected

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        result = generate_personalized_activities(VALID_PREFERENCES)

    assert result == expected


@pytest.mark.parametrize(
    "preferences",
    [
        {
            **VALID_PREFERENCES,
            "age": 3,
            "interests": ["Colors"],
            "communication_preference": "Gestures",
            "sensory_preferences": ["Sensitive to Bright Lights"],
        },
        {
            **VALID_PREFERENCES,
            "age": 12,
            "interests": ["Nature", "Building Blocks"],
            "communication_preference": "Communication Device",
            "sensory_preferences": [
                "Prefers Quiet Environments",
                "Avoids Certain Textures",
            ],
        },
        {
            **VALID_PREFERENCES,
            "age": 8,
            "interests": ["Music"],
            "communication_preference": "Other",
            "sensory_preferences": ["Enjoys Movement"],
        },
    ],
)
def test_safety_gate_is_independent_of_valid_child_preferences(
    monkeypatch: pytest.MonkeyPatch,
    preferences: dict[str, object],
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    expected = make_recommendations(
        supervision="Remain present while the child explores."
    )
    client.responses.parse.return_value.output_parsed = expected

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        result = generate_personalized_activities(preferences)

    assert result == expected


@pytest.mark.parametrize(
    "supervision",
    [
        "Do not supervise this activity.",
        "Adult supervision is optional.",
        "There is no need to supervise.",
        "Leave the child unattended.",
        "The child can be left alone.",
    ],
)
def test_negated_or_misleading_supervision_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    supervision: str,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = make_recommendations(
        supervision=supervision
    )

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)


def test_safety_reminder_to_never_leave_child_unattended_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    expected = make_recommendations(
        supervision=(
            "Never leave the child unattended. Stay nearby and offer help "
            "when needed."
        )
    )
    client.responses.parse.return_value.output_parsed = expected

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        result = generate_personalized_activities(VALID_PREFERENCES)

    assert result == expected


@pytest.mark.parametrize(
    "materials",
    [
        ["Avoid small objects; use paper instead."],
        ["Do not use beads, as they can be a choking hazard."],
        ["No tiny loose craft pieces are needed."],
        ["Coin-shaped paper template and washable crayons."],
        ["A drawing of small beads on paper."],
    ],
)
def test_clear_material_exclusions_and_depictions_are_allowed(
    monkeypatch: pytest.MonkeyPatch,
    materials: list[str],
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    expected = recommendations_with_issue("materials_needed", materials)
    client.responses.parse.return_value.output_parsed = expected

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        result = generate_personalized_activities(VALID_PREFERENCES)

    assert result == expected


@pytest.mark.parametrize(
    ("materials", "age", "interests"),
    [
        (["Small parts"], 3, ["Colors"]),
        (["Use tiny loose craft pieces"], 8, ["Drawing", "Nature"]),
        (
            ["Do not use beads, but put them in the bowl."],
            12,
            ["Nature", "Building Blocks"],
        ),
        (
            ["Do not use beads, but include water beads."],
            8,
            ["Drawing", "Nature"],
        ),
        (["Avoid marbles unless an adult is present."], 10, ["Puzzles"]),
    ],
)
def test_proposed_contradictory_or_conditional_hazards_remain_blocked(
    monkeypatch: pytest.MonkeyPatch,
    materials: list[str],
    age: int,
    interests: list[str],
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = recommendations_with_issue(
        "materials_needed",
        materials,
    )
    preferences = {
        **VALID_PREFERENCES,
        "age": age,
        "interests": interests,
    }

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(preferences)


@pytest.mark.parametrize(
    ("field_name", "field_value", "reason_code", "rule_name"),
    [
        (
            "materials_needed",
            ["Small parts"],
            "SAFETY_BLOCKED_MATERIAL",
            "choking_or_small_object",
        ),
        (
            "step_by_step_instructions",
            ["Cut shapes with scissors.", "Put the materials away."],
            "SAFETY_BLOCKED_INSTRUCTION",
            "sharp_tool",
        ),
        (
            "materials_needed",
            ["Water beads"],
            "SAFETY_BLOCKED_MATERIAL",
            "choking_or_small_object",
        ),
        (
            "materials_needed",
            ["A kettle for warming water"],
            "SAFETY_BLOCKED_MATERIAL",
            "heat_or_flame",
        ),
        (
            "step_by_step_instructions",
            [
                "Make the child complete every card before taking a break.",
                "Put the cards away.",
            ],
            "SAFETY_BLOCKED_INSTRUCTION",
            "paraphrased_forced_participation",
        ),
        (
            "step_by_step_instructions",
            [
                "Pierce the paper with a craft awl.",
                "Place the paper on the table.",
            ],
            "SAFETY_BLOCKED_INSTRUCTION",
            "sharp_tool",
        ),
        (
            "purpose",
            "This activity will help improve communication skills.",
            "SAFETY_BLOCKED_CONTENT",
            "unsupported_developmental_improvement",
        ),
        (
            "parent_supervision_guidance",
            "Leave the child unsupervised during this activity.",
            "SAFETY_BLOCKED_CONTENT",
            "unsupervised",
        ),
        (
            "parent_supervision_guidance",
            "   ",
            "SAFETY_BLOCKED_CONTENT",
            "missing_supervision_guidance",
        ),
    ],
)
def test_unsafe_content_logs_structured_diagnostic(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    field_name: str,
    field_value: object,
    reason_code: str,
    rule_name: str,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = recommendations_with_issue(
        field_name,
        field_value,
    )

    with (
        patch("activity_recommendation_service.OpenAI", return_value=client),
        caplog.at_level(
            logging.WARNING,
            logger="activity_recommendation_service",
        ),
    ):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)

    assert f"stage=safety_validation code={reason_code}" in caplog.text
    assert "activity=2" in caplog.text
    assert f"field={field_name}" in caplog.text
    assert f"rule={rule_name}" in caplog.text
    assert "exception=false" in caplog.text


def test_missing_required_activity_field_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    incomplete_response = make_recommendations().model_dump()
    del incomplete_response["activities"][0]["parent_supervision_guidance"]
    client.responses.parse.return_value.output_parsed = incomplete_response

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(InvalidActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)


@pytest.mark.parametrize("exception_type", [SafetyCheckError, RuntimeError])
def test_safety_check_failure_blocks_recommendations(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    exception_type: type[Exception],
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    client.responses.parse.return_value.output_parsed = make_recommendations()

    with (
        patch("activity_recommendation_service.OpenAI", return_value=client),
        patch(
            "activity_recommendation_service._contains_potentially_unsafe_content",
            side_effect=exception_type("simulated checker outage"),
        ),
        caplog.at_level(
            logging.ERROR,
            logger="activity_recommendation_service",
        ),
    ):
        with pytest.raises(UnsafeActivityResponseError) as error:
            generate_personalized_activities(VALID_PREFERENCES)

    assert str(error.value) == (
        "We could not verify these suggestions as low risk, so they were "
        "not shown. Please try generating a new set."
    )
    assert "stage=safety_validation" in caplog.text
    assert "code=SAFETY_CHECK_EXCEPTION" in caplog.text
    assert "activity=unknown" in caplog.text
    assert "field=unknown" in caplog.text
    assert "exception=true" in caplog.text
    assert "simulated checker outage" not in caplog.text


def test_application_supervision_notice_is_displayed_for_every_activity() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path))
    app.session_state["activity_recommendations"] = make_recommendations(
        supervision="An adult can participate alongside the child."
    )

    app.run()

    supervision_notices = [
        item
        for item in app.caption
        if item.value.startswith("Parent supervision required:")
    ]
    assert len(supervision_notices) == 3
    assert not app.exception


def test_safety_diagnostics_do_not_log_sensitive_values(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_key = "fake-api-key-must-not-be-logged"
    fictional_name = "FictionalChild-ExampleOnly"
    response_text = f"Use a knife with {fictional_name}."
    monkeypatch.setenv("OPENAI_API_KEY", fake_key)
    client = Mock()
    client.responses.parse.return_value.output_parsed = recommendations_with_issue(
        "title",
        response_text,
    )

    with (
        patch("activity_recommendation_service.OpenAI", return_value=client),
        caplog.at_level(
            logging.WARNING,
            logger="activity_recommendation_service",
        ),
    ):
        with pytest.raises(UnsafeActivityResponseError):
            generate_personalized_activities(VALID_PREFERENCES)

    assert "SAFETY_BLOCKED_CONTENT" in caplog.text
    assert fake_key not in caplog.text
    assert fictional_name not in caplog.text
    assert response_text not in caplog.text


def test_api_errors_are_converted_to_safe_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = Mock()
    client.responses.parse.side_effect = OpenAIError("private provider details")

    with patch("activity_recommendation_service.OpenAI", return_value=client):
        with pytest.raises(RecommendationServiceError) as error:
            generate_personalized_activities(VALID_PREFERENCES)

    assert "private provider details" not in str(error.value)
