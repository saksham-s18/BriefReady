"""Request bodies for the analyses API."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.schemas.analysis import ProjectType, ReviewStatus


def _usable(value: str) -> str:
    """Reject blank text and lone surrogates; keep everything else exactly as sent."""
    if not value.strip():
        raise ValueError("must not be blank")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("must be valid Unicode text") from None
    return value


Text = Annotated[str, AfterValidator(_usable)]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateAnalysis(_Body):
    brief: Text = Field(description="The client's request, exactly as received.")
    project_type: ProjectType | None = Field(
        default=None, description="Leave out to let the backend infer it."
    )


class ReviewItem(_Body):
    review_status: ReviewStatus
    revision: int = Field(description="The item revision you reviewed. Stale ones get 409.")
    note: Text | None = Field(default=None, max_length=1000)


class EditItem(_Body):
    revision: int
    title: Text | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _valid_wording(self) -> "EditItem":
        if self.title is None and self.description is None:
            raise ValueError("give a title or a description")
        if self.description:
            _usable(self.description)
        return self


class RecordAnswer(_Body):
    answer: Text = Field(max_length=2000, description="The client's words, exactly as given.")
    decision_id: str | None = None
    contradiction_id: str | None = None

    @model_validator(mode="after")
    def _one_target(self) -> "RecordAnswer":
        if (self.decision_id is None) == (self.contradiction_id is None):
            raise ValueError("give exactly one of decision_id and contradiction_id")
        return self


class SampleBrief(BaseModel):
    id: str
    title: str
    project_type: ProjectType
    brief: str


class SampleList(BaseModel):
    samples: list[SampleBrief]


class ErrorBody(BaseModel):
    detail: str | list[dict]
    code: str
    request_id: str
