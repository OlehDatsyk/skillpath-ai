"""Quiz structure, validation, scoring, flagging, history — and the integrity of the built-in question bank."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest

from app.catalog.data import SKILLS
from app.catalog.questions import QUESTIONS
from app.models import QuizQuestion
from app.services import quiz as qs
from tests.conftest import Account


def q(**kw: Any) -> QuizQuestion:
    base: dict[str, Any] = {
        "id": uuid.uuid4(),
        "points": 1,
        "options": [],
        "correct": [],
        "accepted_answers": [],
        "rubric": [],
        "explanation": "Because.",
        "flagged_at": None,
    }
    return QuizQuestion(**{**base, **kw})


# --------------------------------------------------------------------------- bank integrity


def test_every_bank_question_is_valid_and_tied_to_a_real_skill() -> None:
    slugs = {s["slug"] for s in SKILLS}
    for item in QUESTIONS:
        assert item["skill"] in slugs
        qs.validate_question(item)
    prompts = [qs.normalise(x["prompt"]) for x in QUESTIONS]
    assert len(prompts) == len(set(prompts)), "duplicate prompts in the bank"


def test_every_skill_has_bank_questions() -> None:
    assert all(qs.has_bank(s["slug"]) for s in SKILLS)


# --------------------------------------------------------------------------- validation


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"type": "essay", "prompt": "Explain things", "explanation": "x" * 20}, "unknown question type"),
        (
            {
                "type": "single_choice",
                "prompt": "Pick one please",
                "options": ["a"],
                "correct": [0],
                "explanation": "x" * 20,
            },
            "needs 2-6 options",
        ),
        (
            {
                "type": "single_choice",
                "prompt": "Pick one please",
                "options": ["a", "b"],
                "correct": [0, 1],
                "explanation": "x" * 20,
            },
            "exactly one",
        ),
        (
            {
                "type": "single_choice",
                "prompt": "Pick one please",
                "options": ["a", "b"],
                "correct": [2],
                "explanation": "x" * 20,
            },
            "out of range",
        ),
        (
            {
                "type": "single_choice",
                "prompt": "Pick one please",
                "options": ["Same", "same "],
                "correct": [0],
                "explanation": "x" * 20,
            },
            "distinct",
        ),
        (
            {
                "type": "multiple_choice",
                "prompt": "Pick some please",
                "options": ["a", "b", "c"],
                "correct": [0, 1, 2],
                "explanation": "x" * 20,
            },
            "at least one correct and one incorrect",
        ),
        (
            {
                "type": "multiple_choice",
                "prompt": "Pick some please",
                "options": ["a", "b", "c"],
                "correct": [True],
                "explanation": "x" * 20,
            },
            "indices",
        ),
        (
            {
                "type": "short_answer",
                "prompt": "Type the answer",
                "accepted_answers": [],
                "explanation": "x" * 20,
            },
            "accepted answers",
        ),
        (
            {"type": "practical", "prompt": "Build something", "rubric": ["one"], "explanation": "x" * 20},
            "rubric",
        ),
        (
            {
                "type": "short_answer",
                "prompt": "Type the answer",
                "accepted_answers": ["x"],
                "explanation": "short",
            },
            "explanation",
        ),
    ],
)
def test_invalid_questions_are_rejected(raw: dict[str, Any], message: str) -> None:
    with pytest.raises(qs.QuestionError, match=message):
        qs.validate_question(raw)


def test_validate_questions_drops_bad_and_duplicate_items() -> None:
    good = {
        "type": "short_answer",
        "prompt": "What is 2 + 2?",
        "accepted_answers": ["4"],
        "explanation": "Two plus two is four.",
    }
    valid, rejected = qs.validate_questions([good, dict(good), {"type": "nope"}, "not even a dict"])
    assert len(valid) == 1 and len(rejected) == 3


# --------------------------------------------------------------------------- scoring


def test_single_choice_scoring() -> None:
    question = q(type="single_choice", options=["a", "b", "c"], correct=[1])
    assert qs.score_question(question, {"selected": [1]})["points"] == 1
    assert qs.score_question(question, {"selected": [0]})["points"] == 0
    assert qs.score_question(question, {"selected": [1, 0]})["correct"] is False
    assert qs.score_question(question, None)["feedback"] == "No option selected."


def test_multiple_correct_answers_with_partial_credit() -> None:
    question = q(type="multiple_choice", options=["a", "b", "c", "d"], correct=[0, 1, 2])
    assert qs.score_question(question, {"selected": [0, 1, 2]})["points"] == 1
    assert qs.score_question(question, {"selected": [0, 1]})["points"] == pytest.approx(2 / 3, abs=1e-3)
    assert qs.score_question(question, {"selected": [0, 3]})["points"] == 0  # one right, one wrong → 0
    assert qs.score_question(question, {"selected": [0, 1, 2, 3]})["points"] == pytest.approx(2 / 3, abs=1e-3)
    assert qs.score_question(question, {"selected": [99, True]})["points"] == 0  # junk indices ignored


def test_short_answer_normalisation() -> None:
    question = q(type="short_answer", accepted_answers=["COUNT(*)", "git switch -c feature"])
    for answer in ("count(*)", "  COUNT(*). ", "`count(*)`", "git  switch -c   feature"):
        assert qs.score_question(question, {"text": answer})["correct"] is True, answer
    assert qs.score_question(question, {"text": "SUM"})["correct"] is False
    assert qs.score_question(question, {"text": ""})["feedback"] == "No answer given."


def test_practical_and_flagged_questions_are_not_scored() -> None:
    practical = q(type="practical", rubric=["a point", "another"])
    flagged = q(type="single_choice", options=["a", "b"], correct=[0], flagged_at=datetime.now(UTC))
    normal = q(type="single_choice", options=["a", "b"], correct=[0])
    result = qs.score_attempt([practical, flagged, normal], {str(normal.id): {"selected": [0]}}, 70)
    assert result["max_score"] == 1 and result["percent"] == 100.0 and result["passed"] is True
    assert result["graded_questions"] == 1
    assert result["results"][0]["rubric"] == ["a point", "another"]


def test_sanitise_answers() -> None:
    qid = str(uuid.uuid4())
    clean = qs.sanitise_answers(
        {
            qid: {"selected": [1, "x", True], "text": "hi", "evil": 1},
            "not-a-uuid": {"text": "x"},
            "a" * 36: "x",
        }
    )
    assert clean == {qid: {"selected": [1], "text": "hi"}}


# --------------------------------------------------------------------------- API


def test_bank_quiz_hides_answers_until_submitted(account: Account) -> None:
    skill = account.skill_id("sql")
    quiz = account.ok("post", "/api/quizzes", 201, json={"skill_id": skill, "count": 3})
    assert quiz["source"] == "bank" and quiz["skill_name"] == "SQL" and quiz["question_count"] == 3
    assert quiz["generation"]["notice"] is None
    for question in quiz["questions"]:
        assert (
            "correct" not in question and "accepted_answers" not in question and "explanation" not in question
        )
    fetched = account.ok("get", f"/api/quizzes/{quiz['id']}")
    assert all("correct" not in x for x in fetched["questions"])


def answer_all_correctly(quiz: dict[str, Any]) -> dict[str, Any]:
    from app.db import session_scope

    answers: dict[str, Any] = {}
    with session_scope() as db:
        for item in quiz["questions"]:
            row = db.get(QuizQuestion, uuid.UUID(item["id"]))
            assert row is not None
            answers[item["id"]] = (
                {"selected": row.correct} if row.options else {"text": (row.accepted_answers or [""])[0]}
            )
    return answers


def test_attempts_scores_feedback_and_history(account: Account) -> None:
    quiz = account.ok(
        "post", "/api/quizzes", 201, json={"skill_id": account.skill_id("http_web"), "count": 3}
    )
    perfect = account.ok(
        "post",
        f"/api/quizzes/{quiz['id']}/attempts",
        201,
        json={"answers": answer_all_correctly(quiz), "duration_seconds": 42},
    )
    assert perfect["percent"] == 100.0 and perfect["passed"] is True
    assert all(r["explanation"] and r["correct_answer"] for r in perfect["results"])
    assert all("correct" in x for x in perfect["questions"])  # answers revealed after submission
    blank = account.ok("post", f"/api/quizzes/{quiz['id']}/attempts", 201, json={"answers": {}})
    assert blank["percent"] == 0.0 and blank["passed"] is False
    history = account.ok("get", "/api/quizzes/attempts")
    assert [h["percent"] for h in history] == [0.0, 100.0]
    listed = account.ok("get", "/api/quizzes")
    assert listed[0]["attempt_count"] == 2 and listed[0]["best_percent"] == 100.0
    detail = account.ok("get", f"/api/quizzes/{quiz['id']}/attempts/{perfect['id']}")
    assert detail["results"][0]["feedback"] == "Correct."


def test_flagging_excludes_a_question_from_scoring(account: Account) -> None:
    quiz = account.ok("post", "/api/quizzes", 201, json={"skill_id": account.skill_id("git"), "count": 2})
    first = quiz["questions"][0]
    flagged = account.ok(
        "post",
        f"/api/quizzes/{quiz['id']}/questions/{first['id']}/flag",
        json={"reason": "Answer looks wrong"},
    )
    assert flagged["flagged"] is True and flagged["flag_reason"] == "Answer looks wrong"
    result = account.ok("post", f"/api/quizzes/{quiz['id']}/attempts", 201, json={"answers": {}})
    assert result["max_score"] == 1
    account.ok("post", f"/api/quizzes/{quiz['id']}/questions/{first['id']}/flag", json={"flagged": False})


def test_learner_written_quiz_is_validated(account: Account) -> None:
    skill = account.skill_id("python")
    bad = account.post(
        "/api/quizzes",
        json={
            "skill_id": skill,
            "source": "user",
            "questions": [
                {
                    "type": "single_choice",
                    "prompt": "Which?",
                    "options": ["a"],
                    "correct": [0],
                    "explanation": "Because reasons.",
                }
            ],
        },
    )
    assert bad.status_code == 422
    good = account.ok(
        "post",
        "/api/quizzes",
        201,
        json={
            "skill_id": skill,
            "source": "user",
            "topic": "Loops",
            "questions": [
                {
                    "type": "short_answer",
                    "prompt": "Keyword to start a loop over items?",
                    "accepted_answers": ["for"],
                    "explanation": "for item in items: ...",
                }
            ],
        },
    )
    assert good["source"] == "user" and good["topic"] == "Loops"


def test_checkpoint_quiz_linked_to_task(account: Account) -> None:
    account.onboard()
    rm = account.roadmap()
    checkpoint = next(t for p in rm["phases"] for t in p["tasks"] if t["kind"] == "checkpoint")
    quiz = account.ok(
        "post",
        "/api/quizzes",
        201,
        json={"skill_id": account.skill_id("python"), "kind": "checkpoint", "task_id": checkpoint["id"]},
    )
    assert quiz["kind"] == "checkpoint" and quiz["task_id"] == checkpoint["id"]


def test_custom_skill_without_bank_explains_options(account: Account) -> None:
    category = account.ok("get", "/api/catalog/categories")[0]["id"]
    skill = account.ok("post", "/api/catalog/skills", 201, json={"name": "Elm", "category_id": category})
    r = account.post("/api/quizzes", json={"skill_id": skill["id"]})
    assert r.status_code == 409 and "no built-in questions" in r.json()["detail"]
