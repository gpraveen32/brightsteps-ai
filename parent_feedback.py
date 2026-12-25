from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass

import streamlit as st

from activity_schemas import ActivityRecommendations


FEEDBACK_OPTIONS = (
    "Enjoyed the activity",
    "Neutral",
    "Prefer another activity",
    "Needed a break",
)
SAVED_FEEDBACK_KEY = "parent_activity_feedback"


class FeedbackValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ParentFeedbackContext:
    activity_title: str
    feedback_option: str

    def __post_init__(self) -> None:
        if not isinstance(self.activity_title, str) or not self.activity_title.strip():
            raise ValueError("Feedback must be associated with an activity.")
        if len(self.activity_title) > 100:
            raise ValueError("The selected activity title is invalid.")
        if (
            not isinstance(self.feedback_option, str)
            or self.feedback_option not in FEEDBACK_OPTIONS
        ):
            raise ValueError("Choose one of the feedback options.")


def save_parent_feedback(
    state: MutableMapping[str, object],
    recommendations: ActivityRecommendations | None,
    activity_index: int | None,
    feedback_option: str | None,
) -> dict[str, object]:
    if recommendations is None or not recommendations.activities:
        raise FeedbackValidationError(
            "Generate activities before saving feedback."
        )
    if (
        not isinstance(activity_index, int)
        or isinstance(activity_index, bool)
        or not 0 <= activity_index < len(recommendations.activities)
    ):
        raise FeedbackValidationError("Choose an activity before saving feedback.")
    if feedback_option not in FEEDBACK_OPTIONS:
        raise FeedbackValidationError("Choose a feedback option.")

    activity = recommendations.activities[activity_index]
    saved_feedback = {
        "activity_index": activity_index,
        "activity_title": activity.title,
        "feedback_option": feedback_option,
    }
    state[SAVED_FEEDBACK_KEY] = saved_feedback
    return saved_feedback


def feedback_context_from_saved(
    saved_feedback: object,
) -> ParentFeedbackContext:
    if not isinstance(saved_feedback, Mapping):
        raise FeedbackValidationError("Save parent feedback before generating.")
    activity_title = saved_feedback.get("activity_title")
    feedback_option = saved_feedback.get("feedback_option")
    if not isinstance(activity_title, str) or not isinstance(feedback_option, str):
        raise FeedbackValidationError(
            "The saved feedback is incomplete. Save it again before generating."
        )
    try:
        return ParentFeedbackContext(
            activity_title=activity_title,
            feedback_option=feedback_option,
        )
    except ValueError as error:
        raise FeedbackValidationError(
            "The saved feedback is incomplete. Save it again before generating."
        ) from error


def render_parent_feedback(
    state: MutableMapping[str, object],
    recommendations: ActivityRecommendations | None,
) -> bool:
    state.pop("parent_feedback_comment", None)
    saved_feedback = state.get(SAVED_FEEDBACK_KEY)
    if isinstance(saved_feedback, MutableMapping):
        saved_feedback.pop("comment", None)

    st.subheader("Parent Feedback")
    activities = recommendations.activities if recommendations else []
    if not activities:
        st.info("Generate personalized activities before saving feedback.")

    activity_options: list[int | None] = [None, *range(len(activities))]

    def format_activity(index: int | None) -> str:
        if index is None:
            return "Choose an activity"
        return f"Activity {index + 1}: {activities[index].title}"

    with st.form("parent_activity_feedback_form"):
        selected_activity = st.selectbox(
            "Activity",
            options=activity_options,
            format_func=format_activity,
            disabled=not activities,
            key="parent_feedback_activity_select",
        )
        selected_feedback = st.selectbox(
            "How did this activity go?",
            options=(None, *FEEDBACK_OPTIONS),
            format_func=lambda option: option or "Choose feedback",
            disabled=not activities,
            key="parent_feedback_option_select",
        )
        save_clicked = st.form_submit_button(
            "Save Feedback",
            disabled=not activities,
        )

    st.caption(
        "Feedback is not a diagnosis or assessment. Feedback choices are saved "
        "in this session only; no free-text comments are collected."
    )
    if save_clicked:
        try:
            save_parent_feedback(
                state,
                recommendations,
                selected_activity,
                selected_feedback,
            )
        except FeedbackValidationError as error:
            st.error(str(error))
        else:
            st.success("Feedback saved for this activity.")

    saved_feedback = state.get(SAVED_FEEDBACK_KEY)
    if isinstance(saved_feedback, Mapping):
        _show_saved_feedback(saved_feedback)

    can_generate = (
        bool(state.get("child_preferences"))
        and isinstance(saved_feedback, Mapping)
    )
    st.caption(
        "To generate new activities, BrightSteps AI sends the saved preferences, "
        "selected activity title, and feedback choice to OpenAI. "
        "Do not enter identifying information."
    )
    return st.button(
        "Generate Activities Using Feedback",
        key="generate_activities_using_feedback",
        disabled=not can_generate,
    )


def _show_saved_feedback(saved_feedback: Mapping[str, object]) -> None:
    st.markdown("#### Saved Feedback")
    st.write(f"**Activity:** {saved_feedback['activity_title']}")
    st.write(f"**Response:** {saved_feedback['feedback_option']}")
