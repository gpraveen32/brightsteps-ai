import streamlit as st

from animal_matching_game import render_animal_matching_game
from activity_recommendation_service import (
    RecommendationError,
    generate_personalized_activities,
)
from parent_feedback import (
    SAVED_FEEDBACK_KEY,
    FeedbackValidationError,
    feedback_context_from_saved,
    render_parent_feedback,
)
from preference_validation import has_selected_interest


ACTIVITY_GENERATION_NOTICE_KEY = "activity_generation_notice"
PARENT_SUPERVISION_NOTICE = (
    "Parent supervision required: Stay with the child and supervise throughout "
    "the activity. Pause or stop if the child wants to."
)


def generate_recommendations(*, use_feedback: bool = False) -> None:
    preferences = st.session_state.get("child_preferences")
    if not preferences:
        st.error("Save a child preferences profile before generating activities.")
        return

    feedback_context = None
    if use_feedback:
        try:
            feedback_context = feedback_context_from_saved(
                st.session_state.get(SAVED_FEEDBACK_KEY)
            )
        except FeedbackValidationError as error:
            st.error(str(error))
            return

    st.session_state.pop("activity_recommendations", None)
    try:
        with st.spinner("Creating personalized activity ideas..."):
            recommendations = generate_personalized_activities(
                preferences,
                feedback_context=feedback_context,
            )
    except RecommendationError as error:
        st.error(str(error))
        return

    st.session_state["activity_recommendations"] = recommendations
    if use_feedback:
        st.session_state[ACTIVITY_GENERATION_NOTICE_KEY] = (
            "New activities generated using your feedback."
        )
    if not use_feedback:
        st.session_state.pop(SAVED_FEEDBACK_KEY, None)
    st.rerun()


st.set_page_config(
    page_title="BrightSteps AI",
    layout="centered",
)

st.title("BrightSteps AI")
st.write(
    "Welcome! Explore gentle learning and play ideas designed to support "
    "each child's interests."
)

st.header("Parent Dashboard")
st.write("A simple place to explore example preferences and activity ideas.")

st.subheader("Child Preferences Profile")
st.caption(
    "Choose preferences to personalize activity ideas. Do not enter a child's "
    "name or medical information."
)

with st.form("child_preferences_form"):
    child_age = st.selectbox("Child's age", options=range(3, 13))
    interests = st.multiselect(
        "Interests",
        options=[
            "Animals",
            "Cars",
            "Music",
            "Puzzles",
            "Colors",
            "Drawing",
            "Nature",
            "Building Blocks",
        ],
    )
    communication_preference = st.selectbox(
        "Communication preference",
        options=[
            "Spoken Words",
            "Pictures",
            "Gestures",
            "Communication Device",
            "Other",
        ],
    )
    sensory_preferences = st.multiselect(
        "Sensory preferences",
        options=[
            "Prefers Quiet Environments",
            "Sensitive to Bright Lights",
            "Avoids Certain Textures",
            "Enjoys Movement",
            "No Specific Preference",
        ],
    )
    activity_goal = st.selectbox(
        "Activity goal",
        options=[
            "Matching",
            "Problem Solving",
            "Communication Through Play",
            "Creativity",
            "Daily Living Skills",
        ],
    )
    activity_duration = st.selectbox(
        "Preferred activity duration (minutes)",
        options=[5, 10, 15, 20],
    )
    save_preferences = st.form_submit_button("Save Preferences")

if save_preferences:
    if not has_selected_interest(interests):
        st.error("Please select at least one interest before saving.")
    else:
        st.session_state["child_preferences"] = {
            "age": child_age,
            "interests": interests,
            "communication_preference": communication_preference,
            "sensory_preferences": sensory_preferences,
            "activity_goal": activity_goal,
            "activity_duration": activity_duration,
        }
        st.session_state.pop("activity_recommendations", None)
        st.session_state.pop(SAVED_FEEDBACK_KEY, None)
        st.success("Preferences saved for this session.")

saved_preferences = st.session_state.get("child_preferences")
if saved_preferences:
    st.markdown("#### Saved Preferences")
    st.write(f"**Age:** {saved_preferences['age']}")
    st.write(f"**Interests:** {', '.join(saved_preferences['interests'])}")
    st.write(
        "**Communication preference:** "
        f"{saved_preferences['communication_preference']}"
    )
    sensory_summary = (
        ", ".join(saved_preferences["sensory_preferences"]) or "None selected"
    )
    st.write(f"**Sensory preferences:** {sensory_summary}")
    st.write(f"**Activity goal:** {saved_preferences['activity_goal']}")
    st.write(
        "**Preferred duration:** "
        f"{saved_preferences['activity_duration']} minutes"
    )

st.subheader("AI Activity Recommendations")
st.caption(
    "Suggestions are optional. A parent should review each activity for the "
    "child's needs and supervise it before trying."
)
generate_clicked = st.button(
    "Generate Personalized Activities",
    key="generate_personalized_activities",
)

recommendations = st.session_state.get("activity_recommendations")
regenerate_clicked = False
if recommendations:
    regenerate_clicked = st.button(
        "Regenerate Activities",
        key="regenerate_personalized_activities",
    )

if generate_clicked or regenerate_clicked:
    generate_recommendations()

recommendations = st.session_state.get("activity_recommendations")
if recommendations:
    generation_notice = st.session_state.pop(
        ACTIVITY_GENERATION_NOTICE_KEY,
        None,
    )
    if generation_notice:
        st.success(generation_notice)
    st.info(
        "These are suggestions, not approved instructions. "
        "Review and adapt them before use."
    )
    for index, activity in enumerate(recommendations.activities, start=1):
        with st.container(border=True):
            st.markdown(f"#### Activity {index}")
            st.write(activity.title)
            st.markdown("**Purpose**")
            st.write(activity.purpose)
            st.markdown("**Materials needed**")
            st.write("\n".join(f"- {item}" for item in activity.materials_needed))
            st.markdown("**Step-by-step instructions**")
            st.write(
                "\n".join(
                    f"{step}. {instruction}"
                    for step, instruction in enumerate(
                        activity.step_by_step_instructions,
                        start=1,
                    )
                )
            )
            st.markdown("**Why it matches the child's interests**")
            st.write(activity.why_it_matches_the_childs_interests)
            st.markdown("**Sensory-friendly adaptations**")
            st.write(
                "\n".join(
                    f"- {adaptation}"
                    for adaptation in activity.sensory_friendly_adaptations
                )
            )
            st.markdown("**Parent supervision guidance**")
            st.write(activity.parent_supervision_guidance)
            st.caption(PARENT_SUPERVISION_NOTICE)

if render_parent_feedback(st.session_state, recommendations):
    generate_recommendations(use_feedback=True)

with st.container():
    st.subheader("Fictional sample profile")
    st.write("Riley enjoys picture cards and calm, predictable activities.")
    st.caption("This example is fictional. No child information is collected.")

st.subheader("Activity idea")
st.write("Try matching picture cards of familiar objects at a comfortable pace.")
st.caption("This is a sample idea, not an AI-generated recommendation.")

st.header("Children's Learning Area")
render_animal_matching_game()

st.divider()
st.warning(
    "BrightSteps AI is an educational prototype, not a medical or therapy "
    "application. It does not provide medical advice or treatment."
)
