from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500)

    @field_validator("message")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message cannot be empty")
        return v


class ChatRecommendation(BaseModel):
    title: str
    detail: str


class ChatStructured(BaseModel):
    answer: str
    risk_level: str
    risk_category: str | None = None
    recommendations: list[ChatRecommendation]
    reasoning_summary: str
    environmental_impact: str
    warnings: list[str]
    follow_up_questions: list[str] = []
    disclaimer: str | None = None
    data: dict
    mode: str
    provider: str | None = None
    tools_used: list[str] = []


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    structured: ChatStructured | None = None
    created_at: str
