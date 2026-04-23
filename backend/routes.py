from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

try:
    from .ai.evaluator import evaluate_answer
    from .database import InterviewSession, Question, get_db
    from .models import AnswerSubmit, EvaluationResponse, InterviewStart
    from .stt_tts.stt import speech_to_text
    from .stt_tts.tts import text_to_speech
except ImportError:
    from ai.evaluator import evaluate_answer
    from database import InterviewSession, Question, get_db
    from models import AnswerSubmit, EvaluationResponse, InterviewStart
    from stt_tts.stt import speech_to_text
    from stt_tts.tts import text_to_speech


class EvaluateRequest(BaseModel):
    question: str
    answer: str
    job_role: str
    language: str = "en-IN"


router = APIRouter()


@router.post("/start_interview", response_model=dict)
async def start_interview(data: InterviewStart, db: Session = Depends(get_db)):
    session_id = str(uuid.uuid4())
    session = InterviewSession(
        candidate_name=data.candidate_name,
        job_role=data.job_role,
        session_id=session_id,
        created_at=datetime.utcnow(),
        status="active",
    )
    db.add(session)
    db.commit()

    first_question = Question(
        session_id=session_id,
        question_text=f"Tell me about your experience with {data.job_role}.",
        timestamp=datetime.utcnow(),
    )
    db.add(first_question)
    db.commit()

    return {"session_id": session_id, "message": "Interview started. First question added."}


@router.post("/submit_answer", response_model=EvaluationResponse)
async def submit_answer(data: AnswerSubmit, db: Session = Depends(get_db)):
    question = (
        db.query(Question)
        .filter(Question.session_id == data.session_id)
        .order_by(Question.timestamp.desc())
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="No active question")

    job_session = db.query(InterviewSession).filter(InterviewSession.session_id == data.session_id).first()
    if not job_session:
        raise HTTPException(status_code=404, detail="Interview session not found")

    previous_answers = [
        item.answer_text
        for item in db.query(Question)
        .filter(Question.session_id == data.session_id)
        .order_by(Question.timestamp.asc())
        .all()
        if item.answer_text
    ]
    eval_data = evaluate_answer(
        question.question_text,
        data.answer,
        job_session.job_role,
        candidate_name=job_session.candidate_name,
        previous_answers=previous_answers,
    )

    question.answer_text = data.answer
    question.score = eval_data["score"]
    question.feedback = eval_data["feedback"]
    db.commit()

    return EvaluationResponse(
        score=eval_data["score"],
        feedback=eval_data["feedback"],
        next_question=eval_data.get("next_question"),
    )


@router.get("/session/{session_id}")
async def get_session(session_id: str, db: Session = Depends(get_db)):
    session = db.query(InterviewSession).filter(InterviewSession.session_id == session_id).first()
    questions = db.query(Question).filter(Question.session_id == session_id).all()
    return {"session": session, "questions": questions}


@router.post("/evaluate")
async def evaluate_endpoint(request: EvaluateRequest):
    return evaluate_answer(
        request.question,
        request.answer,
        request.job_role,
        request.language,
        return_structured=True,
    )


@router.post("/stt")
async def stt_endpoint(file: UploadFile = File(...)):
    audio_bytes = await file.read()
    text = speech_to_text(audio_bytes)
    return {"text": text}


@router.post("/tts/{text}")
async def tts_endpoint(text: str):
    text_to_speech(text)
    return {"message": "TTS played locally"}
