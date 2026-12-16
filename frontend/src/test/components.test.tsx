import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChipToggle, GapStatusBadge, LevelMeter, NoGuaranteeNote, SourceLabel } from "@/components/common";
import { AuthProvider } from "@/lib/auth";
import { LoginPage } from "@/pages/Auth";
import Landing from "@/pages/Landing";
import { TutorResult } from "@/pages/Tutor";
import type { TutorMessage } from "@/lib/types";

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

function stubAnonymousServer() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/auth/config") return new Response(JSON.stringify({ registration_enabled: true }), { status: 200 });
      return new Response(JSON.stringify({ detail: "Not authenticated" }), { status: 401 });
    }),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("honest labelling", () => {
  it("never presents readiness as a career guarantee", () => {
    render(<NoGuaranteeNote />);
    expect(screen.getByText(/do not predict hiring, employment or salary outcomes/i)).toBeInTheDocument();
  });
  it("labels AI, bank and built-in content differently", () => {
    const { rerender } = render(<SourceLabel source="ai" provider="anthropic" />);
    expect(screen.getByText(/AI-generated \(anthropic\)/)).toBeInTheDocument();
    rerender(<SourceLabel source="bank" />);
    expect(screen.getByText("Question bank")).toBeInTheDocument();
    rerender(<SourceLabel source="builtin" />);
    expect(screen.getByText(/Built-in/)).toBeInTheDocument();
  });
  it("explains gap statuses, including self-reported ones", () => {
    render(<GapStatusBadge status="self_reported" />);
    const badge = screen.getByText("Self-reported");
    expect(badge).toHaveAttribute("title", expect.stringMatching(/your own rating only/));
  });
  it("shows the level label next to the meter", () => {
    render(<LevelMeter level={2} required={3} />);
    expect(screen.getByText("Intermediate")).toBeInTheDocument();
  });
  it("shows tutor uncertainty and the built-in fallback notice", () => {
    const m: TutorMessage = {
      id: "1",
      mode: "explain",
      level: "beginner",
      skill_name: "SQL",
      source: "builtin",
      provider: null,
      model: null,
      flags: [],
      notice: "No AI provider is configured. Showing SkillPath's built-in content instead.",
      created_at: new Date().toISOString(),
      data: {
        title: "SQL joins",
        explanation: "A join combines rows from two tables using a related column.",
        key_points: ["INNER JOIN keeps matching rows"],
        example: "SELECT * FROM a JOIN b ON a.id = b.a_id;",
        common_mistakes: [],
        check_questions: [],
        resources: [{ title: "javascript", kind: "official_docs", detail: "javascript:alert(1)" }],
        confidence: "medium",
        uncertainty_note: "Built-in summary.",
      },
    };
    render(<TutorResult m={m} />);
    expect(screen.getByText(/No AI provider is configured/)).toBeInTheDocument();
    expect(screen.getByText(/Always check against official documentation/)).toBeInTheDocument();
    // A non-http "official docs" link is rendered as text, never as a clickable link.
    expect(screen.queryByRole("link", { name: /javascript/ })).toBeNull();
  });
});

describe("controls", () => {
  it("chip toggles report their pressed state", async () => {
    const onClick = vi.fn();
    render(
      <ChipToggle selected={false} onClick={onClick}>
        Data
      </ChipToggle>,
    );
    const chip = screen.getByRole("button", { name: "Data" });
    expect(chip).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(chip);
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe("public pages", () => {
  it("renders the landing page with sign-up actions for anonymous visitors", async () => {
    stubAnonymousServer();
    render(wrap(<Landing />));
    expect(await screen.findByRole("link", { name: "Create account" })).toHaveAttribute("href", "/register");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/plan your path/i);
  });
  it("keeps the sign-in button disabled until both fields are filled", async () => {
    stubAnonymousServer();
    render(wrap(<LoginPage />));
    const button = await screen.findByRole("button", { name: "Sign in" });
    expect(button).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Email"), "learner@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "Correct-Horse-42");
    expect(button).toBeEnabled();
  });
});
