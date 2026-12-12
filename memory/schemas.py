from typing import Literal, Optional
from pydantic import BaseModel, Field


class Candidate(BaseModel):
    """One memory proposed by the extractor."""
    action: Literal["add", "delete"] = "add"
    type: Literal["semantic", "episodic", "procedural"]
    key: Optional[str] = Field(None, description="stable snake_case slot, e.g. preferred_language")
    content: str
    importance: float = Field(0.5, ge=0, le=1)
    tags: list[str] = Field(default_factory=list)
    ttl_days: Optional[int] = None


class Extraction(BaseModel):
    memories: list[Candidate] = Field(default_factory=list)


#==============================================================================
