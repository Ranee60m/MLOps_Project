from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .guardrails import check_question


class Customer(BaseModel):
    """The five inputs accepted by Project 1 POST /predict."""

    model_config = ConfigDict(extra="forbid", strict=True)
    tenure_months: int = Field(ge=0, le=120)
    monthly_charges: float = Field(gt=0, le=1000)
    contract: Literal["month-to-month", "one-year", "two-year"]
    internet_service: Literal["dsl", "fiber", "none"]
    support_calls: int = Field(ge=0, le=50)


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    customer: Customer
    question: str = Field(min_length=1, max_length=300)
    language: Literal["en", "ar"]

    _check_question = field_validator("question")(check_question)


class Prediction(BaseModel):
    model_config = ConfigDict(strict=True)
    churn_probability: float = Field(ge=0, le=1)
    model_version: str = Field(min_length=1, max_length=100)


class ChatMessage(BaseModel):
    content: str


class Generation(BaseModel):
    """The fields we use from a non-streamed Ollama chat response."""

    model_config = ConfigDict(strict=True)
    model: str
    done: Literal[True]
    message: ChatMessage
    prompt_eval_count: int = Field(ge=0)
    eval_count: int = Field(ge=0)


class Advice(Prediction):
    answer: str
    action_id: str
    retrieved_ids: list[str]
    llm_model: str
    input_tokens: int
    output_tokens: int
