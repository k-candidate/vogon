from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: int = Field(ge=0, le=100)
    status: Literal["pass", "needs_work", "fail"]
    strengths: list[str]
    issues: list[str]
    suggestions: list[str]


class EvaluateRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class SectionResult(Evaluation):
    section: str


class EvaluateResponse(BaseModel):
    title: str
    source: str
    holistic: Evaluation
    sections: list[SectionResult]
