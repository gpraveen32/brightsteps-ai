from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Interest = Literal[
    "Animals",
    "Cars",
    "Music",
    "Puzzles",
    "Colors",
    "Drawing",
    "Nature",
    "Building Blocks",
]
CommunicationPreference = Literal[
    "Spoken Words",
    "Pictures",
    "Gestures",
    "Communication Device",
    "Other",
]
SensoryPreference = Literal[
    "Prefers Quiet Environments",
    "Sensitive to Bright Lights",
    "Avoids Certain Textures",
    "Enjoys Movement",
    "No Specific Preference",
]
ActivityGoal = Literal[
    "Matching",
    "Problem Solving",
    "Communication Through Play",
    "Creativity",
    "Daily Living Skills",
]


class ChildPreferences(BaseModel):
    model_config = ConfigDict(extra="ignore")

    age: int = Field(strict=True, ge=3, le=12)
    interests: list[Interest] = Field(min_length=1, max_length=8)
    communication_preference: CommunicationPreference
    sensory_preferences: list[SensoryPreference] = Field(max_length=5)
    activity_goal: ActivityGoal
    activity_duration: Literal[5, 10, 15, 20]


class ActivityRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=100)
    purpose: str = Field(min_length=1, max_length=500)
    materials_needed: list[str] = Field(min_length=1, max_length=10)
    step_by_step_instructions: list[str] = Field(min_length=2, max_length=8)
    why_it_matches_the_childs_interests: str = Field(min_length=1, max_length=500)
    sensory_friendly_adaptations: list[str] = Field(min_length=1, max_length=8)
    parent_supervision_guidance: str = Field(min_length=1, max_length=500)


class ActivityRecommendations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activities: list[ActivityRecommendation] = Field(min_length=3, max_length=3)
