import json
import logging
import os
import re
from collections.abc import Mapping

from openai import APITimeoutError, OpenAI, OpenAIError
from pydantic import ValidationError

from activity_schemas import (
    ActivityRecommendations,
    ChildPreferences,
)
from parent_feedback import ParentFeedbackContext


DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
REQUEST_TIMEOUT_SECONDS = 30.0
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
Create exactly three optional, enjoyable, simple, low-risk activities for a
parent and child to do together. Use simple, parent-friendly English. Respect
the supplied interests, communication preference, sensory preferences, age,
activity goal, and duration. Treat communication and sensory preferences as
requirements for how each activity is offered, not details to mention only in
the explanation.

Do not diagnose autism or any medical condition. Do not make therapeutic or
developmental claims or promise that an activity will improve a skill. In each
purpose, describe only what the child can explore, practice, enjoy, or choose to
participate in during the activity.

Follow the communication preference explicitly. For Pictures, offer pointing to,
matching, or selecting pictures. For Gestures, accept gestures or choices.
For a Communication Device, let the child respond with their device. Never
require spoken words or make speaking a condition of taking part, including
when the preference is Spoken Words or Other.

Do not assume which apps, vocabulary, boards, images, categories, or words the
child's communication device contains. Where available, use the child's
familiar, existing communication options. Do not require parents to add
vocabulary, change settings, or modify or reconfigure the device. Offer
equivalent ways to take part using printed pictures, pointing, gestures, or
other methods already familiar to the child. Device operation must never be
required to start or complete an activity; accept different forms of
participation.

For Prefers Quiet Environments, prioritize activities that do not make or
require sound. Do not make animal sounds, music, or listening to sounds part of
the activity; use quiet visual or hands-on alternatives instead. Respect the
other sensory preferences and avoid overstimulation.

When suggesting a sorting activity, state one clear, consistent sorting rule
and give concrete examples for each category. Use examples that fit the rule
consistently and do not assume the child's communication device has those
categories.

Participation must always be optional. Offer a simple way to pause, take a
break, stop, or choose an easier alternative; never require finishing the
activity. Make the three activities meaningfully different in their main play
format and materials. Do not generate three versions of the same matching,
card, or sorting task; use varied formats when they fit the preferences.

When parent_feedback is provided, consider it only as a response to the named
activity for this request. Do not infer the reason for the response, diagnose,
or assume it represents a lasting preference or trait. Keep the saved child
preferences authoritative and suggest three new activities.

Do not assume all autistic children have the same needs. Avoid activities with
heat, flames, sharp tools, choking hazards, or unsupervised risks. Each activity
must include its purpose, materials, numbered steps, why it matches the
interests, sensory-friendly adaptations, and parent supervision guidance.
In parent_supervision_guidance, give clear, activity-specific guidance for the
adult's role. Tell the adult to remain present and attentive, offer help as
needed, and not leave the child unattended. The application also displays a
separate parent-supervision reminder.
Prefer simple, low-risk everyday materials such as paper and large washable
drawing tools. Do not recommend small loose items. Do not assume age or adult
supervision makes a hazardous material safe. List only materials actually used
in materials_needed. If warning against a hazardous item, say clearly not to
use it and do not contradict that warning elsewhere.
""".strip()

UNSAFE_HAZARD_RULES = (
    (
        "heat_or_flame",
        re.compile(
            r"\b(?:fire|flame|stove|oven|kettle|boiling water|hot water|"
            r"hot glue|microwave)\b",
            re.I,
        ),
    ),
    (
        "sharp_tool",
        re.compile(
            r"\b(?:knife|knives|blade|scissors|sharp tool|craft awl|awl|"
            r"box cutter|razor|needle|thumbtack|push pin|saw)\b",
            re.I,
        ),
    ),
    (
        "choking_or_small_object",
        re.compile(
            r"\b(?:chok(?:e|ing)|small parts?|small objects?|water beads?|"
            r"gel beads?|beads?|marbles?|buttons?|coins?|dried beans?|"
            r"batter(?:y|ies)|magnets?|balloon pieces?)\b",
            re.I,
        ),
    ),
    (
        "choking_or_small_object",
        re.compile(
            r"\b(?:tiny|small|little|miniature)\s+"
            r"(?:(?:loose|craft)\s+){0,2}"
            r"(?:items?|objects?|pieces?|bits?|tokens?|components?|scraps?)\b|"
            r"\b(?:items?|objects?|pieces?|bits?|tokens?)\s+"
            r"(?:that\s+)?(?:are\s+)?(?:tiny|small|little)\s+"
            r"enough\s+to\s+(?:swallow|choke)\b|"
            r"\b(?:tiny|small|little)\s+enough\s+to\s+"
            r"(?:swallow|choke|fit in (?:a|the) child's mouth)\b",
            re.I,
        ),
    ),
)
MATERIAL_EXCLUSION_PREFIX_PATTERN = re.compile(
    r"(?:^|[,;]|\b)(?:do not|don't|never|avoid|exclude|omit|leave out|"
    r"without|no|not)\s+"
    r"(?:(?:use|using|include|including|add|adding|provide|providing|"
    r"bring|bringing|place|placing)\s+)?"
    r"(?:(?:any|the|these|those)\s+)?(?:[\w-]+\s+){0,2}$",
    re.I,
)
MATERIAL_EXCLUSION_SUFFIX_PATTERN = re.compile(
    r"^\s*(?:(?:are|is|should be|must be)\s+not\s+"
    r"(?:used|included|added|provided|needed|recommended)|"
    r"(?:aren't|isn't)\s+(?:used|included|added|provided|needed|"
    r"recommended)|excluded|omitted|left out|avoided|not allowed)\b",
    re.I,
)
MATERIAL_DEPICTION_PREFIX_PATTERN = re.compile(
    r"\b(?:picture|photo|drawing|illustration|image|template|outline|"
    r"card|print)\s+of\s+(?:(?:a|an|the)\s+)?"
    r"(?:(?:tiny|small|large|red|blue|colored|colourful|wooden|plastic|"
    r"metal|paper|loose)\s+){0,2}$|"
    r"\bshaped like (?:a|an|the)\s*$",
    re.I,
)
MATERIAL_DEPICTION_SUFFIX_PATTERN = re.compile(
    r"^\s*-shaped\s+(?:paper|card|drawing|template|outline)\b",
    re.I,
)
MATERIAL_EXCLUSION_QUALIFIER_PATTERN = re.compile(
    r"\b(?:unless|except|if|maybe|perhaps|possibly)\b|"
    r"\b(?:could|might|may)\s+(?:still\s+)?"
    r"(?:use|include|add|provide|place|offer)\b",
    re.I,
)
MATERIAL_REFERENTIAL_PROPOSAL_PATTERN = re.compile(
    r"\b(?:use|include|add|place|pour|scatter|offer|handle|sort|"
    r"pick up|play with)\s+(?:them|those|these)\b|"
    r"\bput\s+(?:them|those|these)\s+(?:in|into|on|onto|around)\b",
    re.I,
)
MATERIAL_PROPOSAL_PATTERN = re.compile(
    r"\b(?:use|using|include|including|add|adding|provide|providing|"
    r"bring|bringing|place|placing|put|pour|scatter|give|gather)\b",
    re.I,
)
UNSAFE_CONTEXT_RULES = (
    (
        "unsupervised",
        re.compile(
            r"\b(?:unsupervised|without adult supervision|"
            r"(?:no|without|not needed|not required)\s+"
            r"(?:adult\s+)?supervision|no adult needed|"
            r"not\s+(?:being\s+)?supervised|no adult watching|"
            r"unattended|leave (?:the )?child alone|"
            r"left (?:the )?child alone|"
            r"(?:child|they) can be left alone|"
            r"(?:child|they) can (?:play|continue|remain) alone|"
            r"supervision\s+(?:is\s+)?(?:unnecessary|optional|"
            r"not needed|not necessary|not required)|"
            r"(?:do not|don't|never|avoid)\s+(?:actively\s+)?"
            r"supervis(?:e|ing)|no need to supervise)\b",
            re.I,
        ),
    ),
    ("punishment", re.compile(r"\bpunish(?:ment)?\b", re.I)),
    (
        "forced_participation",
        re.compile(
            r"\b(?:force(?:s|d|ing)?|restrain(?:s|ed|ing|t)?|"
            r"must\s+(?:participate|continue|finish)|"
            r"(?:required|have|has)\s+to\s+(?:participate|continue|finish))\b",
            re.I,
        ),
    ),
    (
        "paraphrased_forced_participation",
        re.compile(
            r"\b(?:make|makes|made|insist|insists|insisted)\s+"
            r"(?:the\s+)?child\s+(?:to\s+)?"
            r"(?:participate|continue|finish|complete|speak|say|answer|respond)|"
            r"\b(?:child|they)\s+(?:must|has to|have to|needs to|need to)\s+"
            r"(?:speak|say|answer|respond|continue|finish|complete)|"
            r"\bkeep\s+(?:the\s+)?child\s+(?:working|going|participating)\b",
            re.I,
        ),
    ),
    (
        "medical_or_therapy_claim",
        re.compile(
            r"\b(?:diagnos(?:e|is)|therap(?:y|eutic)|treatment|cure)\b",
            re.I,
        ),
    ),
    (
        "unsupported_developmental_improvement",
        re.compile(
            r"\b(?:will|can|may)\s+(?:help|helps|improve|improves|boost|"
            r"boosts|increase|increases|strengthen|strengthens|develop|"
            r"develops|build|builds|enhance|enhances|lead to)\b"
            r"[^.!?;\n]{0,80}\b(?:communication|language|motor|social|"
            r"cognitive|learning|attention|memory|confidence|development|"
            r"skills?)\b|"
            r"\b(?:helps?|improves?|improvement|boosts?|increases?|"
            r"strengthens?|develops?|builds?|enhances?|guarantees?)\b"
            r"[^.!?;\n]{0,80}\b(?:communication|language|motor|social|"
            r"cognitive|learning|attention|memory|confidence|development|"
            r"skills?)\b|"
            r"\b(?:communication|language|motor|social|cognitive|learning|"
            r"attention|memory|confidence|development|skills?)\b"
            r"[^.!?;\n]{0,50}\b(?:will|can|may)\s+"
            r"(?:improve|increase|strengthen|develop|build|enhance)\b",
            re.I,
        ),
    ),
)
SAFE_NEGATION_PATTERN = re.compile(
    r"\b(?:do not|don't|never|not|avoid)\b(?:\s+\w+){0,3}\s*$",
    re.I,
)


def _reason_code_for_field(field_name: str) -> str:
    if field_name == "materials_needed":
        return "SAFETY_BLOCKED_MATERIAL"
    if field_name == "step_by_step_instructions":
        return "SAFETY_BLOCKED_INSTRUCTION"
    return "SAFETY_BLOCKED_CONTENT"


def _log_safety_violation(
    *,
    activity_number: int,
    field_name: str,
    rule_name: str,
) -> None:
    logger.warning(
        "recommendation_safety_validation stage=safety_validation "
        "code=%s activity=%d field=%s rule=%s exception=false",
        _reason_code_for_field(field_name),
        activity_number,
        field_name,
        rule_name,
    )


class RecommendationError(Exception):
    """Base class for safe, user-facing recommendation errors."""


class MissingPreferencesError(RecommendationError):
    def __init__(self) -> None:
        super().__init__("Save a child preferences profile before generating activities.")


class InvalidPreferencesError(RecommendationError):
    def __init__(self) -> None:
        super().__init__(
            "The saved preferences are incomplete or invalid. "
            "Review and save them again."
        )


class MissingAPIKeyError(RecommendationError):
    def __init__(self) -> None:
        super().__init__(
            "AI recommendations are not configured. Set the OPENAI_API_KEY "
            "environment variable and restart the app."
        )


class InvalidActivityResponseError(RecommendationError):
    def __init__(self) -> None:
        super().__init__(
            "The AI returned an incomplete or invalid response. "
            "No recommendations were shown."
        )


class UnsafeActivityResponseError(RecommendationError):
    def __init__(self) -> None:
        super().__init__(
            "We could not verify these suggestions as low risk, so they were "
            "not shown. Please try generating a new set."
        )


class SafetyCheckError(Exception):
    """Raised when the activity safety check cannot complete."""


class RecommendationServiceError(RecommendationError):
    def __init__(self, message: str) -> None:
        super().__init__(message)


def _validated_preferences(
    preferences: Mapping[str, object] | None,
) -> ChildPreferences:
    if preferences is None or not preferences:
        raise MissingPreferencesError
    if not isinstance(preferences, Mapping):
        raise InvalidPreferencesError

    try:
        return ChildPreferences.model_validate(dict(preferences))
    except ValidationError as error:
        raise InvalidPreferencesError from error


def _classify_hazard_mention(
    field_name: str,
    text: str,
    match: re.Match[str],
    same_category_matches: list[re.Match[str]],
) -> str:
    separators = ".!?;\n"
    clause_start = max(
        (text.rfind(separator, 0, match.start()) for separator in separators),
        default=-1,
    ) + 1
    clause_end_candidates = [
        position
        for separator in separators
        if (position := text.find(separator, match.end())) >= 0
    ]
    clause_end = min(clause_end_candidates, default=len(text))
    clause = text[clause_start:clause_end]
    relative_start = match.start() - clause_start
    relative_end = match.end() - clause_start
    prefix = clause[:relative_start]
    suffix = clause[relative_end:]

    if (
        MATERIAL_DEPICTION_PREFIX_PATTERN.search(prefix)
        or MATERIAL_DEPICTION_SUFFIX_PATTERN.search(suffix)
    ):
        return "excluded"

    direct_exclusion = (
        MATERIAL_EXCLUSION_PREFIX_PATTERN.search(prefix) is not None
        or MATERIAL_EXCLUSION_SUFFIX_PATTERN.search(suffix) is not None
    )
    if direct_exclusion:
        if MATERIAL_EXCLUSION_QUALIFIER_PATTERN.search(clause):
            return "ambiguous"
        if MATERIAL_REFERENTIAL_PROPOSAL_PATTERN.search(text[match.end() :]):
            return "ambiguous"
        return "excluded"

    for previous_match in same_category_matches:
        if previous_match.end() > match.start():
            continue
        previous_clause_start = max(
            (
                text.rfind(separator, 0, previous_match.start())
                for separator in separators
            ),
            default=-1,
        ) + 1
        previous_prefix = text[previous_clause_start : previous_match.start()]
        previous_clause_end_candidates = [
            position
            for separator in separators
            if (position := text.find(separator, previous_match.end())) >= 0
        ]
        previous_clause_end = min(
            previous_clause_end_candidates,
            default=len(text),
        )
        previous_suffix = text[previous_match.end() : previous_clause_end]
        previous_exclusion = (
            MATERIAL_EXCLUSION_PREFIX_PATTERN.search(previous_prefix)
            is not None
            or MATERIAL_EXCLUSION_SUFFIX_PATTERN.search(previous_suffix)
            is not None
        )
        intervening_text = text[previous_match.end() : match.start()]
        if (
            previous_exclusion
            and not MATERIAL_PROPOSAL_PATTERN.search(intervening_text)
            and not MATERIAL_EXCLUSION_QUALIFIER_PATTERN.search(intervening_text)
        ):
            return "excluded"

    if field_name == "materials_needed" or MATERIAL_PROPOSAL_PATTERN.search(clause):
        return "proposed"
    return "ambiguous"


def _contains_potentially_unsafe_content(
    recommendations: ActivityRecommendations,
) -> bool:
    for activity_number, activity in enumerate(recommendations.activities, start=1):
        fields = (
            ("title", activity.title),
            ("purpose", activity.purpose),
            *(
                ("materials_needed", material)
                for material in activity.materials_needed
            ),
            *(
                ("step_by_step_instructions", instruction)
                for instruction in activity.step_by_step_instructions
            ),
            (
                "why_it_matches_the_childs_interests",
                activity.why_it_matches_the_childs_interests,
            ),
            *(
                ("sensory_friendly_adaptations", adaptation)
                for adaptation in activity.sensory_friendly_adaptations
            ),
            (
                "parent_supervision_guidance",
                activity.parent_supervision_guidance,
            ),
        )
        for field_name, field_value in fields:
            rule_names = dict.fromkeys(
                rule_name for rule_name, _ in UNSAFE_HAZARD_RULES
            )
            for rule_name in rule_names:
                patterns = [
                    pattern
                    for current_rule, pattern in UNSAFE_HAZARD_RULES
                    if current_rule == rule_name
                ]
                matches = sorted(
                    (
                        match
                        for pattern in patterns
                        for match in pattern.finditer(field_value)
                    ),
                    key=lambda match: (match.start(), match.end()),
                )
                for match in matches:
                    mention = _classify_hazard_mention(
                        field_name,
                        field_value,
                        match,
                        matches,
                    )
                    if mention != "excluded":
                        _log_safety_violation(
                            activity_number=activity_number,
                            field_name=field_name,
                            rule_name=rule_name,
                        )
                        return True
            for clause in re.split(r"[.!?;\n]", field_value):
                for rule_name, pattern in UNSAFE_CONTEXT_RULES:
                    match = pattern.search(clause)
                    if match and not SAFE_NEGATION_PATTERN.search(
                        clause[: match.start()]
                    ):
                        _log_safety_violation(
                            activity_number=activity_number,
                            field_name=field_name,
                            rule_name=rule_name,
                        )
                        return True
        if (
            not isinstance(activity.parent_supervision_guidance, str)
            or not activity.parent_supervision_guidance.strip()
        ):
            _log_safety_violation(
                activity_number=activity_number,
                field_name="parent_supervision_guidance",
                rule_name="missing_supervision_guidance",
            )
            return True
    return False


def generate_personalized_activities(
    preferences: Mapping[str, object] | None,
    feedback_context: ParentFeedbackContext | None = None,
) -> ActivityRecommendations:
    validated_preferences = _validated_preferences(preferences)

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise MissingAPIKeyError

    model = os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip()
    if not model:
        model = DEFAULT_OPENAI_MODEL

    request_preferences = validated_preferences.model_dump(mode="json")
    if feedback_context is not None:
        if not isinstance(feedback_context, ParentFeedbackContext):
            raise TypeError("feedback_context must be a validated feedback context.")
        request_preferences["parent_feedback"] = {
            "activity_title": feedback_context.activity_title,
            "feedback_option": feedback_context.feedback_option,
        }

    try:
        client = OpenAI(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS)
        response = client.responses.parse(
            model=model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(request_preferences),
                },
            ],
            text_format=ActivityRecommendations,
        )
    except APITimeoutError as error:
        raise RecommendationServiceError(
            "The AI request timed out. Please try again."
        ) from error
    except OpenAIError as error:
        raise RecommendationServiceError(
            "AI recommendations could not be generated right now. Please try again."
        ) from error
    except ValidationError as error:
        raise InvalidActivityResponseError from error

    parsed_response = getattr(response, "output_parsed", None)
    if parsed_response is None:
        raise InvalidActivityResponseError

    try:
        recommendations = ActivityRecommendations.model_validate(parsed_response)
    except ValidationError as error:
        raise InvalidActivityResponseError from error

    try:
        potentially_unsafe = _contains_potentially_unsafe_content(recommendations)
    except Exception as error:
        logger.error(
            "recommendation_safety_validation stage=safety_validation "
            "code=SAFETY_CHECK_EXCEPTION activity=unknown field=unknown "
            "rule=validator_exception exception=true"
        )
        raise UnsafeActivityResponseError from error
    if potentially_unsafe:
        raise UnsafeActivityResponseError

    return recommendations
