import uuid
from datetime import datetime

import streamlit as st

try:
    from .ai.evaluator import evaluate_answer
    from .config import settings
    from .database import Base, InterviewSession, Question, SessionLocal, engine
    from .stt_tts.stt import speech_to_text
    from .stt_tts.tts import text_to_speech
except ImportError:
    from ai.evaluator import evaluate_answer
    from config import settings
    from database import Base, InterviewSession, Question, SessionLocal, engine
    from stt_tts.stt import speech_to_text
    from stt_tts.tts import text_to_speech


st.set_page_config(page_title="VoiceBot Interview - Local LLM", layout="wide")


def ensure_db_session():
    if "db" not in st.session_state:
        Base.metadata.create_all(bind=engine)
        st.session_state.db = SessionLocal()
    return st.session_state.db


def get_active_session(db):
    session_id = st.session_state.get("session_id")
    if not session_id:
        return None
    return db.query(InterviewSession).filter(InterviewSession.session_id == session_id).first()


def get_session_questions(db, session_id: str) -> list[Question]:
    return (
        db.query(Question)
        .filter(Question.session_id == session_id)
        .order_by(Question.timestamp.asc())
        .all()
    )


def get_current_question(db, session_id: str):
    return (
        db.query(Question)
        .filter(Question.session_id == session_id, Question.answer_text.is_(None))
        .order_by(Question.timestamp.desc())
        .first()
    )


def start_interview(db, candidate_name: str, job_role: str):
    session_id = str(uuid.uuid4())
    session = InterviewSession(
        candidate_name=candidate_name,
        job_role=job_role,
        session_id=session_id,
        created_at=datetime.utcnow(),
        status="active",
    )
    first_question = Question(
        session_id=session_id,
        question_text=(
            f"{job_role} ke saath apne experience ke baare mein bataiye."
            if settings.default_language == "hi-IN"
            else f"Tell me about your experience with {job_role}."
        ),
        timestamp=datetime.utcnow(),
    )
    db.add(session)
    db.add(first_question)
    db.commit()
    st.session_state.session_id = session_id
    st.session_state.pop("draft_answer", None)
    st.rerun()


def submit_answer(db, active_session: InterviewSession, current_q: Question, answer: str):
    previous_answers = [
        item.answer_text
        for item in get_session_questions(db, active_session.session_id)
        if item.answer_text
    ]
    eval_result = evaluate_answer(
        current_q.question_text,
        answer,
        active_session.job_role,
        settings.default_language,
        active_session.candidate_name,
        previous_answers,
    )
    current_q.answer_text = answer
    current_q.score = eval_result["score"]
    current_q.feedback = eval_result["feedback"]

    next_q = eval_result.get("next_question")
    if next_q:
        db.add(
            Question(
                session_id=active_session.session_id,
                question_text=next_q,
                timestamp=datetime.utcnow(),
            )
        )
    else:
        active_session.status = "completed"

    db.commit()
    text_to_speech(f"Score: {eval_result['score']}/10. {eval_result['feedback']}")
    st.session_state.pop("draft_answer", None)
    st.rerun()


def render_conversation(questions: list[Question]):
    for index, question in enumerate(questions, start=1):
        with st.chat_message("assistant"):
            st.markdown(f"**Interviewer {index}**")
            st.write(question.question_text)
            if st.button("Replay Question", key=f"replay_question_{question.id}"):
                playback_result = text_to_speech(question.question_text)
                if playback_result != "TTS completed":
                    st.warning(playback_result)

        if question.answer_text:
            with st.chat_message("user"):
                st.markdown("**Candidate**")
                st.write(question.answer_text)
                if st.button("Replay Answer", key=f"replay_answer_{question.id}"):
                    playback_result = text_to_speech(question.answer_text)
                    if playback_result != "TTS completed":
                        st.warning(playback_result)

        if question.feedback:
            with st.chat_message("assistant"):
                st.markdown("**Feedback**")
                st.write(f"Score: {question.score}/10")
                st.write(question.feedback)
                if st.button("Replay Feedback", key=f"replay_feedback_{question.id}"):
                    playback_result = text_to_speech(question.feedback)
                    if playback_result != "TTS completed":
                        st.warning(playback_result)


db = ensure_db_session()

st.sidebar.title("Settings")
local_model = st.sidebar.text_input("Local LLM Model", value=settings.local_llm_model)
local_url = st.sidebar.text_input("Local LLM URL", value=settings.local_llm_url)
selected_language = st.sidebar.selectbox(
    "Interview Language",
    options=["en-IN", "hi-IN"],
    index=0 if settings.default_language == "en-IN" else 1,
)
if local_model:
    settings.local_llm_model = local_model
if local_url:
    settings.local_llm_url = local_url
settings.default_language = selected_language

if st.sidebar.button("Clear DB (Caution!)"):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    st.session_state.pop("session_id", None)
    st.session_state.pop("draft_answer", None)
    st.rerun()

st.sidebar.info("Pure Python: Streamlit + Whisper + local LLM + pyttsx3 + SQLite")

st.title("VoiceBot Interview Assistant")
st.caption("Practice interviews in a conversation-style flow with local LLM feedback in English or Hindi.")

active_session = get_active_session(db)
tab_chat, tab_sessions = st.tabs(["Conversation", "Sessions"])

with tab_chat:
    if not active_session:
        st.subheader("Start a New Interview")
        candidate_name = st.text_input(
            "Candidate Name" if settings.default_language == "en-IN" else "Candidate Name / Ummedvar ka naam",
            key="candidate_name",
        )
        job_role = st.text_input(
            "Job Role" if settings.default_language == "en-IN" else "Job Role / Bhumika",
            key="job_role",
        )
        if st.button("Begin Conversation", type="primary"):
            if candidate_name.strip() and job_role.strip():
                start_interview(db, candidate_name.strip(), job_role.strip())
            else:
                st.warning(
                    "Enter both candidate name and job role to begin."
                    if settings.default_language == "en-IN"
                    else "Shuru karne ke liye candidate name aur job role dono bharen."
                )
    else:
        st.markdown(
            f"**Candidate:** {active_session.candidate_name}  |  "
            f"**Role:** {active_session.job_role}  |  "
            f"**Session:** `{active_session.session_id[:8]}`"
        )

        questions = get_session_questions(db, active_session.session_id)
        render_conversation(questions)

        current_q = get_current_question(db, active_session.session_id)
        if current_q:
            st.divider()
            st.subheader("Your Reply" if settings.default_language == "en-IN" else "Aapka uttar")

            if hasattr(st, "audio_input"):
                recorded_audio = st.audio_input(
                    "Record Reply" if settings.default_language == "en-IN" else "Mic se uttar record karein",
                    key=f"recorded_audio_{active_session.session_id}_{current_q.id}",
                )
                if recorded_audio:
                    with st.spinner("Transcribing recorded audio..."):
                        try:
                            st.session_state.draft_answer = speech_to_text(recorded_audio.read())
                        except RuntimeError as exc:
                            st.error(str(exc))
                            st.session_state.draft_answer = st.session_state.get("draft_answer", "")
                    st.success(
                        "Recorded audio transcribed into the reply box below."
                        if settings.default_language == "en-IN"
                        else "Recorded audio ko neeche reply box mein transcribe kar diya gaya hai."
                    )
            else:
                st.info(
                    "Direct microphone recording is not available in this Streamlit version. Please upload audio instead."
                    if settings.default_language == "en-IN"
                    else "Is Streamlit version mein direct microphone recording uplabdh nahi hai. Kripaya audio upload karein."
                )

            uploaded_audio = st.file_uploader(
                "Upload Audio (.wav/.mp3/.m4a) to transcribe"
                if settings.default_language == "en-IN"
                else "Transcribe karne ke liye audio upload karein (.wav/.mp3/.m4a)",
                type=["wav", "mp3", "m4a"],
                key=f"audio_{active_session.session_id}_{current_q.id}",
            )
            if uploaded_audio:
                audio_bytes = uploaded_audio.read()
                with st.spinner("Transcribing audio..."):
                    try:
                        st.session_state.draft_answer = speech_to_text(audio_bytes)
                    except RuntimeError as exc:
                        st.error(str(exc))
                        st.session_state.draft_answer = st.session_state.get("draft_answer", "")
                st.success(
                    "Audio transcribed into the reply box below."
                    if settings.default_language == "en-IN"
                    else "Audio ko neeche reply box mein transcribe kar diya gaya hai."
                )

            draft_value = st.session_state.get("draft_answer", "")
            typed_answer = st.chat_input(
                "Reply as the candidate..."
                if settings.default_language == "en-IN"
                else "Candidate ke roop mein jawab likhein..."
            )
            if typed_answer:
                st.session_state.draft_answer = typed_answer
                draft_value = typed_answer

            answer = st.text_area(
                "Edit your reply before sending"
                if settings.default_language == "en-IN"
                else "Bhejne se pehle apne uttar ko edit karein",
                value=draft_value,
                key=f"reply_editor_{active_session.session_id}_{current_q.id}",
                height=140,
            )
            st.session_state.draft_answer = answer

            if answer.strip():
                if st.button(
                    "Replay Draft Reply",
                    key=f"replay_draft_{active_session.session_id}_{current_q.id}",
                ):
                    playback_result = text_to_speech(answer.strip())
                    if playback_result != "TTS completed":
                        st.warning(playback_result)

            col_send, col_end = st.columns([3, 1])
            with col_send:
                if st.button("Send Reply", type="primary", use_container_width=True):
                    if answer.strip():
                        with st.spinner("Evaluating response..."):
                            submit_answer(db, active_session, current_q, answer.strip())
                    else:
                        st.warning(
                            "Type or transcribe a reply before sending."
                            if settings.default_language == "en-IN"
                            else "Bhejne se pehle uttar likhein ya transcribe karein."
                        )
            with col_end:
                if st.button(
                    "End Interview" if settings.default_language == "en-IN" else "Interview samapt karein",
                    use_container_width=True,
                ):
                    active_session.status = "completed"
                    db.commit()
                    st.session_state.pop("draft_answer", None)
                    st.rerun()
        else:
            active_session.status = "completed"
            db.commit()
            st.success(
                "Interview complete. You can review the full conversation in Sessions."
                if settings.default_language == "en-IN"
                else "Interview poora hua. Aap Sessions mein poori conversation dekh sakte hain."
            )

with tab_sessions:
    sessions = db.query(InterviewSession).order_by(InterviewSession.created_at.desc()).all()
    if not sessions:
        st.info("No saved sessions yet.")

    for session in sessions:
        with st.expander(
            f"{session.candidate_name} - {session.job_role} ({session.session_id[:8]}) [{session.status}]"
        ):
            session_questions = get_session_questions(db, session.session_id)
            if st.button("Open This Session", key=f"open_{session.session_id}"):
                st.session_state.session_id = session.session_id
                st.session_state.pop("draft_answer", None)
                st.rerun()

            for question in session_questions:
                st.write(f"**Interviewer:** {question.question_text}")
                st.write(f"**Candidate:** {question.answer_text or 'Pending'}")
                if question.score is not None:
                    st.write(f"**Score:** {question.score}/10")
                    st.write(f"**Feedback:** {question.feedback}")
                st.divider()
