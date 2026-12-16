import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, filenameFromDisposition, setAccessToken } from "@/lib/api";
import { qs } from "@/lib/hooks";
import { bytes, formatDay, minutes, safeHref } from "@/lib/utils";
import { passwordProblems, safeNext } from "@/pages/Auth";
import { stepProblem, toggle, type OnboardingDraft } from "@/pages/Onboarding";
import { answeredCount } from "@/pages/Quiz";
import { toQuestion } from "@/pages/Quizzes";
import { move } from "@/pages/Roadmap";

const draft: OnboardingDraft = {
  experience_level: "new",
  current_role: "",
  experience_summary: "",
  interests: [],
  career_goal: "",
  target_role_id: "",
  weekly_hours: 5,
  study_days: ["mon"],
  target_weeks: 12,
  preferred_formats: ["reading"],
  explanation_level: "beginner",
  skills: {},
};

describe("formatting helpers", () => {
  it("formats minutes, sizes and calendar days", () => {
    expect(minutes(45)).toBe("45 min");
    expect(minutes(150)).toBe("2 h 30 min");
    expect(minutes(120)).toBe("2 h");
    expect(minutes(null)).toBe("—");
    expect(bytes(2048)).toBe("2.0 KB");
    expect(formatDay("2026-12-16")).toContain("2026");
  });
  it("builds query strings without empty values", () => {
    expect(qs({ weeks: 12, q: "", role: null })).toBe("?weeks=12");
  });
  it("reads download filenames", () => {
    expect(filenameFromDisposition("attachment; filename*=UTF-8''skillpath-export.json")).toBe("skillpath-export.json");
  });
});

describe("safety helpers", () => {
  it("only allows http(s) links from user input", () => {
    expect(safeHref("https://github.com/a/b")).toBe("https://github.com/a/b");
    expect(safeHref("javascript:alert(1)")).toBeUndefined();
    expect(safeHref("data:text/html,hi")).toBeUndefined();
    expect(safeHref("not a url")).toBeUndefined();
    expect(safeHref(null)).toBeUndefined();
  });
  it("only redirects inside the app after login", () => {
    expect(safeNext("/app/roadmaps")).toBe("/app/roadmaps");
    expect(safeNext("https://evil.example")).toBe("/app");
    expect(safeNext("//evil.example")).toBe("/app");
    expect(safeNext(null)).toBe("/app");
  });
  it("explains weak passwords", () => {
    expect(passwordProblems("Correct-Horse-42")).toEqual([]);
    expect(passwordProblems("short").length).toBeGreaterThan(0);
  });
});

describe("onboarding validation", () => {
  it("requires realistic time and at least one learning format", () => {
    expect(stepProblem(2, draft)).toBeNull();
    expect(stepProblem(2, { ...draft, weekly_hours: 0 })).toMatch(/between 0.5 and 60/);
    expect(stepProblem(2, { ...draft, target_weeks: 200 })).toMatch(/1 and 156/);
    expect(stepProblem(3, { ...draft, preferred_formats: [] })).toMatch(/at least one/);
  });
  it("toggles list values", () => {
    expect(toggle(["a"], "b")).toEqual(["a", "b"]);
    expect(toggle(["a", "b"], "a")).toEqual(["b"]);
  });
});

describe("roadmap and quiz helpers", () => {
  it("moves tasks up and down without going out of bounds", () => {
    expect(move(["a", "b", "c"], 1, -1)).toEqual(["b", "a", "c"]);
    expect(move(["a", "b", "c"], 1, 1)).toEqual(["a", "c", "b"]);
    expect(move(["a", "b"], 0, -1)).toEqual(["a", "b"]);
    expect(move(["a", "b"], 1, 1)).toEqual(["a", "b"]);
  });
  it("converts the question builder into the API shape", () => {
    const q = toQuestion({ type: "multiple_choice", prompt: " Pick two ", options: "A\nB\n\nC", correct: "1, 3", accepted: "x", rubric: "y", explanation: " Because. " });
    expect(q).toEqual({ type: "multiple_choice", prompt: "Pick two", options: ["A", "B", "C"], correct: [0, 2], accepted_answers: [], rubric: [], explanation: "Because." });
    const s = toQuestion({ type: "short_answer", prompt: "p", options: "A", correct: "1", accepted: "git status\nGit Status", rubric: "", explanation: "" });
    expect(s.options).toEqual([]);
    expect(s.accepted_answers).toEqual(["git status", "Git Status"]);
  });
  it("counts answered questions by type", () => {
    const qs2 = [
      { id: "1", type: "single_choice" as const },
      { id: "2", type: "short_answer" as const },
      { id: "3", type: "practical" as const },
    ];
    expect(answeredCount(qs2, {})).toBe(0);
    expect(answeredCount(qs2, { "1": { selected: [0] }, "2": { text: "  " }, "3": { text: "code" } })).toBe(2);
  });
});

describe("api client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    setAccessToken(null);
  });
  it("sends the CSRF client header and bearer token, and surfaces API errors", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Skill not found" }), { status: 404 }));
    vi.stubGlobal("fetch", fetchMock);
    setAccessToken("token-123");
    await expect(api("/api/me/skills/x")).rejects.toBeInstanceOf(ApiError);
    const [, init] = fetchMock.mock.calls[0];
    expect(init.headers["X-SP-Client"]).toBe("web");
    expect(init.headers.Authorization).toBe("Bearer token-123");
    expect(init.credentials).toBe("same-origin");
  });
  it("posts JSON bodies", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await api("/api/profile", { method: "PUT", body: { weekly_hours: 5 } });
    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe("PUT");
    expect(init.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(init.body)).toEqual({ weekly_hours: 5 });
  });
});
