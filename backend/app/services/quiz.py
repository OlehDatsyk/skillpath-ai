"""Quiz construction, validation and scoring.

Scoring rules (shown to learners on the results page):

* Single choice: full points when the one correct option is selected.
* Multiple choice: full points for exactly the correct set. Otherwise partial credit =
  max(0, (correct options selected − wrong options selected) / number of correct options) × points.
* Short answer: full points when the answer matches an accepted answer after normalisation (case, surrounding
  quotes and punctuation, and repeated spaces are ignored).
* Practical: never auto-graded (0 points either way). The learner sees the rubric and can ask for AI feedback.
* Questions the learner flagged as wrong are excluded from the score.
"""

from __future__ import annotations

import random
import re
from typing import Any

from app.catalog.questions import QUESTIONS
from app.models import QUESTION_TYPES, QuizQuestion

MAX_QUESTIONS = 15


class QuestionError(ValueError):
    pass


def normalise(text: str) -> str:
    text = " ".join(str(text).lower().split())
    return text.strip(" \t\"'`.;:!?")


def _text(value: Any, name: str, lo: int, hi: int) -> str:
    if not isinstance(value, str):
        raise QuestionError(f"{name} must be text")
    value = value.strip()
    if not lo <= len(value) <= hi:
        raise QuestionError(f"{name} must be {lo}-{hi} characters")
    return value


def validate_question(raw: dict[str, Any]) -> dict[str, Any]:
    """Return a cleaned question or raise QuestionError. Used for AI output and learner-written questions."""
    if not isinstance(raw, dict):
        raise QuestionError("question must be an object")
    qtype = raw.get("type")
    if qtype not in QUESTION_TYPES:
        raise QuestionError(f"unknown question type {qtype!r}")
    clean: dict[str, Any] = {
        "type": qtype,
        "prompt": _text(raw.get("prompt"), "prompt", 8, 1000),
        "explanation": _text(raw.get("explanation") or "", "explanation", 10, 1500),
        "options": [],
        "correct": [],
        "accepted_answers": [],
        "rubric": [],
    }
    if qtype in ("single_choice", "multiple_choice"):
        options = raw.get("options")
        if not isinstance(options, list):
            raise QuestionError("options must be a list")
        options = [_text(o, "option", 1, 300) for o in options]
        low, high = (2, 6) if qtype == "single_choice" else (3, 6)
        if not low <= len(options) <= high:
            raise QuestionError(f"{qtype} needs {low}-{high} options")
        if len({normalise(o) for o in options}) != len(options):
            raise QuestionError("options must be distinct")
        correct = raw.get("correct")
        if not isinstance(correct, list) or not all(
            isinstance(i, int) and not isinstance(i, bool) for i in correct
        ):
            raise QuestionError("correct must be a list of option indices")
        correct = sorted(set(correct))
        if any(i < 0 or i >= len(options) for i in correct):
            raise QuestionError("a correct index is out of range")
        if qtype == "single_choice" and len(correct) != 1:
            raise QuestionError("single choice needs exactly one correct option")
        if qtype == "multiple_choice" and not 1 <= len(correct) < len(options):
            raise QuestionError("multiple choice needs at least one correct and one incorrect option")
        clean["options"], clean["correct"] = options, correct
    elif qtype == "short_answer":
        accepted = raw.get("accepted_answers")
        if not isinstance(accepted, list) or not accepted:
            raise QuestionError("short answer needs accepted answers")
        accepted = [_text(a, "accepted answer", 1, 100) for a in accepted[:10]]
        clean["accepted_answers"] = list(dict.fromkeys(accepted))
    else:
        rubric = raw.get("rubric")
        if not isinstance(rubric, list) or not 2 <= len(rubric) <= 8:
            raise QuestionError("practical questions need 2-8 rubric points")
        clean["rubric"] = [_text(r, "rubric point", 3, 300) for r in rubric]
    return clean


def validate_questions(raw: list[Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Validate a list, dropping invalid and duplicate questions. Returns (valid, rejection reasons)."""
    valid: list[dict[str, Any]] = []
    rejected: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(raw[: MAX_QUESTIONS * 2]):
        try:
            question = validate_question(item)
        except QuestionError as exc:
            rejected.append(f"Question {index + 1}: {exc}")
            continue
        key = normalise(question["prompt"])
        if key in seen:
            rejected.append(f"Question {index + 1}: duplicate")
            continue
        seen.add(key)
        valid.append(question)
    return valid[:MAX_QUESTIONS], rejected


def bank_questions(skill_slug: str, count: int, difficulty: str = "beginner") -> list[dict[str, Any]]:
    """Pick questions for a skill from the reviewed bank, preferring the requested difficulty."""
    pool = [q for q in QUESTIONS if q["skill"] == skill_slug]
    preferred = [q for q in pool if q["level"] == difficulty]
    others = [q for q in pool if q["level"] != difficulty]
    rng = random.Random()  # noqa: S311 - question order is not security-sensitive
    rng.shuffle(preferred)
    rng.shuffle(others)
    picked = (preferred + others)[:count]
    return [validate_question(q) for q in picked]


def has_bank(skill_slug: str) -> bool:
    return any(q["skill"] == skill_slug for q in QUESTIONS)


# --------------------------------------------------------------------------- scoring


def correct_answer_text(q: QuizQuestion) -> str:
    if q.type in ("single_choice", "multiple_choice"):
        return "; ".join(q.options[i] for i in q.correct if 0 <= i < len(q.options))
    if q.type == "short_answer":
        return " / ".join(q.accepted_answers)
    return "Not auto-graded: compare your answer with the rubric."


def score_question(q: QuizQuestion, answer: dict[str, Any] | None) -> dict[str, Any]:
    answer = answer or {}
    result: dict[str, Any] = {
        "question_id": str(q.id),
        "type": q.type,
        "max_points": float(q.points),
        "points": 0.0,
        "correct": False,
        "graded": True,
        "explanation": q.explanation,
        "correct_answer": correct_answer_text(q),
        "your_answer": answer,
        "feedback": "",
    }
    if q.flagged_at is not None:
        result.update(
            max_points=0.0,
            graded=False,
            correct=None,
            feedback="Excluded from the score: you flagged this question.",
        )
        return result
    if q.type in ("single_choice", "multiple_choice"):
        raw = answer.get("selected") or []
        selected = {
            i for i in raw if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(q.options)
        }
        correct = set(q.correct)
        if selected == correct:
            result.update(points=float(q.points), correct=True, feedback="Correct.")
        elif q.type == "multiple_choice":
            hits, wrong = len(selected & correct), len(selected - correct)
            share = max(0.0, (hits - wrong) / len(correct)) if correct else 0.0
            result.update(
                points=round(share * q.points, 3),
                feedback=f"Partly correct: {hits} of {len(correct)} correct options selected, {wrong} incorrect."
                if selected
                else "No option selected.",
            )
        else:
            result["feedback"] = "Not correct." if selected else "No option selected."
    elif q.type == "short_answer":
        given = normalise(str(answer.get("text") or ""))
        if given and given in {normalise(a) for a in q.accepted_answers}:
            result.update(points=float(q.points), correct=True, feedback="Correct.")
        else:
            result["feedback"] = "Not matched to an accepted answer." if given else "No answer given."
    else:
        result.update(
            max_points=0.0,
            graded=False,
            correct=None,
            rubric=q.rubric,
            feedback="Practical answers are not auto-graded. Check your answer against the rubric.",
        )
    return result


def score_attempt(
    questions: list[QuizQuestion], answers: dict[str, dict[str, Any]], pass_percent: int
) -> dict[str, Any]:
    results = [score_question(q, answers.get(str(q.id))) for q in questions]
    score = round(sum(r["points"] for r in results), 3)
    max_score = round(sum(r["max_points"] for r in results), 3)
    percent = round(100 * score / max_score, 1) if max_score else 0.0
    return {
        "results": results,
        "score": score,
        "max_score": max_score,
        "percent": percent,
        "passed": bool(max_score) and percent >= pass_percent,
        "graded_questions": sum(1 for r in results if r["graded"]),
    }


def sanitise_answers(raw: Any) -> dict[str, dict[str, Any]]:
    """Keep only well-formed answers: {question_id: {"selected": [int]} | {"text": str}}."""
    out: dict[str, dict[str, Any]] = {}
    if not isinstance(raw, dict):
        return out
    for key, value in list(raw.items())[:100]:
        if not isinstance(value, dict) or not re.fullmatch(r"[0-9a-f-]{36}", str(key)):
            continue
        entry: dict[str, Any] = {}
        if isinstance(value.get("selected"), list):
            entry["selected"] = [
                i for i in value["selected"][:10] if isinstance(i, int) and not isinstance(i, bool)
            ]
        if isinstance(value.get("text"), str):
            entry["text"] = value["text"][:4000]
        out[str(key)] = entry
    return out
