"""End-to-end smoke test against a running SkillPath AI server (Docker, Render or local).

    python backend/scripts/smoke_test.py http://127.0.0.1:8103

Through the public API only, it creates two throwaway accounts (fictional learners, example.com addresses) and
checks: health and readiness, the web UI, onboarding, the skill profile, role selection, gap analysis, roadmap
generation, task completion and reordering, pause/resume, regeneration that keeps completed work, a quiz attempt
from the curated question bank, a built-in tutor explanation (no AI provider is called), a portfolio project with
an evidence file, analytics, the data export, that one learner cannot read another's data, and account deletion.

No real personal data and no paid AI requests. Needs only httpx.
"""

from __future__ import annotations

import secrets
import sys
from typing import Any

import httpx

HEADERS = {"X-SP-Client": "web"}


class RetryingClient(httpx.Client):
    """Hosting proxies sometimes drop an idle keep-alive connection: retry a read-only request once."""

    def send(self, request: httpx.Request, **kw: Any) -> httpx.Response:
        try:
            return super().send(request, **kw)
        except (httpx.RemoteProtocolError, httpx.ConnectError, httpx.ReadError):
            if request.method not in ("GET", "HEAD"):
                raise
            print(f"..    retrying {request.method} after a dropped connection")
            return super().send(request, **kw)


class Learner:
    def __init__(self, base: str, name: str) -> None:
        self.http = RetryingClient(base_url=base, timeout=120, follow_redirects=False, headers=HEADERS)
        self.email = f"smoke-{secrets.token_hex(4)}@example.com"
        self.password = "Smoke-" + secrets.token_urlsafe(18)
        r = self.http.post(
            "/api/auth/register", json={"email": self.email, "password": self.password, "full_name": name}
        )
        if r.status_code != 201:
            print(f"FAIL  register {r.status_code} {r.text[:300]}")
            sys.exit(1)
        self.http.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

    def call(self, method: str, path: str, expect: int = 200, **kw: Any) -> Any:
        r = self.http.request(method, path, **kw)
        if r.status_code != expect:
            print(f"FAIL  {method} {path}: expected {expect}, got {r.status_code} {r.text[:400]}")
            sys.exit(1)
        if r.content and r.headers.get("content-type", "").startswith("application/json"):
            return r.json()
        return r


class Smoke:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.passed = 0

    def check(self, label: str, ok: bool, detail: Any = "") -> None:
        if not ok:
            print(f"FAIL  {label}  {str(detail)[:500]}")
            sys.exit(1)
        self.passed += 1
        print(f"ok    {label}")

    def run(self) -> None:
        anon = RetryingClient(base_url=self.base, timeout=120, headers=HEADERS)
        health = anon.get("/api/health")
        self.check("health", health.status_code == 200 and health.json().get("status") == "ok", health.text)
        ready = anon.get("/api/health/ready").json()
        self.check("readiness (database, migrations, catalogue)", ready.get("status") == "ok", ready)
        page = anon.get("/")
        self.check(
            "web UI is served", page.status_code == 200 and '<div id="root"' in page.text, page.status_code
        )
        spa = anon.get("/app/roadmaps")
        self.check("client-side routes fall back to the web UI", spa.status_code == 200, spa.status_code)
        self.check(
            "personal data needs a login",
            anon.get("/api/roadmaps").status_code == 401 and anon.get("/api/me/skills").status_code == 401,
        )

        a = Learner(self.base, "Smoke Learner A")
        b = Learner(self.base, "Smoke Learner B")
        self.check("two accounts registered", True)
        try:
            self.learner_flow(a, b)
        finally:
            # Always remove the throwaway accounts, also when a check failed.
            for learner in (a, b):
                r = learner.http.post("/api/auth/delete-account", json={"password": learner.password})
                if r.status_code != 204:
                    print(f"WARN  could not delete {learner.email}: {r.status_code}")
        self.check("accounts deleted", a.http.get("/api/auth/me").status_code == 401)
        print(f"\nAll {self.passed} checks passed against {self.base}")

    def learner_flow(self, a: Learner, b: Learner) -> None:

        skills = {s["slug"]: s["id"] for s in a.call("GET", "/api/catalog/skills")}
        roles = {r["slug"]: r["id"] for r in a.call("GET", "/api/catalog/roles")}
        self.check("catalogue lists skills and roles", len(skills) >= 20 and "backend-developer" in roles)

        a.call(
            "POST",
            "/api/profile/onboarding",
            json={
                "experience_level": "some",
                "interests": ["backend"],
                "career_goal": "Fictional smoke-test goal.",
                "target_role_id": roles["backend-developer"],
                "weekly_hours": 6,
                "target_weeks": 12,
                "study_days": ["mon", "wed", "sat"],
                "preferred_formats": ["hands_on"],
                "skills": [
                    {"skill_id": skills["python"], "level": 2},
                    {"skill_id": skills["git"], "level": 1},
                ],
            },
        )
        profile = a.call("GET", "/api/profile")["profile"]
        self.check(
            "onboarding saved the profile and target role",
            profile.get("onboarding_completed") is True
            and profile.get("target_role_id") == roles["backend-developer"],
            profile,
        )
        mine = a.call("GET", "/api/me/skills")
        self.check("skill profile has the onboarding ratings", len(mine) == 2, mine)
        a.call("POST", "/api/me/skills", 201, json={"skill_id": skills["sql"], "level": 1, "confidence": 2})

        gap = a.call("GET", "/api/gap", params={"role_id": roles["backend-developer"]})
        self.check(
            "gap analysis explains each requirement", len(gap["items"]) > 0 and "readiness_percent" in gap
        )

        rm = a.call("POST", "/api/roadmaps", 201, json={"role_id": roles["backend-developer"]})
        tasks = [t for p in rm["phases"] for t in p["tasks"]]
        self.check("roadmap generated with phases and tasks", len(rm["phases"]) > 0 and len(tasks) > 3)
        first = rm["phases"][0]
        done_id = first["tasks"][0]["id"]
        a.call("POST", f"/api/roadmaps/{rm['id']}/tasks/{done_id}/status", json={"status": "done"})
        order = [t["id"] for t in first["tasks"]]
        order[1], order[2] = order[2], order[1]
        a.call("PUT", f"/api/roadmaps/{rm['id']}/phases/{first['id']}/order", json={"task_ids": order})
        rm2 = a.call("GET", f"/api/roadmaps/{rm['id']}")
        got = [t["id"] for t in rm2["phases"][0]["tasks"]]
        self.check("task completed and tasks reordered", got[: len(order)] == order, got)
        a.call("POST", f"/api/roadmaps/{rm['id']}/pause")
        paused = a.call("GET", f"/api/roadmaps/{rm['id']}")["status"]
        a.call("POST", f"/api/roadmaps/{rm['id']}/resume")
        self.check("roadmap paused and resumed", paused == "paused")
        regen = a.call("POST", f"/api/roadmaps/{rm['id']}/regenerate", json={"phase_ids": [first["id"]]})
        kept = {t["id"]: t for p in regen["phases"] for t in p["tasks"]}
        self.check(
            "regeneration keeps completed work",
            kept.get(done_id, {}).get("status") == "done" and regen["regeneration"]["kept_completed"] == 1,
            regen.get("regeneration"),
        )

        quiz = a.call(
            "POST", "/api/quizzes", 201, json={"skill_id": skills["sql"], "count": 3, "source": "bank"}
        )
        answers = {
            q["id"]: ({"text": "COUNT"} if q["type"] == "short_answer" else {"selected": [0]})
            for q in quiz["questions"]
        }
        attempt = a.call("POST", f"/api/quizzes/{quiz['id']}/attempts", 201, json={"answers": answers})
        self.check(
            "quiz from the question bank scored with explanations",
            "percent" in attempt and all("explanation" in r for r in attempt["results"]),
            attempt,
        )

        explain = a.call(
            "POST",
            "/api/tutor/explain",
            json={"question": "What does an index do in SQL?", "skill_id": skills["sql"]},
        )
        self.check(
            "tutor answers (built-in when no AI key is configured)",
            explain.get("source") in ("builtin", "ai") and bool(explain.get("data", {}).get("explanation")),
            explain,
        )

        project = a.call(
            "POST",
            "/api/projects",
            201,
            json={
                "title": "Smoke test project",
                "repo_url": "https://github.com/example/smoke-project",
                "skill_ids": [skills["sql"]],
            },
        )
        self.check(
            "repository links are never claimed as verified", project.get("repo_verified") is False, project
        )
        upload = a.call(
            "POST",
            f"/api/projects/{project['id']}/files",
            201,
            content=b"# Smoke test notes\nFictional evidence.\n",
            headers={"X-Filename": "notes.md", "Content-Type": "text/markdown"},
        )
        download = a.http.get(f"/api/projects/{project['id']}/files/{upload['id']}")
        self.check(
            "evidence file uploaded and downloaded",
            download.status_code == 200 and b"Fictional" in download.content,
        )
        summary = a.call("POST", "/api/projects/summary", json={"use_ai": False})
        self.check("rule-based portfolio summary", bool(summary.get("data", {}).get("summary")), summary)

        analytics = a.call("GET", "/api/analytics", params={"weeks": 12})
        self.check(
            "analytics count the completed task",
            analytics["totals"]["tasks_completed_all_time"] >= 1
            and analytics["totals"]["quiz_attempts"] == 1,
            analytics["totals"],
        )
        self.check("dashboard loads", isinstance(a.call("GET", "/api/dashboard"), dict))

        export = a.call("GET", "/api/account/export")
        self.check(
            "data export contains the learner's records",
            export.get("format") == "skillpath-ai-export" and len(export.get("roadmaps", [])) == 1,
        )

        self.check(
            "another learner cannot read the roadmap, quiz or project",
            b.http.get(f"/api/roadmaps/{rm['id']}").status_code == 404
            and b.http.get(f"/api/quizzes/{quiz['id']}").status_code == 404
            and b.http.get(f"/api/projects/{project['id']}").status_code == 404
            and b.http.get(f"/api/projects/{project['id']}/files/{upload['id']}").status_code == 404,
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    Smoke(sys.argv[1]).run()
