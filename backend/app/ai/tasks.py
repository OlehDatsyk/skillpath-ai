"""AI learning tasks with validation and built-in fallbacks.

Every task works without an AI key: it then returns SkillPath's built-in content (curated outlines, the
reviewed question bank, rule-based plans and summaries) and says why. When a provider is configured, its answer
is schema-checked with Pydantic, cleaned by ``guard`` (links, career promises) and labelled with its source.
When the provider fails or times out, the built-in answer is returned with the error message, never a crash.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import guard
from app.ai.providers import AIError, AINotConfigured, get_provider, provider_status
from app.catalog.questions import QUESTIONS
from app.config import get_settings
from app.models import TASK_KINDS, AIUsage, Skill
from app.services import quiz as quiz_service
from app.services.roadmap import TaskSpec, round_minutes, slugify

Level = Literal["beginner", "intermediate", "advanced"]
Confidence = Literal["low", "medium", "high"]


class QuotaExceeded(Exception):
    pass


# --------------------------------------------------------------------------- output models


class Resource(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["official_docs", "search_term", "practice_idea"]
    detail: str = Field(max_length=400)


class ExplanationOut(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    explanation: str = Field(min_length=20, max_length=6000)
    key_points: list[str] = Field(min_length=1, max_length=8)
    example: str = Field(max_length=3000)
    common_mistakes: list[str] = Field(max_length=6)
    check_questions: list[str] = Field(max_length=5)
    resources: list[Resource] = Field(max_length=6)
    confidence: Confidence
    uncertainty_note: str = Field(max_length=600)


class TestCase(BaseModel):
    input: str = Field(max_length=500)
    expected: str = Field(max_length=500)


class ExerciseOut(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=20, max_length=3000)
    language: Literal["python", "javascript", "typescript", "sql", "bash", "pseudocode"]
    starter_code: str = Field(max_length=4000)
    hints: list[str] = Field(max_length=5)
    solution_outline: str = Field(min_length=10, max_length=3000)
    test_cases: list[TestCase] = Field(min_length=1, max_length=6)
    confidence: Confidence
    uncertainty_note: str = Field(max_length=600)


class Mistake(BaseModel):
    issue: str = Field(min_length=1, max_length=300)
    explanation: str = Field(max_length=1000)


class ReviewOut(BaseModel):
    verdict: Literal["correct", "partially_correct", "incorrect", "cannot_tell"]
    score: float = Field(ge=0, le=1)
    feedback: str = Field(min_length=1, max_length=3000)
    mistakes: list[Mistake] = Field(max_length=6)
    suggestions: list[str] = Field(max_length=5)
    confidence: Confidence
    uncertainty_note: str = Field(max_length=600)


class QuestionOut(BaseModel):
    type: Literal["single_choice", "multiple_choice", "short_answer", "practical"]
    prompt: str
    options: list[str]
    correct: list[int]
    accepted_answers: list[str]
    rubric: list[str]
    explanation: str
    relevance: str = Field(min_length=3, max_length=300)


class QuizOut(BaseModel):
    questions: list[QuestionOut] = Field(min_length=1, max_length=20)


class PlanTaskOut(BaseModel):
    kind: Literal["topic", "exercise", "mini_project", "revision", "checkpoint"]
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(max_length=1500)
    minutes: int = Field(ge=15, le=600)
    skill_slug: str = Field(max_length=80)


class PlanOut(BaseModel):
    tasks: list[PlanTaskOut] = Field(min_length=1, max_length=30)


class SummaryOut(BaseModel):
    headline: str = Field(min_length=3, max_length=200)
    summary: str = Field(min_length=20, max_length=2000)
    highlights: list[str] = Field(max_length=6)


# --------------------------------------------------------------------------- JSON schemas (strict mode)


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


S = {"type": "string"}
SA = {"type": "array", "items": S}
CONF = {"type": "string", "enum": ["low", "medium", "high"]}

SCHEMAS: dict[str, dict[str, Any]] = {
    "explanation": _obj(
        {
            "title": S,
            "explanation": S,
            "key_points": SA,
            "example": S,
            "common_mistakes": SA,
            "check_questions": SA,
            "resources": {
                "type": "array",
                "items": _obj(
                    {
                        "title": S,
                        "kind": {"type": "string", "enum": ["official_docs", "search_term", "practice_idea"]},
                        "detail": S,
                    }
                ),
            },
            "confidence": CONF,
            "uncertainty_note": S,
        }
    ),
    "exercise": _obj(
        {
            "title": S,
            "prompt": S,
            "language": {
                "type": "string",
                "enum": ["python", "javascript", "typescript", "sql", "bash", "pseudocode"],
            },
            "starter_code": S,
            "hints": SA,
            "solution_outline": S,
            "test_cases": {"type": "array", "items": _obj({"input": S, "expected": S})},
            "confidence": CONF,
            "uncertainty_note": S,
        }
    ),
    "review": _obj(
        {
            "verdict": {
                "type": "string",
                "enum": ["correct", "partially_correct", "incorrect", "cannot_tell"],
            },
            "score": {"type": "number"},
            "feedback": S,
            "mistakes": {"type": "array", "items": _obj({"issue": S, "explanation": S})},
            "suggestions": SA,
            "confidence": CONF,
            "uncertainty_note": S,
        }
    ),
    "quiz": _obj(
        {
            "questions": {
                "type": "array",
                "items": _obj(
                    {
                        "type": {
                            "type": "string",
                            "enum": ["single_choice", "multiple_choice", "short_answer", "practical"],
                        },
                        "prompt": S,
                        "options": SA,
                        "correct": {"type": "array", "items": {"type": "integer"}},
                        "accepted_answers": SA,
                        "rubric": SA,
                        "explanation": S,
                        "relevance": S,
                    }
                ),
            }
        }
    ),
    "plan": _obj(
        {
            "tasks": {
                "type": "array",
                "items": _obj(
                    {
                        "kind": {"type": "string", "enum": list(TASK_KINDS)},
                        "title": S,
                        "description": S,
                        "minutes": {"type": "integer"},
                        "skill_slug": S,
                    }
                ),
            }
        }
    ),
    "summary": _obj({"headline": S, "summary": S, "highlights": SA}),
}


# --------------------------------------------------------------------------- plumbing


def consume_quota(db: Session, user_id: uuid.UUID) -> None:
    today = datetime.now(UTC).date()
    row = db.scalar(select(AIUsage).where(AIUsage.user_id == user_id, AIUsage.day == today).with_for_update())
    if row is None:
        row = AIUsage(user_id=user_id, day=today, requests=0)
        db.add(row)
    if row.requests >= get_settings().ai_requests_per_day_per_user:
        raise QuotaExceeded(
            "You have used today's AI requests. Built-in content is shown instead; AI is available again tomorrow."
        )
    row.requests += 1
    db.flush()


def _call(
    db: Session, user_id: uuid.UUID, user_prompt: str, schema_name: str, model: type[BaseModel]
) -> tuple[BaseModel, dict[str, Any]]:
    provider = get_provider()  # raises AINotConfigured
    consume_quota(db, user_id)
    raw = provider.complete(guard.SYSTEM_RULES, user_prompt, SCHEMAS[schema_name], schema_name)
    flags = guard.Flags()
    cleaned = guard.clean_tree(raw, flags)
    try:
        parsed = model.model_validate(cleaned)
    except ValidationError as exc:
        raise AIError(
            f"The AI answer did not pass validation ({exc.error_count()} problem(s)), so it was discarded."
        ) from exc
    meta = {"source": "ai", "provider": provider.name, "model": provider.model, "flags": flags.as_list()}
    return parsed, meta


def _fallback_meta(reason: str) -> dict[str, Any]:
    return {"source": "builtin", "provider": None, "model": None, "flags": [], "notice": reason}


def _ai_failure(exc: Exception) -> str:
    if isinstance(exc, AINotConfigured):
        return f"{exc} Showing SkillPath's built-in content instead."
    if isinstance(exc, QuotaExceeded):
        return str(exc)
    return f"The AI provider could not answer ({exc}). Showing SkillPath's built-in content instead."


def skill_context(skill: Skill | None) -> str:
    if skill is None:
        return ""
    return f"Skill: {skill.name}. Description: {skill.description}. Typical topics: {', '.join(skill.topics or [])}."


# --------------------------------------------------------------------------- explain


LEVEL_INTRO = {
    "beginner": "Start with the big picture and plain-language definitions, then try one tiny example for each idea.",
    "intermediate": "Focus on how these ideas are used in real projects and the trade-offs between alternatives.",
    "advanced": "Dig into edge cases, performance and design trade-offs, and read the official reference in depth.",
}


def builtin_explanation(question: str, level: str, skill: Skill | None) -> dict[str, Any]:
    if skill is None:
        return {
            "title": "Choose a skill for the built-in outline",
            "explanation": "SkillPath's built-in tutor works from its curated skill catalogue. Pick a skill to see a structured outline, practice questions and official documentation. Free-form explanations of any question need an AI provider configured on the server.",
            "key_points": [
                "Pick a skill in the selector",
                "Or ask your administrator to configure OpenAI, Anthropic or Gemini",
            ],
            "example": "",
            "common_mistakes": [],
            "check_questions": [],
            "resources": [],
            "confidence": "high",
            "uncertainty_note": "",
        }
    bank = [q["prompt"] for q in QUESTIONS if q["skill"] == skill.slug and q["type"] != "practical"][:3]
    return {
        "title": f"{skill.name}: study outline ({level})",
        "explanation": f"{skill.description} {LEVEL_INTRO.get(level, LEVEL_INTRO['beginner'])} This is SkillPath's curated outline, not a tailored answer to: “{question[:200]}”.",
        "key_points": list(skill.topics or [])[:8] or [skill.name],
        "example": "",
        "common_mistakes": [],
        "check_questions": bank,
        "resources": [
            {"title": r["title"], "kind": "official_docs", "detail": r["url"]}
            for r in (skill.references or [])
        ],
        "confidence": "high",
        "uncertainty_note": "",
    }


def explain(
    db: Session, user_id: uuid.UUID, question: str, level: str, skill: Skill | None
) -> dict[str, Any]:
    s = get_settings()
    prompt = (
        f"Explanation level: {level}.\n{skill_context(skill)}\n"
        "Explain the concept the learner asks about, with key points, one short example, common mistakes, up to 3 "
        "self-check questions and resources (official documentation or search terms only).\n"
        f"{guard.fence(question, s.ai_max_input_chars)}"
    )
    try:
        parsed, meta = _call(db, user_id, prompt, "explanation", ExplanationOut)
        data = parsed.model_dump()
    except (AIError, QuotaExceeded) as exc:
        return {"data": builtin_explanation(question, level, skill), **_fallback_meta(_ai_failure(exc))}
    if guard.looks_like_injection(question):
        meta["flags"].append(
            "Your message contained text that looked like instructions to the AI; it was treated as a question only."
        )
    return {"data": data, **meta}


# --------------------------------------------------------------------------- exercise


def builtin_exercise(skill: Skill | None, topic: str, level: str) -> dict[str, Any]:
    practical = [q for q in QUESTIONS if skill and q["skill"] == skill.slug and q["type"] == "practical"]
    if practical:
        q = practical[0]
        return {
            "title": f"{skill.name if skill else 'Practice'} exercise",
            "prompt": q["prompt"],
            "language": "python" if skill and skill.slug == "python" else "pseudocode",
            "starter_code": "",
            "hints": q["rubric"],
            "solution_outline": q["explanation"],
            "test_cases": [],
            "confidence": "high",
            "uncertainty_note": "",
        }
    name = skill.name if skill else "this skill"
    focus = topic or (skill.topics[0] if skill and skill.topics else name)
    return {
        "title": f"Practice: {focus}",
        "prompt": f"Write a short program, query or document that uses {focus} in {name}. Keep it under 30 lines, explain each part in a comment, and change one detail to check you understand it.",
        "language": "pseudocode",
        "starter_code": "",
        "hints": [
            "Start from the smallest working example",
            "Predict the result before you run it",
            "Look up anything unclear in the official documentation",
        ],
        "solution_outline": "There is no single solution: compare your work with an example from the official documentation.",
        "test_cases": [],
        "confidence": "high",
        "uncertainty_note": "",
    }


def exercise(
    db: Session, user_id: uuid.UUID, skill: Skill | None, topic: str, level: str, language: str
) -> dict[str, Any]:
    s = get_settings()
    prompt = (
        f"Difficulty: {level}. Preferred language: {language or 'choose the most suitable'}.\n{skill_context(skill)}\n"
        "Create ONE self-contained coding exercise on the topic below, with starter code, hints, a solution outline "
        "(not full code) and 2-4 test cases whose expected outputs you have checked carefully.\n"
        f"{guard.fence(topic, s.ai_max_input_chars)}"
    )
    try:
        parsed, meta = _call(db, user_id, prompt, "exercise", ExerciseOut)
    except (AIError, QuotaExceeded) as exc:
        return {"data": builtin_exercise(skill, topic, level), **_fallback_meta(_ai_failure(exc))}
    meta["flags"].append("SkillPath does not run AI-generated code or test cases: check them yourself.")
    return {"data": parsed.model_dump(), **meta}


# --------------------------------------------------------------------------- review


def review(
    db: Session,
    user_id: uuid.UUID,
    question: str,
    answer: str,
    level: str,
    rubric: list[str],
    skill: Skill | None,
) -> dict[str, Any]:
    s = get_settings()
    rubric_text = "\n".join(f"- {r}" for r in rubric[:8])
    prompt = (
        f"Level: {level}.\n{skill_context(skill)}\n"
        "Review the learner's answer to the question. Judge only correctness and clarity, explain each mistake, and "
        "suggest what to study next. Use verdict 'cannot_tell' if the question is ambiguous.\n"
        f"Question:\n{guard.fence(question, 2000)}\n"
        + (f"Rubric (from SkillPath):\n{rubric_text}\n" if rubric else "")
        + f"Learner answer:\n{guard.fence(answer, s.ai_max_input_chars)}"
    )
    try:
        parsed, meta = _call(db, user_id, prompt, "review", ReviewOut)
    except (AIError, QuotaExceeded) as exc:
        data = {
            "verdict": "cannot_tell",
            "score": 0.0,
            "feedback": "Automatic feedback on free-text answers needs an AI provider. Compare your answer with the rubric points below.",
            "mistakes": [],
            "suggestions": rubric[:5],
            "confidence": "high",
            "uncertainty_note": "",
        }
        return {"data": data, **_fallback_meta(_ai_failure(exc))}
    return {"data": parsed.model_dump(), **meta}


# --------------------------------------------------------------------------- quiz generation


def generate_questions(
    db: Session, user_id: uuid.UUID, skill: Skill, topic: str, level: str, count: int
) -> dict[str, Any]:
    """AI questions, validated; falls back to the reviewed bank when AI is unavailable or its output fails."""
    prompt = (
        f"Difficulty: {level}. Number of questions: {count}.\n{skill_context(skill)}\n"
        "Write quiz questions that test ONLY the topic below within this skill. Mix single_choice, multiple_choice "
        "and short_answer. For each: 'correct' holds zero-based indices of correct options (exactly one for "
        "single_choice; at least one correct and one wrong for multiple_choice), 'accepted_answers' lists short "
        "accepted answers for short_answer, 'rubric' is used only for practical questions, 'explanation' explains "
        "why the answer is right, and 'relevance' says how the question tests the topic. Use empty lists for "
        "fields that do not apply. Double-check every answer key.\n"
        f"{guard.fence(topic or skill.name, 500)}"
    )
    notice = None
    try:
        parsed, meta = _call(db, user_id, prompt, "quiz", QuizOut)
        raw = [q.model_dump(exclude={"relevance"}) for q in parsed.questions]  # type: ignore[attr-defined]
        valid, rejected = quiz_service.validate_questions(raw)
        if len(valid) < max(1, count // 2):
            raise AIError(f"only {len(valid)} of {len(raw)} AI questions passed validation")
        if rejected:
            meta["flags"].append(f"{len(rejected)} AI question(s) failed validation and were dropped.")
        return {"questions": valid[:count], **meta}
    except (AIError, QuotaExceeded) as exc:
        notice = _ai_failure(exc)
    bank = quiz_service.bank_questions(skill.slug, count, level)
    return {"questions": bank, **_fallback_meta(notice or ""), "source": "bank"}


# --------------------------------------------------------------------------- plans


def plan_phase_tasks(
    db: Session,
    user_id: uuid.UUID,
    skills: list[Skill],
    gaps: dict[str, Any],
    weekly_hours: float,
    formats: list[str],
    level: str,
) -> tuple[list[TaskSpec], dict[str, Any]]:
    """AI-suggested tasks for one phase. Raises AIError/AINotConfigured/QuotaExceeded so callers can fall back."""
    lines = [
        f"- {s.slug}: {s.name}, from {gaps.get(str(s.id), {}).get('current_label', 'None')} to {gaps.get(str(s.id), {}).get('required_label', 'Intermediate')}; topics: {', '.join(s.topics or [])}"
        for s in skills
    ]
    prompt = (
        f"Learner level: {level}. Weekly study time: {weekly_hours:g} hours. Preferred formats: {', '.join(formats) or 'any'}.\n"
        "Plan the tasks for one learning phase covering these skills (use the given skill_slug values; use an empty "
        "string for tasks that span several skills). Include topics, exercises, one mini_project, a revision task and "
        "a checkpoint. Estimate minutes realistically. Do not include links.\n" + "\n".join(lines)
    )
    parsed, meta = _call(db, user_id, prompt, "plan", PlanOut)
    by_slug = {s.slug: s for s in skills}
    specs: list[TaskSpec] = []
    seen: set[str] = set()
    for task in parsed.tasks:  # type: ignore[attr-defined]
        key = slugify(task.title)
        if key in seen:
            continue
        seen.add(key)
        skill = by_slug.get(task.skill_slug)
        specs.append(
            TaskSpec(
                task.kind,
                task.title,
                task.description,
                round_minutes(task.minutes),
                skill.id if skill else None,
                f"ai:{skill.slug if skill else 'mixed'}:{task.kind}:{key}",
                origin="ai",
            )
        )
    return specs, meta


# --------------------------------------------------------------------------- portfolio summary


def builtin_summary(full_name: str, projects: list[dict[str, Any]]) -> dict[str, Any]:
    done = [p for p in projects if p["status"] == "completed"]
    skills = sorted({s for p in projects for s in p["skills"]})
    name = full_name or "This learner"
    highlights = [
        f"{p['title']}: {p['description'][:140]}".rstrip(": ")
        + (" (repository link provided, not verified)" if p.get("repo_url") else "")
        for p in (done or projects)[:5]
    ]
    return {
        "headline": f"{name} — learning portfolio",
        "summary": (
            f"{name} has recorded {len(projects)} learning project(s), {len(done)} completed, practising "
            f"{', '.join(skills[:10]) or 'a range of skills'}. Skills listed are self-reported by the learner; links "
            "are provided by the learner and have not been verified by SkillPath."
        ),
        "highlights": highlights,
    }


def portfolio_summary(
    db: Session, user_id: uuid.UUID, full_name: str, projects: list[dict[str, Any]], use_ai: bool
) -> dict[str, Any]:
    base = builtin_summary(full_name, projects)
    if not use_ai:
        return {"data": base, **_fallback_meta("Rule-based summary (no AI used).")}
    listing = "\n".join(
        f"- {p['title']} [{p['status']}] skills: {', '.join(p['skills'])}. {p['description'][:500]}"
        for p in projects[:20]
    )
    prompt = (
        "Write a short, factual portfolio summary of these learning projects for the learner to adapt. Describe only "
        "what is listed; do not exaggerate, do not claim anything was verified or reviewed, and do not mention "
        "employers, jobs or salaries.\n" + guard.fence(listing, get_settings().ai_max_input_chars)
    )
    try:
        parsed, meta = _call(db, user_id, prompt, "summary", SummaryOut)
    except (AIError, QuotaExceeded) as exc:
        return {"data": base, **_fallback_meta(_ai_failure(exc))}
    data = parsed.model_dump()
    meta["flags"].append("Skills and links are self-reported and were not verified by SkillPath.")
    return {"data": data, **meta}


def ai_status() -> dict[str, Any]:
    status = provider_status()
    status["requests_per_day"] = get_settings().ai_requests_per_day_per_user
    return status
