from pydantic import BaseModel
from typing import Optional

class InterviewStart(BaseModel):
    candidate_name: str
    job_role: str

class AnswerSubmit(BaseModel):
    session_id: str
    answer: str

class EvaluationResponse(BaseModel):
    score: float
    feedback: str
    next_question: Optional[str]
