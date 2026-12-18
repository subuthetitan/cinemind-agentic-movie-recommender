"""Pydantic schemas shared by NLU, the LLM structured outputs and the agent state."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Constraints(BaseModel):
    """HARD constraints: a movie violating any of these is never recommended."""
    runtime_max: Optional[int] = Field(None, ge=30, le=400)
    runtime_min: Optional[int] = Field(None, ge=30, le=400)
    languages: list[str] = []
    include_genres: list[str] = []     # any-of
    exclude_genres: list[str] = []
    year_min: Optional[int] = None
    year_max: Optional[int] = None
    family_friendly: bool = False
    intensity_max: Optional[int] = Field(None, ge=1, le=5)
    exclude_watched: Optional[bool] = None   # None -> use profile default
    exclude_ids: list[str] = []
    actors: list[str] = []             # cast must include one of these

class Intent(BaseModel):
    kind: Literal["recommend", "compare", "watchlist", "profile", "out_of_scope", "chitchat"] = "recommend"
    raw_query: str
    semantic_query: str = ""
    anchors: list[str] = []            # movie ids ("like X")
    compare_ids: list[str] = []
    actors: list[str] = []
    soft_moods: list[str] = []         # SOFT preferences (ranking only)
    avoid_moods: list[str] = []
    constraints: Constraints = Field(default_factory=Constraints)
    is_followup: bool = False
    interpretations: list[str] = []    # human-readable notes, e.g. "'shorter' -> under 139 min"
    source: Literal["offline-rules", "live-llm"] = "offline-rules"

class LLMIntent(BaseModel):
    """What the LIVE LLM must return for intent extraction (validated)."""
    kind: Literal["recommend", "compare", "watchlist", "profile", "out_of_scope", "chitchat"] = "recommend"
    semantic_query: str = ""
    anchor_titles: list[str] = []
    actors: list[str] = []
    soft_moods: list[str] = []
    avoid_moods: list[str] = []
    runtime_max: Optional[int] = None
    runtime_min: Optional[int] = None
    languages: list[str] = []
    include_genres: list[str] = []
    exclude_genres: list[str] = []
    family_friendly: bool = False
    intensity_max: Optional[int] = None
    exclude_watched: Optional[bool] = None
    is_followup: bool = False

class ToolCall(BaseModel):
    tool: str
    args: dict = {}

class LLMPlan(BaseModel):
    tool_calls: list[ToolCall] = Field(default_factory=list, max_length=6)
    rewrite_queries: list[str] = []

class LLMResponse(BaseModel):
    intro: str = Field(max_length=900)
