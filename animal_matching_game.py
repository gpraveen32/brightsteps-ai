from collections.abc import MutableMapping
from dataclasses import dataclass

import streamlit as st


GAME_ACTIVE_KEY = "animal_matching_game_active"
GAME_ROUND_INDEX_KEY = "animal_matching_game_round_index"
GAME_FEEDBACK_KEY = "animal_matching_game_feedback"
GAME_FEEDBACK_KIND_KEY = "animal_matching_game_feedback_kind"
GAME_CONTAINER_KEY = "animal_matching_game"


@dataclass(frozen=True)
class Animal:
    name: str
    icon: str


@dataclass(frozen=True)
class AnimalRound:
    target: Animal
    choices: tuple[Animal, Animal, Animal]


CAT = Animal("Cat", "🐱")
DOG = Animal("Dog", "🐶")
BIRD = Animal("Bird", "🐦")
RABBIT = Animal("Rabbit", "🐰")
FISH = Animal("Fish", "🐟")
TURTLE = Animal("Turtle", "🐢")

ANIMAL_ROUNDS = (
    AnimalRound(target=CAT, choices=(CAT, DOG, BIRD)),
    AnimalRound(target=DOG, choices=(RABBIT, DOG, TURTLE)),
    AnimalRound(target=BIRD, choices=(FISH, BIRD, CAT)),
    AnimalRound(target=RABBIT, choices=(RABBIT, TURTLE, DOG)),
    AnimalRound(target=FISH, choices=(BIRD, FISH, TURTLE)),
)


def start_game(state: MutableMapping[str, object]) -> None:
    state[GAME_ACTIVE_KEY] = True
    state[GAME_ROUND_INDEX_KEY] = 0
    state.pop(GAME_FEEDBACK_KEY, None)
    state.pop(GAME_FEEDBACK_KIND_KEY, None)


def current_round(state: MutableMapping[str, object]) -> AnimalRound | None:
    if not state.get(GAME_ACTIVE_KEY, False):
        return None

    round_index = state.get(GAME_ROUND_INDEX_KEY)
    if not isinstance(round_index, int) or not 0 <= round_index < len(ANIMAL_ROUNDS):
        raise RuntimeError("The animal matching game state is invalid.")
    return ANIMAL_ROUNDS[round_index]


def select_animal(
    state: MutableMapping[str, object],
    selected_name: str,
) -> bool:
    game_round = current_round(state)
    if game_round is None:
        raise RuntimeError("Start the animal matching game before choosing an animal.")
    if selected_name not in {animal.name for animal in game_round.choices}:
        raise ValueError("Choose one of the animals shown for this round.")

    is_match = selected_name == game_round.target.name
    state[GAME_FEEDBACK_KEY] = (
        "You found a match!"
        if is_match
        else "Let's try another picture."
    )
    state[GAME_FEEDBACK_KIND_KEY] = "success" if is_match else "neutral"
    return is_match


def next_animal(state: MutableMapping[str, object]) -> None:
    if current_round(state) is None:
        return
    round_index = state.get(GAME_ROUND_INDEX_KEY)
    if not isinstance(round_index, int):
        raise RuntimeError("The animal matching game state is invalid.")
    state[GAME_ROUND_INDEX_KEY] = (round_index + 1) % len(ANIMAL_ROUNDS)
    state.pop(GAME_FEEDBACK_KEY, None)
    state.pop(GAME_FEEDBACK_KIND_KEY, None)


def restart_game(state: MutableMapping[str, object]) -> None:
    start_game(state)


def exit_game(state: MutableMapping[str, object]) -> None:
    state[GAME_ACTIVE_KEY] = False
    state.pop(GAME_FEEDBACK_KEY, None)
    state.pop(GAME_FEEDBACK_KIND_KEY, None)


def render_animal_matching_game() -> None:
    with st.container(key=GAME_CONTAINER_KEY):
        st.markdown(
            """
            <style>
            .st-key-animal_matching_game [data-testid="stButton"] button {
                min-height: 3.25rem;
                border-radius: 0.75rem;
                font-size: 1.1rem;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        if not st.session_state.get(GAME_ACTIVE_KEY, False):
            st.write(
                "This game is optional. Choose a picture if you would like "
                "to play. You can stop at any time."
            )
            if st.button(
                "Start Game",
                key="animal_matching_game_start",
                use_container_width=True,
            ):
                start_game(st.session_state)
                st.rerun()
            return

        game_round = current_round(st.session_state)
        if game_round is None:
            st.error("The game is not active. Start a new game to continue.")
            return

        st.write("Find the animal that matches this picture.")
        st.markdown(
            f"### Target animal: {game_round.target.icon} {game_round.target.name}"
        )
        choice_columns = st.columns(3)
        for column, animal in zip(choice_columns, game_round.choices):
            with column:
                if st.button(
                    f"{animal.icon} {animal.name}",
                    key=(
                        f"animal_matching_choice_"
                        f"{st.session_state[GAME_ROUND_INDEX_KEY]}_{animal.name}"
                    ),
                    help=f"Choose {animal.name}",
                    use_container_width=True,
                ):
                    select_animal(st.session_state, animal.name)
                    st.rerun()

        feedback = st.session_state.get(GAME_FEEDBACK_KEY)
        if feedback:
            if st.session_state.get(GAME_FEEDBACK_KIND_KEY) == "success":
                st.success(feedback)
            else:
                st.info(feedback)

        control_columns = st.columns(3)
        with control_columns[0]:
            if st.button(
                "Next Animal",
                key="animal_matching_game_next",
                use_container_width=True,
            ):
                next_animal(st.session_state)
                st.rerun()
        with control_columns[1]:
            if st.button(
                "Restart Game",
                key="animal_matching_game_restart",
                use_container_width=True,
            ):
                restart_game(st.session_state)
                st.rerun()
        with control_columns[2]:
            if st.button(
                "Exit Game",
                key="animal_matching_game_exit",
                use_container_width=True,
            ):
                exit_game(st.session_state)
                st.rerun()
