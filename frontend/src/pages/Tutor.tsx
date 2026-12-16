import { useQuery } from "@tanstack/react-query";
import { Bot, BookOpen, CircleAlert, Code2, ExternalLink, History, MessageSquareText, SearchCheck, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { AINotice, ErrorState, SourceLabel, Spinner } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Alert, Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useCatalogSkills, useDocumentTitle } from "@/lib/hooks";
import type { AIStatus, ExplanationLevel, Exercise, Explanation, Review, TutorMessage, TutorMode } from "@/lib/types";
import { safeHref, timeAgo } from "@/lib/utils";

const VERDICT: Record<Review["verdict"], { tone: "green" | "amber" | "red" | "neutral"; label: string }> = {
  correct: { tone: "green", label: "Correct" },
  partially_correct: { tone: "amber", label: "Partially correct" },
  incorrect: { tone: "red", label: "Incorrect" },
  cannot_tell: { tone: "neutral", label: "Cannot tell" },
};

function Section({ title, items }: { title: string; items: string[] }) {
  if (!items?.length) return null;
  return (
    <div>
      <p className="mb-1 text-sm font-semibold text-foreground">{title}</p>
      <ul className="list-disc space-y-0.5 pl-5 text-sm text-foreground/90">
        {items.map((i) => (
          <li key={i}>{i}</li>
        ))}
      </ul>
    </div>
  );
}

function Uncertainty({ confidence, note }: { confidence: string; note: string }) {
  return (
    <p className="flex items-start gap-1.5 rounded-md bg-muted px-3 py-2 text-xs text-muted-foreground">
      <CircleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden />
      <span>
        Confidence: <span className="font-medium capitalize">{confidence}</span>
        {note ? ` · ${note}` : ""} Always check against official documentation.
      </span>
    </p>
  );
}

function ExplanationView({ d }: { d: Explanation }) {
  return (
    <div className="space-y-4">
      <h3 className="text-base font-semibold text-foreground">{d.title}</h3>
      <p className="whitespace-pre-line text-sm leading-relaxed text-foreground/90">{d.explanation}</p>
      <Section title="Key points" items={d.key_points} />
      {d.example && (
        <div>
          <p className="mb-1 text-sm font-semibold text-foreground">Example</p>
          <pre className="overflow-x-auto rounded-lg bg-muted p-3 text-xs">
            <code>{d.example}</code>
          </pre>
        </div>
      )}
      <Section title="Common mistakes" items={d.common_mistakes} />
      <Section title="Check your understanding" items={d.check_questions} />
      {d.resources?.length > 0 && (
        <div>
          <p className="mb-1 text-sm font-semibold text-foreground">Where to go next</p>
          <ul className="space-y-1 text-sm">
            {d.resources.map((r) => {
              const href = r.kind === "official_docs" ? safeHref(r.detail) : undefined;
              return (
                <li key={r.title + r.detail}>
                  <Badge className="mr-1">{r.kind === "official_docs" ? "Official docs" : r.kind === "search_term" ? "Search for" : "Practice"}</Badge>
                  {href ? (
                    <a className="inline-flex items-center gap-0.5 text-accent hover:underline" href={href} target="_blank" rel="noopener noreferrer">
                      {r.title} <ExternalLink className="size-3" aria-hidden />
                    </a>
                  ) : (
                    <>
                      <span className="font-medium">{r.title}</span> — <span className="text-muted-foreground">{r.detail}</span>
                    </>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      <Uncertainty confidence={d.confidence} note={d.uncertainty_note} />
    </div>
  );
}

function ExerciseView({ d, onReview }: { d: Exercise; onReview?: (question: string) => void }) {
  const [hints, setHints] = useState(0);
  const [solution, setSolution] = useState(false);
  return (
    <div className="space-y-4">
      <h3 className="flex items-center gap-2 text-base font-semibold text-foreground">
        {d.title} <Badge>{d.language}</Badge>
      </h3>
      <p className="whitespace-pre-line text-sm text-foreground/90">{d.prompt}</p>
      {d.starter_code && (
        <pre className="overflow-x-auto rounded-lg bg-muted p-3 text-xs">
          <code>{d.starter_code}</code>
        </pre>
      )}
      {d.test_cases?.length > 0 && (
        <div>
          <p className="mb-1 text-sm font-semibold">Test cases</p>
          <ul className="space-y-1 text-xs">
            {d.test_cases.map((t, i) => (
              <li key={i} className="rounded bg-muted px-2 py-1 font-mono">
                {t.input} → {t.expected}
              </li>
            ))}
          </ul>
        </div>
      )}
      {d.hints?.length > 0 && (
        <div className="space-y-1">
          {d.hints.slice(0, hints).map((h, i) => (
            <p key={i} className="text-sm text-foreground/80">
              Hint {i + 1}: {h}
            </p>
          ))}
          {hints < d.hints.length && (
            <Button variant="outline" size="sm" onClick={() => setHints(hints + 1)}>
              Show hint {hints + 1}
            </Button>
          )}
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" onClick={() => setSolution(!solution)} aria-expanded={solution}>
          {solution ? "Hide" : "Show"} solution outline
        </Button>
        {onReview && (
          <Button size="sm" onClick={() => onReview(`${d.title}\n\n${d.prompt}`)}>
            <SearchCheck /> Submit my answer for review
          </Button>
        )}
      </div>
      {solution && <p className="whitespace-pre-line rounded-lg border border-border p-3 text-sm">{d.solution_outline}</p>}
      <Uncertainty confidence={d.confidence} note={d.uncertainty_note} />
    </div>
  );
}

function ReviewView({ d }: { d: Review }) {
  const v = VERDICT[d.verdict];
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <Badge tone={v.tone}>{v.label}</Badge>
        <span className="text-sm tabular-nums text-muted-foreground">Score {Math.round(d.score * 100)}%</span>
      </div>
      <p className="whitespace-pre-line text-sm text-foreground/90">{d.feedback}</p>
      {d.mistakes?.length > 0 && (
        <div>
          <p className="mb-1 text-sm font-semibold">Mistakes</p>
          <ul className="space-y-2 text-sm">
            {d.mistakes.map((m) => (
              <li key={m.issue} className="rounded-lg border border-border p-2">
                <span className="font-medium">{m.issue}</span>
                {m.explanation && <span className="block text-muted-foreground">{m.explanation}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      <Section title="What to study next" items={d.suggestions} />
      {d.rubric && d.rubric.length > 0 && <Section title="Rubric used" items={d.rubric} />}
      <Uncertainty confidence={d.confidence} note={d.uncertainty_note} />
    </div>
  );
}

export function TutorResult({ m, onReview }: { m: TutorMessage; onReview?: (question: string) => void }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <SourceLabel source={m.source} provider={m.provider} />
        <Badge className="capitalize">{m.level}</Badge>
        {m.skill_name && <Badge>{m.skill_name}</Badge>}
        <span>{timeAgo(m.created_at)}</span>
      </div>
      <AINotice notice={m.notice} flags={m.flags} />
      {m.mode === "explain" && <ExplanationView d={m.data as Explanation} />}
      {m.mode === "exercise" && <ExerciseView d={m.data as Exercise} onReview={onReview} />}
      {m.mode === "review" && <ReviewView d={m.data as Review} />}
    </div>
  );
}

function HistoryPanel({ onOpen }: { onOpen: (m: TutorMessage) => void }) {
  const q = useQuery({ queryKey: ["tutor", "history"], queryFn: () => api<TutorMessage[]>("/api/tutor/history?limit=50") });
  const [clearing, setClearing] = useState(false);
  const del = useAction((id: string) => api(`/api/tutor/history/${id}`, { method: "DELETE" }), { onSuccess: () => void q.refetch() });
  const clear = useAction(() => api("/api/tutor/history", { method: "DELETE" }), {
    success: "Tutor history cleared",
    onSuccess: () => {
      setClearing(false);
      void q.refetch();
    },
  });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.refetch} />;
  if (!q.data!.length) return <EmptyState icon={<History />} title="No history yet" description="Your explanations, exercises and reviews are saved here, privately." />;
  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <Button variant="outline" size="sm" onClick={() => setClearing(true)}>
          <Trash2 /> Clear history
        </Button>
      </div>
      <Card>
        <ul className="divide-y divide-border">
          {q.data!.map((m) => (
            <li key={m.id} className="flex items-start justify-between gap-3 px-4 py-3">
              <button className="min-w-0 text-left" onClick={() => onOpen(m)}>
                <span className="block truncate text-sm font-medium text-foreground hover:underline">{(m.data as { title?: string }).title ?? m.prompt?.slice(0, 80) ?? m.mode}</span>
                <span className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <Badge className="capitalize">{m.mode}</Badge> <SourceLabel source={m.source} provider={m.provider} /> {timeAgo(m.created_at)}
                </span>
              </button>
              <Button variant="ghost" size="icon" aria-label="Delete this entry" onClick={() => del.mutate(m.id)}>
                <Trash2 />
              </Button>
            </li>
          ))}
        </ul>
      </Card>
      <ConfirmDialog
        open={clearing}
        onOpenChange={setClearing}
        title="Clear all tutor history?"
        description="Every saved explanation, exercise and review is permanently deleted."
        confirmLabel="Clear history"
        loading={clear.isPending}
        onConfirm={() => clear.mutate(undefined)}
      />
    </div>
  );
}

export default function Tutor() {
  useDocumentTitle("AI tutor");
  const { profile } = useAuth();
  const skills = useCatalogSkills();
  const status = useQuery({ queryKey: ["tutor", "status"], queryFn: () => api<AIStatus>("/api/tutor/status") });
  const [mode, setMode] = useState<TutorMode | "history">("explain");
  const [level, setLevel] = useState<ExplanationLevel>(profile?.explanation_level ?? "beginner");
  const [skillId, setSkillId] = useState("");
  const [question, setQuestion] = useState("");
  const [topic, setTopic] = useState("");
  const [language, setLanguage] = useState("");
  const [reviewQuestion, setReviewQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<TutorMessage | null>(null);

  const ask = useAction(
    (m: TutorMode) => {
      const common = { level, skill_id: skillId || null };
      if (m === "explain") return api<TutorMessage>("/api/tutor/explain", { body: { ...common, question } });
      if (m === "exercise") return api<TutorMessage>("/api/tutor/exercise", { body: { ...common, topic, language } });
      return api<TutorMessage>("/api/tutor/review", { body: { ...common, question: reviewQuestion, answer } });
    },
    { onSuccess: (m) => setResult(m) },
  );
  const submit = (m: TutorMode) => (e: FormEvent) => {
    e.preventDefault();
    setResult(null);
    ask.mutate(m);
  };

  const controls = (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label="Level" htmlFor="tutor-level">
        <Select id="tutor-level" value={level} onChange={(e) => setLevel(e.target.value as ExplanationLevel)}>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </Select>
      </Field>
      <Field label="Skill (optional)" htmlFor="tutor-skill">
        <Select id="tutor-skill" value={skillId} onChange={(e) => setSkillId(e.target.value)}>
          <option value="">Any</option>
          {(skills.data ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
      </Field>
    </div>
  );

  return (
    <div className="space-y-6">
      <PageHeader title="AI tutor" description="Explanations, practice exercises and answer reviews at your level. Your questions and the answers are saved privately to your account." />
      {status.data &&
        (status.data.configured ? (
          <Alert tone="info">
            <Bot className="mr-1 inline size-4" aria-hidden /> Using {status.data.provider} ({status.data.model}). Up to {status.data.requests_per_day} AI requests per day. AI answers are validated
            but can still be wrong; links are limited to official documentation sites.
          </Alert>
        ) : (
          <Alert tone="warning" title="AI is not configured on this server">
            {status.data.message} The tutor still works: you get SkillPath's built-in explanations, exercises and rubric-based reviews, clearly labelled as built-in.
          </Alert>
        ))}
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardContent className="pt-5">
            <Tabs value={mode} onValueChange={(v) => setMode(v as TutorMode | "history")}>
              <TabsList className="grid h-auto w-full grid-cols-2 sm:grid-cols-4">
                <TabsTrigger value="explain" className="justify-center px-1">
                  <BookOpen /> Explain
                </TabsTrigger>
                <TabsTrigger value="exercise" className="justify-center px-1">
                  <Code2 /> Exercise
                </TabsTrigger>
                <TabsTrigger value="review" className="justify-center px-1">
                  <SearchCheck /> Review
                </TabsTrigger>
                <TabsTrigger value="history" className="justify-center px-1">
                  <History /> History
                </TabsTrigger>
              </TabsList>
              <TabsContent value="explain">
                <form onSubmit={submit("explain")} className="space-y-4">
                  {controls}
                  <Field label="What would you like explained?" htmlFor="q">
                    <Textarea id="q" rows={5} value={question} maxLength={4000} onChange={(e) => setQuestion(e.target.value)} placeholder="e.g. What is the difference between a list and a tuple in Python?" />
                  </Field>
                  <Button type="submit" loading={ask.isPending} disabled={question.trim().length < 2}>
                    <MessageSquareText /> Explain
                  </Button>
                </form>
              </TabsContent>
              <TabsContent value="exercise">
                <form onSubmit={submit("exercise")} className="space-y-4">
                  {controls}
                  <Field label="Topic (optional)" htmlFor="topic">
                    <Input id="topic" value={topic} maxLength={500} onChange={(e) => setTopic(e.target.value)} placeholder="e.g. SQL joins" />
                  </Field>
                  <Field label="Language (optional)" htmlFor="lang">
                    <Select id="lang" value={language} onChange={(e) => setLanguage(e.target.value)}>
                      <option value="">Best fit</option>
                      {["python", "javascript", "typescript", "sql", "bash", "pseudocode"].map((l) => (
                        <option key={l} value={l}>
                          {l}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <Button type="submit" loading={ask.isPending} disabled={!skillId && !topic.trim()}>
                    <Code2 /> Create exercise
                  </Button>
                  {!skillId && !topic.trim() && <p className="text-xs text-muted-foreground">Choose a skill or type a topic.</p>}
                </form>
              </TabsContent>
              <TabsContent value="review">
                <form onSubmit={submit("review")} className="space-y-4">
                  {controls}
                  <Field label="Question or task" htmlFor="rq">
                    <Textarea id="rq" rows={3} value={reviewQuestion} maxLength={4000} onChange={(e) => setReviewQuestion(e.target.value)} />
                  </Field>
                  <Field label="Your answer or code" htmlFor="ra">
                    <Textarea id="ra" rows={8} className="font-mono text-xs" value={answer} maxLength={8000} onChange={(e) => setAnswer(e.target.value)} />
                  </Field>
                  <Button type="submit" loading={ask.isPending} disabled={!answer.trim()}>
                    <SearchCheck /> Review my answer
                  </Button>
                </form>
              </TabsContent>
              <TabsContent value="history">
                <HistoryPanel
                  onOpen={(m) => {
                    setResult(m);
                  }}
                />
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Answer</CardTitle>
          </CardHeader>
          <CardContent>
            {ask.isPending ? (
              <Spinner label="Thinking" />
            ) : result ? (
              <TutorResult
                m={result}
                onReview={(q) => {
                  setReviewQuestion(q);
                  setAnswer("");
                  setMode("review");
                }}
              />
            ) : (
              <EmptyState icon={<Bot />} title="Ask something" description="Pick a mode on the left. Nothing is sent to an AI provider unless one is configured on this server." />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
