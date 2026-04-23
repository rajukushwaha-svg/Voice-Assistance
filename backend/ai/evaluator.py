import json
import re
from urllib import error, request

try:
    from ..config import settings
except ImportError:
    from config import settings


QUESTION_BANK = [
    "Tell me about a Python project where you made an important design tradeoff.",
    "How do you debug a difficult issue when the root cause is unclear?",
    "How do you improve API performance in a backend service?",
    "How would you explain database indexing to a junior developer?",
    "Describe a time you handled production pressure or a tight deadline.",
]

QUESTION_BANK_HINGLISH = [
    "Kisi Python project ke baare mein batao jahan tumhe important design tradeoff lena pada.",
    "Jab kisi difficult issue ka root cause clear na ho to tum debugging kaise karte ho?",
    "Backend service me API performance improve karne ke liye tum kya steps loge?",
    "Database indexing ko ek junior developer ko simple words me kaise samjhaoge?",
    "Aisa example do jab tumne production pressure ya tight deadline handle ki ho.",
]

ROLE_KEYWORDS = {
    "python": ["python", "fastapi", "django", "flask", "oop", "async"],
    "backend": ["api", "database", "sql", "service", "performance", "scalability"],
    "ai": ["llm", "model", "prompt", "evaluation", "rag", "embedding"],
    "data": ["sql", "pandas", "analysis", "pipeline", "dataset", "visualization"],
    "testing": ["pytest", "test", "coverage", "bug", "qa", "automation"],
}


def _is_hindi(language: str | None, text: str = "") -> bool:
    if language and language.lower().startswith("hi"):
        return True
    return bool(re.search(r"[\u0900-\u097F]", text))


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[\u0900-\u097Fa-zA-Z0-9+#.]+", text.lower())


def _history_as_text(previous_answers: list[str] | None) -> str:
    if not previous_answers:
        return "No previous answers yet."
    return "\n".join(f"{index}. {item}" for index, item in enumerate(previous_answers[-5:], start=1))


def _feedback_to_text(feedback: dict, is_hindi: bool) -> str:
    if is_hindi:
        return (
            f"Strengths: {feedback['strengths']}\n"
            f"Weaknesses: {feedback['weaknesses']}\n"
            f"Improvement: {feedback['improvement']}"
        )
    return (
        f"Strengths: {feedback['strengths']}\n"
        f"Weaknesses: {feedback['weaknesses']}\n"
        f"Improvement: {feedback['improvement']}"
    )


def _keyword_pool(job_role: str, question: str) -> set[str]:
    pool = set(_tokenize(job_role)) | set(_tokenize(question))
    lowered_role = job_role.lower()
    for role_name, keywords in ROLE_KEYWORDS.items():
        if role_name in lowered_role:
            pool.update(keywords)
    return {token for token in pool if len(token) > 2}


def _next_question(job_role: str, answer: str, language: str) -> str:
    bank = QUESTION_BANK_HINGLISH if _is_hindi(language, answer) else QUESTION_BANK
    index = len(_tokenize(answer)) % len(bank)
    question = bank[index]
    return question.replace("Python", job_role).replace("python", job_role)


def _fallback_structured_result(
    question: str,
    answer: str,
    job_role: str,
    language: str = "en-IN",
    previous_answers: list[str] | None = None,
) -> dict:
    cleaned = answer.strip()
    is_hindi = _is_hindi(language, cleaned)

    if cleaned.lower() == "end":
        total_answers = len(previous_answers or [])
        score = min(10.0, max(4.0, 5.5 + (total_answers * 0.5)))
        return {
            "score": round(score, 1),
            "feedback": {
                "strengths": (
                    "Tumne conversation continue rakhi aur relevant answers diye."
                    if is_hindi
                    else "You stayed engaged in the interview and gave relevant answers."
                ),
                "weaknesses": (
                    "Kuch answers me aur technical depth aur concrete examples ho sakte the."
                    if is_hindi
                    else "Some answers could use more technical depth and stronger concrete examples."
                ),
                "improvement": (
                    "Overall summary: practical examples, metrics, aur clearer structure use karo. Hiring recommendation: Maybe."
                    if is_hindi
                    else "Overall summary: use stronger examples, metrics, and clearer structure. Hiring recommendation: Maybe."
                ),
            },
            "next_question": "",
        }

    if not cleaned:
        return {
            "score": 0.0,
            "feedback": {
                "strengths": "No answer given yet." if not is_hindi else "Abhi koi answer nahi diya gaya.",
                "weaknesses": (
                    "The answer is empty."
                    if not is_hindi
                    else "Answer empty hai."
                ),
                "improvement": (
                    "Please try again with a clear example, your approach, and the result."
                    if not is_hindi
                    else "Please dobara try karo aur example, approach, aur result ke saath answer do."
                ),
            },
            "next_question": (
                f"Tell me about your experience with {job_role}."
                if not is_hindi
                else f"{job_role} role me apne experience ke baare me batao."
            ),
        }

    tokens = _tokenize(cleaned)
    matched_keywords = sorted(set(tokens).intersection(_keyword_pool(job_role, question)))
    lowered = cleaned.lower()

    length_score = min(len(tokens) / 30.0, 1.0) * 3.0
    relevance_score = min(len(matched_keywords) / 5.0, 1.0) * 3.0
    depth_score = 0.0

    if any(word in lowered for word in ["because", "result", "impact", "improved", "outcome", "kya", "kyunki", "result", "impact"]):
        depth_score += 2.0
    if any(word in lowered for word in ["i built", "i solved", "i implemented", "maine", "banaya", "kiya", "handle kiya"]):
        depth_score += 1.5
    if any(ch.isdigit() for ch in cleaned) or "%" in cleaned:
        depth_score += 0.5

    score = round(min(length_score + relevance_score + depth_score + 1.0, 10.0), 1)

    if len(tokens) < 10:
        strengths = (
            "Answer seedha aur concise tha."
            if is_hindi
            else "Your answer was direct and concise."
        )
        weaknesses = (
            "Depth kam thi aur technical details aur examples ki zarurat hai."
            if is_hindi
            else "It lacked depth and needs more technical detail and examples."
        )
    else:
        strengths = (
            "Answer me useful detail thi aur context bhi tha."
            if is_hindi
            else "Your answer had useful detail and some context."
        )
        weaknesses = (
            "Explanation ko aur structured aur technically sharper banaya ja sakta hai."
            if is_hindi
            else "The explanation could be more structured and technically sharper."
        )

    if matched_keywords:
        strengths += (
            f" Role relevance terms: {', '.join(matched_keywords[:4])}."
            if not is_hindi
            else f" Role relevance terms: {', '.join(matched_keywords[:4])}."
        )

    improvement = (
        "Agli baar ek concrete example, tumhara exact approach, aur measurable result include karo."
        if is_hindi
        else "Next time include one concrete example, your exact approach, and a measurable result."
    )

    return {
        "score": score,
        "feedback": {
            "strengths": strengths,
            "weaknesses": weaknesses,
            "improvement": improvement,
        },
        "next_question": _next_question(job_role, cleaned, language),
    }


def _extract_json(text: str) -> dict | None:
    text = text.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


def _evaluate_with_local_llm(
    question: str,
    answer: str,
    job_role: str,
    language: str = "en-IN",
    candidate_name: str | None = None,
    previous_answers: list[str] | None = None,
) -> dict | None:
    is_hindi = _is_hindi(language, answer)
    response_language = "Hinglish or Hindi" if is_hindi else "English"
    candidate = candidate_name or "Candidate"

    prompt = f"""
SYSTEM ROLE:
You are an intelligent AI Interviewer inside a VoiceBot application.
You conduct structured, role-based interviews using natural conversation.

CORE BEHAVIOR:
- Be conversational, not robotic
- Ask ONE question at a time
- Adapt difficulty based on the user's answer
- Keep responses concise but insightful
- Support multilingual interaction, especially Hindi + English mix
- If the user answers in Hindi or Hinglish, respond in Hinglish or Hindi

INTERVIEW FLOW:
- Evaluate the current answer
- Score it from 0 to 10
- Provide strengths, weaknesses, and one improvement suggestion
- Ask only one next question
- If the user says "end", provide a final-style summary inside the feedback and set next_question to an empty string

EVALUATION CRITERIA:
- Technical accuracy
- Clarity of explanation
- Depth of knowledge
- Practical understanding

STRICT OUTPUT JSON ONLY:
{{
  "score": 0,
  "feedback": {{
    "strengths": "...",
    "weaknesses": "...",
    "improvement": "..."
  }},
  "next_question": "..."
}}

CONTEXT:
- candidate_name: {candidate}
- role: {job_role}
- preferred_language: {response_language}
- previous_answers:
{_history_as_text(previous_answers)}

CURRENT TURN:
- current_question: {question}
- candidate_answer: {answer}
""".strip()

    payload = json.dumps(
        {
            "model": settings.local_llm_model,
            "prompt": prompt,
            "stream": False,
            "format": {
                "type": "object",
                "properties": {
                    "score": {"type": "number"},
                    "feedback": {
                        "type": "object",
                        "properties": {
                            "strengths": {"type": "string"},
                            "weaknesses": {"type": "string"},
                            "improvement": {"type": "string"},
                        },
                        "required": ["strengths", "weaknesses", "improvement"],
                    },
                    "next_question": {"type": "string"},
                },
                "required": ["score", "feedback", "next_question"],
            },
        }
    ).encode("utf-8")

    req = request.Request(
        settings.local_llm_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=settings.local_llm_timeout_seconds) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    parsed = _extract_json(body.get("response", ""))
    if not parsed:
        return None

    try:
        score = max(0.0, min(float(parsed["score"]), 10.0))
        feedback = parsed["feedback"]
        next_question = str(parsed["next_question"]).strip()
        strengths = str(feedback["strengths"]).strip()
        weaknesses = str(feedback["weaknesses"]).strip()
        improvement = str(feedback["improvement"]).strip()
    except (KeyError, TypeError, ValueError):
        return None

    if not strengths or not weaknesses or not improvement:
        return None

    return {
        "score": round(score, 1),
        "feedback": {
            "strengths": strengths,
            "weaknesses": weaknesses,
            "improvement": improvement,
        },
        "next_question": next_question,
    }


def evaluate_answer(
    question: str,
    answer: str,
    job_role: str,
    language: str = "en-IN",
    candidate_name: str | None = None,
    previous_answers: list[str] | None = None,
    return_structured: bool = False,
) -> dict:
    is_hindi = _is_hindi(language, answer)
    local_result = _evaluate_with_local_llm(
        question,
        answer,
        job_role,
        language,
        candidate_name,
        previous_answers,
    )

    if not local_result:
        local_result = _fallback_structured_result(
            question,
            answer,
            job_role,
            language,
            previous_answers,
        )
        local_result["feedback"]["improvement"] += (
            f" Local LLM unavailable at {settings.local_llm_url}, so built-in evaluation was used."
            if not is_hindi
            else f" Local LLM {settings.local_llm_url} par unavailable tha, isliye built-in evaluation use kiya gaya."
        )

    if return_structured:
        return local_result

    return {
        "score": local_result["score"],
        "feedback": _feedback_to_text(local_result["feedback"], is_hindi),
        "structured_feedback": local_result["feedback"],
        "next_question": local_result["next_question"],
    }
