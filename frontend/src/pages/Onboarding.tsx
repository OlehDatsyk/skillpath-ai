import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { Logo } from "@/components/AppShell";
import { ChipToggle, ErrorState, NoGuaranteeNote, Spinner } from "@/components/common";
import { DAYS, EXPERIENCE, EXPLANATION, FORMATS, INTEREST_SUGGESTIONS } from "@/components/profileOptions";
import { Button } from "@/components/ui/button";
import { Alert, Card, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useCatalogSkills, useDocumentTitle, useInvalidateLearning, useProfile, useRoles } from "@/lib/hooks";
import type { RoleDetail } from "@/lib/types";
import { cn, LEVEL_HINTS, LEVEL_LABELS } from "@/lib/utils";

const STEPS = ["About you", "Goal", "Time", "How you learn", "Current skills"] as const;

export interface OnboardingDraft {
  experience_level: "new" | "some" | "working" | "experienced";
  current_role: string;
  experience_summary: string;
  interests: string[];
  career_goal: string;
  target_role_id: string;
  weekly_hours: number;
  study_days: string[];
  target_weeks: number;
  preferred_formats: string[];
  explanation_level: "beginner" | "intermediate" | "advanced";
  skills: Record<string, { level: number; confidence: number }>;
}

/** Validation for each wizard step; returns a message for the first problem, or null. */
export function stepProblem(step: number, d: OnboardingDraft): string | null {
  if (step === 2) {
    if (!(d.weekly_hours >= 0.5 && d.weekly_hours <= 60)) return "Weekly study time must be between 0.5 and 60 hours.";
    if (!(d.target_weeks >= 1 && d.target_weeks <= 156)) return "The timeframe must be between 1 and 156 weeks.";
  }
  if (step === 3 && d.preferred_formats.length === 0) return "Choose at least one way you like to learn.";
  return null;
}

export function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

function StepFrame({ title, description, children }: { title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-foreground">{title}</h2>
        {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
      </div>
      {children}
    </div>
  );
}

export default function Onboarding() {
  useDocumentTitle("Onboarding");
  const navigate = useNavigate();
  const { reload } = useAuth();
  const invalidate = useInvalidateLearning();
  const profileQuery = useProfile();
  const roles = useRoles();
  const skills = useCatalogSkills();
  const [step, setStep] = useState(0);
  const [draft, setDraft] = useState<OnboardingDraft | null>(null);
  const [interest, setInterest] = useState("");
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    if (draft || !profileQuery.data) return;
    const p = profileQuery.data.profile;
    setDraft({
      experience_level: p.experience_level ?? "new",
      current_role: p.current_role ?? "",
      experience_summary: p.experience_summary ?? "",
      interests: p.interests ?? [],
      career_goal: p.career_goal ?? "",
      target_role_id: p.target_role_id ?? "",
      weekly_hours: p.weekly_hours ?? 5,
      study_days: p.study_days?.length ? p.study_days : ["mon", "wed", "sat"],
      target_weeks: p.target_weeks ?? 16,
      preferred_formats: p.preferred_formats?.length ? p.preferred_formats : [],
      explanation_level: p.explanation_level ?? "beginner",
      skills: {},
    });
  }, [draft, profileQuery.data]);

  const mySkills = useQuery({ queryKey: ["me", "skills"], queryFn: () => api<{ skill_id: string; level: number; confidence: number }[]>("/api/me/skills") });
  useEffect(() => {
    if (!mySkills.data || !draft || Object.keys(draft.skills).length) return;
    const existing = Object.fromEntries(mySkills.data.map((s) => [s.skill_id, { level: s.level, confidence: s.confidence }]));
    if (Object.keys(existing).length) setDraft({ ...draft, skills: existing });
  }, [mySkills.data, draft]);

  const role = useQuery({
    queryKey: ["catalog", "role", draft?.target_role_id],
    queryFn: () => api<RoleDetail>(`/api/catalog/roles/${draft!.target_role_id}`),
    enabled: Boolean(draft?.target_role_id),
  });

  const roleSkillIds = useMemo(() => new Set(role.data?.requirements.map((r) => r.skill_id) ?? []), [role.data]);
  const skillList = useMemo(() => {
    const all = skills.data ?? [];
    const relevant = all.filter((s) => roleSkillIds.has(s.id) || draft?.skills[s.id]);
    return showAll || relevant.length === 0 ? all : relevant;
  }, [skills.data, roleSkillIds, showAll, draft?.skills]);

  const submit = useMutation({
    mutationFn: () => {
      const d = draft!;
      return api("/api/profile/onboarding", {
        body: {
          experience_level: d.experience_level,
          current_role: d.current_role,
          experience_summary: d.experience_summary,
          interests: d.interests,
          career_goal: d.career_goal,
          target_role_id: d.target_role_id || null,
          weekly_hours: d.weekly_hours,
          study_days: d.study_days,
          target_weeks: d.target_weeks,
          preferred_formats: d.preferred_formats,
          explanation_level: d.explanation_level,
          skills: Object.entries(d.skills).map(([skill_id, v]) => ({ skill_id, ...v })),
        },
      });
    },
    onSuccess: async () => {
      await reload();
      await invalidate();
      toast.success("Your learning profile is ready");
      navigate(draft?.target_role_id ? "/app/gap" : "/app/careers", { replace: true });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (profileQuery.isError) return <div className="p-6"><ErrorState error={profileQuery.error} retry={profileQuery.refetch} /></div>;
  if (!draft) return <Spinner />;
  const set = (patch: Partial<OnboardingDraft>) => setDraft({ ...draft, ...patch });
  const problem = stepProblem(step, draft);
  const last = step === STEPS.length - 1;

  return (
    <div className="min-h-screen bg-background px-4 py-8">
      <div className="mx-auto max-w-3xl">
        <div className="mb-6 flex items-center justify-between">
          <Link to="/app">
            <Logo />
          </Link>
          <Link to="/app" className="text-sm text-muted-foreground hover:underline">
            Skip for now
          </Link>
        </div>
        <ol className="mb-6 flex flex-wrap gap-2" aria-label="Onboarding steps">
          {STEPS.map((label, i) => (
            <li key={label}>
              <button
                type="button"
                onClick={() => i < step && setStep(i)}
                disabled={i > step}
                aria-current={i === step ? "step" : undefined}
                className={cn(
                  "flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium",
                  i === step ? "bg-primary text-primary-foreground" : i < step ? "bg-accent/10 text-accent hover:bg-accent/20" : "bg-muted text-muted-foreground",
                )}
              >
                {i < step ? <Check className="size-3" aria-hidden /> : <span aria-hidden>{i + 1}</span>} {label}
              </button>
            </li>
          ))}
        </ol>
        <Card className="p-6">
          {step === 0 && (
            <StepFrame title="Tell us where you are starting from" description="Everyone starts somewhere different. This shapes the pace and the level of explanations.">
              <fieldset className="grid gap-2 sm:grid-cols-2">
                <legend className="sr-only">Experience</legend>
                {EXPERIENCE.map((e) => (
                  <label
                    key={e.value}
                    className={cn(
                      "cursor-pointer rounded-lg border p-3 text-sm",
                      draft.experience_level === e.value ? "border-accent bg-accent/5" : "border-input hover:bg-muted",
                    )}
                  >
                    <input type="radio" name="experience" className="sr-only" checked={draft.experience_level === e.value} onChange={() => set({ experience_level: e.value })} />
                    <span className="font-medium text-foreground">{e.label}</span>
                    <span className="mt-0.5 block text-xs text-muted-foreground">{e.hint}</span>
                  </label>
                ))}
              </fieldset>
              <Field label="Current role or situation (optional)" htmlFor="current-role">
                <Input id="current-role" value={draft.current_role} maxLength={160} onChange={(e) => set({ current_role: e.target.value })} placeholder="e.g. Customer support, student, accountant" />
              </Field>
              <Field label="Anything else about your background? (optional)" htmlFor="summary" hint="Only you can see this. Don't include sensitive personal data.">
                <Textarea id="summary" value={draft.experience_summary} maxLength={4000} onChange={(e) => set({ experience_summary: e.target.value })} />
              </Field>
            </StepFrame>
          )}

          {step === 1 && (
            <StepFrame title="What are you aiming for?" description="Pick a target role from the curated catalogue. You can change it any time in the career explorer.">
              <Field label="Interests" htmlFor="interest-input">
                <div className="flex flex-wrap gap-2">
                  {[...new Set([...INTEREST_SUGGESTIONS, ...draft.interests])].map((i) => (
                    <ChipToggle key={i} selected={draft.interests.includes(i)} onClick={() => set({ interests: toggle(draft.interests, i) })}>
                      {i}
                    </ChipToggle>
                  ))}
                </div>
                <form
                  className="mt-2 flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const v = interest.trim();
                    if (v && !draft.interests.includes(v) && draft.interests.length < 12) set({ interests: [...draft.interests, v] });
                    setInterest("");
                  }}
                >
                  <Input id="interest-input" value={interest} maxLength={60} onChange={(e) => setInterest(e.target.value)} placeholder="Add your own interest" />
                  <Button type="submit" variant="outline" disabled={!interest.trim()}>
                    Add
                  </Button>
                </form>
              </Field>
              <Field label="Career goal in your own words (optional)" htmlFor="goal">
                <Textarea id="goal" value={draft.career_goal} maxLength={2000} onChange={(e) => set({ career_goal: e.target.value })} placeholder="e.g. Move from support into a junior backend role within a year." />
              </Field>
              <Field label="Target role" htmlFor="target-role" hint="Role profiles are reference information, not job descriptions or promises of employment.">
                {roles.isLoading ? (
                  <Spinner />
                ) : (
                  <Select id="target-role" value={draft.target_role_id} onChange={(e) => set({ target_role_id: e.target.value })}>
                    <option value="">Not sure yet — I'll explore first</option>
                    {(roles.data ?? []).map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.title}
                        {r.is_custom ? " (your custom role)" : ""}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              {role.data && <p className="text-sm text-muted-foreground">{role.data.summary}</p>}
            </StepFrame>
          )}

          {step === 2 && (
            <StepFrame title="How much time do you have?" description="Your roadmap is scheduled around this. Be realistic: a plan you can keep beats an ambitious one you can't.">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Hours per week" htmlFor="hours" hint="Between 0.5 and 60.">
                  <Input id="hours" type="number" min={0.5} max={60} step={0.5} value={draft.weekly_hours} onChange={(e) => set({ weekly_hours: Number(e.target.value) })} />
                </Field>
                <Field label="Timeframe (weeks)" htmlFor="weeks" hint="When you'd like to reach the goal. 1-156 weeks.">
                  <Input id="weeks" type="number" min={1} max={156} value={draft.target_weeks} onChange={(e) => set({ target_weeks: Number(e.target.value) })} />
                </Field>
              </div>
              <div>
                <p className="mb-2 text-sm font-medium text-foreground/80">Days you usually study</p>
                <div className="flex flex-wrap gap-2">
                  {DAYS.map((d) => (
                    <ChipToggle key={d.value} selected={draft.study_days.includes(d.value)} onClick={() => set({ study_days: toggle(draft.study_days, d.value) })}>
                      {d.label}
                    </ChipToggle>
                  ))}
                </div>
              </div>
            </StepFrame>
          )}

          {step === 3 && (
            <StepFrame title="How do you like to learn?" description="SkillPath favours these formats when it builds tasks. Choose at least one.">
              <div className="flex flex-wrap gap-2">
                {FORMATS.map((f) => (
                  <ChipToggle key={f.value} selected={draft.preferred_formats.includes(f.value)} onClick={() => set({ preferred_formats: toggle(draft.preferred_formats, f.value) })}>
                    {f.label}
                  </ChipToggle>
                ))}
              </div>
              <fieldset className="grid gap-2 sm:grid-cols-3">
                <legend className="mb-2 text-sm font-medium text-foreground/80">Explanation level for the tutor</legend>
                {EXPLANATION.map((e) => (
                  <label
                    key={e.value}
                    className={cn("cursor-pointer rounded-lg border p-3 text-sm", draft.explanation_level === e.value ? "border-accent bg-accent/5" : "border-input hover:bg-muted")}
                  >
                    <input type="radio" name="explanation" className="sr-only" checked={draft.explanation_level === e.value} onChange={() => set({ explanation_level: e.value })} />
                    <span className="font-medium text-foreground">{e.label}</span>
                    <span className="mt-0.5 block text-xs text-muted-foreground">{e.hint}</span>
                  </label>
                ))}
              </fieldset>
            </StepFrame>
          )}

          {step === 4 && (
            <StepFrame
              title="Rate your current skills"
              description={
                role.data
                  ? `Showing the skills in the ${role.data.title} profile. Leave a skill at "None" if you have not used it. You can refine everything later.`
                  : "Rate any skills you already have. You can refine everything later in your skill profile."
              }
            >
              {skills.isLoading ? (
                <Spinner />
              ) : (
                <div className="space-y-2">
                  {skillList.map((s) => {
                    const value = draft.skills[s.id]?.level ?? 0;
                    return (
                      <div key={s.id} className="flex flex-col gap-2 rounded-lg border border-border p-3 sm:flex-row sm:items-center sm:justify-between">
                        <div className="min-w-0">
                          <p className="text-sm font-medium text-foreground">{s.name}</p>
                          <p className="text-xs text-muted-foreground">{s.category}</p>
                        </div>
                        <div className="flex flex-wrap gap-1" role="radiogroup" aria-label={`Level for ${s.name}`}>
                          {LEVEL_LABELS.map((label, lvl) => (
                            <button
                              key={label}
                              type="button"
                              role="radio"
                              aria-checked={value === lvl}
                              title={LEVEL_HINTS[lvl]}
                              onClick={() => {
                                const next = { ...draft.skills };
                                if (lvl === 0) delete next[s.id];
                                else next[s.id] = { level: lvl, confidence: draft.skills[s.id]?.confidence ?? 3 };
                                set({ skills: next });
                              }}
                              className={cn(
                                "rounded-md border px-2 py-1 text-xs",
                                value === lvl ? "border-primary bg-primary text-primary-foreground" : "border-input bg-card text-foreground/80 hover:bg-muted",
                              )}
                            >
                              {label}
                            </button>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                  {roleSkillIds.size > 0 && (
                    <Button variant="link" className="px-0" onClick={() => setShowAll(!showAll)}>
                      {showAll ? "Show only the target role's skills" : "Show every skill in the catalogue"}
                    </Button>
                  )}
                </div>
              )}
              <NoGuaranteeNote>Levels are your own self-assessment. SkillPath uses them to plan; it does not verify or certify them.</NoGuaranteeNote>
            </StepFrame>
          )}

          {problem && (
            <Alert tone="warning" className="mt-5">
              {problem}
            </Alert>
          )}
          <div className="mt-6 flex items-center justify-between gap-2">
            <Button variant="outline" onClick={() => setStep(step - 1)} disabled={step === 0}>
              <ArrowLeft /> Back
            </Button>
            {last ? (
              <Button onClick={() => submit.mutate()} loading={submit.isPending}>
                Finish onboarding <Check />
              </Button>
            ) : (
              <Button onClick={() => setStep(step + 1)} disabled={Boolean(problem)}>
                Next <ArrowRight />
              </Button>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
