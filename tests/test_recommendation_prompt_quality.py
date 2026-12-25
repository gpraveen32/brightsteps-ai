from activity_recommendation_service import SYSTEM_PROMPT


def normalized_prompt() -> str:
    return " ".join(SYSTEM_PROMPT.lower().split())


def test_prompt_respects_picture_gesture_and_device_communication() -> None:
    prompt = normalized_prompt()

    assert "for pictures, offer pointing to, matching, or selecting pictures" in prompt
    assert "for gestures, accept gestures or choices" in prompt
    assert "for a communication device, let the child respond with their device" in prompt
    assert "never require spoken words" in prompt


def test_prompt_does_not_assume_or_require_device_reconfiguration() -> None:
    prompt = normalized_prompt()

    assert (
        "do not assume which apps, vocabulary, boards, images, categories, or "
        "words the child's communication device contains"
    ) in prompt
    assert "use the child's familiar, existing communication options" in prompt
    assert (
        "do not require parents to add vocabulary, change settings, or modify "
        "or reconfigure the device"
    ) in prompt


def test_prompt_offers_device_alternatives_and_accepts_participation() -> None:
    prompt = normalized_prompt()

    assert (
        "printed pictures, pointing, gestures, or other methods already "
        "familiar to the child"
    ) in prompt
    assert "device operation must never be required" in prompt
    assert "accept different forms of participation" in prompt


def test_prompt_makes_sorting_categories_clear_and_consistent() -> None:
    prompt = normalized_prompt()

    assert "state one clear, consistent sorting rule" in prompt
    assert "give concrete examples for each category" in prompt
    assert "do not assume the child's communication device has those categories" in prompt


def test_prompt_prioritizes_quiet_activities_for_quiet_preferences() -> None:
    prompt = normalized_prompt()

    assert "activities that do not make or require sound" in prompt
    assert "do not make animal sounds, music, or listening to sounds part" in prompt
    assert "quiet visual or hands-on alternatives" in prompt


def test_prompt_keeps_participation_optional_and_offers_breaks() -> None:
    prompt = normalized_prompt()

    assert "participation must always be optional" in prompt
    assert "pause, take a break, stop, or choose an easier alternative" in prompt
    assert "never require finishing the activity" in prompt


def test_prompt_avoids_guaranteed_developmental_claims() -> None:
    prompt = normalized_prompt()

    assert "do not make therapeutic or developmental claims" in prompt
    assert "or promise that an activity will improve a skill" in prompt
    assert "explore, practice, enjoy, or choose to" in prompt


def test_prompt_prefers_simple_low_risk_materials() -> None:
    prompt = normalized_prompt()

    assert "prefer simple, low-risk everyday materials" in prompt
    assert "do not recommend small loose items" in prompt
    assert (
        "do not assume age or adult supervision makes a hazardous material safe"
    ) in prompt
    assert "list only materials actually used in materials_needed" in prompt
    assert "do not contradict that warning elsewhere" in prompt


def test_prompt_requires_meaningfully_varied_activities() -> None:
    prompt = normalized_prompt()

    assert "make the three activities meaningfully different" in prompt
    assert "do not generate three versions of the same matching" in prompt
    assert "use varied formats" in prompt
