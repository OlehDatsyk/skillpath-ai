import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Flag, RotateCcw, SearchCheck, XCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router";
import { toast } from "sonner";
import { AINotice, ErrorState, SourceLabel, Spinner } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/overlay";
import { Alert, Badge, Card, Field, Input, PageHeader, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { useDocumentTitle, useInvalidateLearning } from "@/lib/hooks";
import type { Attempt, Question, QuestionResult, Quiz, TutorMessage } from "@/lib/types";
import { cn, timeAgo } from "@/lib/utils";
import { TutorResult } from "./Tutor";

type Answers = Record<string, { selected?: number[]; text?: string }>;

/** Count questions that have an answer (pure helper, unit-tested). */
export function answeredCount(questions: Pick<Question, "id" | "type">[], answers: Answers): number {
  return questions.filter((q) => {
    const a = answers[q.id];
    if (!a) return false;
    return q.type === "short_answer" || q.type === "practical" ? Boolean(a.text?.trim()) : Boolean(a.selected?.length);
  }).length;
}

function QuestionInput({ q, value, onChange, disabled }: { q: Question; value: Answers[string] | undefined; onChange: (v: Answers[string]) => void; disabled: boolean }) {
  if (q.type === "single_choice" || q.type === "multiple_choice") {
    const selected = value?.selected ?? [];
    const multi = q.type === "multiple_choice";
    return (
      <fieldset className="space-y-2">
        <legend className="sr-only">{q.prompt}</legend>
        {multi && <p className="text-xs text-muted-foreground">Select all that apply.</p>}
        {q.options.map((opt, i) => (
          <label key={i} className={cn("flex cursor-pointer items-start gap-2 rounded-lg border p-2.5 text-sm", selected.includes(i) ? "border-accent bg-accent/5" : "border-input hover:bg-muted")}>
            <input
              type={multi ? "checkbox" : "radio"}
              name={q.id}
              className="mt-0.5"
              disabled={disabled}
              checked={selected.includes(i)}
              onChange={() => onChange({ selected: multi ? (selected.includes(i) ? selected.filter((x) => x !== i) : [...selected, i]) : [i] })}
            />
            <span>{opt}</span>
          </label>
        ))}
      </fieldset>
    );
  }
  return (
    <div className="space-y-1">
      {q.type === "practical" && (
        <p className="text-xs text-muted-foreground">Practical task: not auto-graded. Compare your answer with the rubric afterwards, or ask the tutor for feedback.</p>
      )}
      {q.type === "practical" && q.rubric && q.rubric.length > 0 && (
        <ul className="list-disc pl-5 text-xs text-muted-foreground">
          {q.rubric.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
      {q.type === "short_answer" ? (
        <Input aria-label={`Answer for: ${q.prompt}`} value={value?.text ?? ""} maxLength={2000} disabled={disabled} onChange={(e) => onChange({ text: e.target.value })} />
      ) : (
        <Textarea aria-label={`Answer for: ${q.prompt}`} rows={6} className="font-mono text-xs" value={value?.text ?? ""} maxLength={8000} disabled={disabled} onChange={(e) => onChange({ text: e.target.value })} />
      )}
    </div>
  );
}

function FlagDialog({ quizId, q, onClose }: { quizId: string; q: Question; onClose: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const [pending, setPending] = useState(false);
  const send = async (flagged: boolean) => {
    setPending(true);
    try {
      await api(`/api/quizzes/${quizId}/questions/${q.id}/flag`, { body: { reason, flagged } });
      await qc.invalidateQueries({ queryKey: ["quiz", quizId] });
      toast.success(flagged ? "Question flagged. It no longer counts toward scores." : "Flag removed");
      onClose();
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setPending(false);
    }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={q.flagged ? "Remove flag?" : "Flag this question"} description="Flag questions that are wrong, unclear or off-topic. Flagged questions are excluded from future scores.">
        {q.flagged ? (
          <div className="flex justify-end">
            <Button onClick={() => send(false)} loading={pending}>
              Remove flag
            </Button>
          </div>
        ) : (
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void send(true);
            }}
          >
            <Field label="What is wrong? (optional)" htmlFor="flag-reason">
              <Textarea id="flag-reason" value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} />
            </Field>
            <div className="flex justify-end">
              <Button type="submit" loading={pending}>
                <Flag /> Flag question
              </Button>
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}

function ResultCard({ q, r, quizId, onFlag }: { q: Question; r?: QuestionResult; quizId: string; onFlag: () => void }) {
  const [feedback, setFeedback] = useState<TutorMessage | null>(null);
  const [asking, setAsking] = useState(false);
  const askTutor = async () => {
    setAsking(true);
    try {
      setFeedback(await api<TutorMessage>("/api/tutor/review", { body: { quiz_question_id: q.id, answer: r?.your_answer?.text ?? "" } }));
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setAsking(false);
    }
  };
  void quizId;
  return (
    <Card className={cn("p-4", q.flagged && "opacity-70")}>
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-foreground">
          {q.position + 1}. {q.prompt}
        </p>
        <div className="flex shrink-0 items-center gap-1">
          {q.flagged && <Badge tone="amber">Flagged</Badge>}
          {r && !r.graded ? (
            <Badge>Not graded</Badge>
          ) : r?.correct ? (
            <Badge tone="green">
              <CheckCircle2 aria-hidden /> {r.points}/{r.max_points}
            </Badge>
          ) : r ? (
            <Badge tone="red">
              <XCircle aria-hidden /> {r.points}/{r.max_points}
            </Badge>
          ) : null}
        </div>
      </div>
      {q.options.length > 0 && (
        <ul className="mt-2 space-y-1 text-sm">
          {q.options.map((opt, i) => {
            const chosen = r?.your_answer?.selected?.includes(i);
            const right = q.correct?.includes(i);
            return (
              <li key={i} className={cn("rounded px-2 py-1", right && "bg-success/10 text-success", chosen && !right && "bg-danger/10 text-danger")}>
                {right ? "✓ " : chosen ? "✗ " : "  "}
                {opt}
                {chosen && <span className="ml-1 text-xs">(your answer)</span>}
              </li>
            );
          })}
        </ul>
      )}
      {(q.type === "short_answer" || q.type === "practical") && (
        <div className="mt-2 space-y-1 text-sm">
          <p>
            <span className="text-muted-foreground">Your answer: </span>
            <span className="whitespace-pre-wrap">{r?.your_answer?.text || "—"}</span>
          </p>
          {r?.correct_answer && (
            <p>
              <span className="text-muted-foreground">{q.type === "practical" ? "Rubric: " : "Accepted: "}</span>
              {r.correct_answer}
            </p>
          )}
          {r?.feedback && <p className="text-muted-foreground">{r.feedback}</p>}
        </div>
      )}
      {q.explanation && <p className="mt-2 rounded-md bg-muted px-3 py-2 text-sm text-foreground/90">{q.explanation}</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        <Button variant="ghost" size="sm" onClick={onFlag}>
          <Flag /> {q.flagged ? "Unflag" : "Flag as wrong or unclear"}
        </Button>
        {q.type === "practical" && r?.your_answer?.text && (
          <Button variant="outline" size="sm" onClick={askTutor} loading={asking}>
            <SearchCheck /> Get tutor feedback
          </Button>
        )}
      </div>
      {feedback && (
        <div className="mt-3 rounded-lg border border-border p-3">
          <TutorResult m={feedback} />
        </div>
      )}
    </Card>
  );
}

export default function QuizPage() {
  const { quizId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const invalidate = useInvalidateLearning();
  const quiz = useQuery({ queryKey: ["quiz", quizId], queryFn: () => api<Quiz>(`/api/quizzes/${quizId}`) });
  const attemptId = params.get("attempt");
  const attempt = useQuery({
    queryKey: ["quiz", quizId, "attempt", attemptId],
    queryFn: () => api<Attempt>(`/api/quizzes/${quizId}/attempts/${attemptId}`),
    enabled: Boolean(attemptId),
  });
  useDocumentTitle(quiz.data?.title ?? "Quiz");
  const [answers, setAnswers] = useState<Answers>({});
  const [submitting, setSubmitting] = useState(false);
  const [flagging, setFlagging] = useState<Question | null>(null);
  const started = useRef(Date.now());
  const generation = (location.state as { generation?: Quiz["generation"] } | null)?.generation;

  useEffect(() => {
    if (!attemptId) started.current = Date.now();
  }, [attemptId]);

  if (quiz.isLoading) return <Spinner />;
  if (quiz.isError) return <ErrorState error={quiz.error} retry={quiz.refetch} />;
  const qz = quiz.data!;
  const done = answeredCount(qz.questions, answers);

  const submit = async () => {
    setSubmitting(true);
    try {
      const a = await api<Attempt>(`/api/quizzes/${quizId}/attempts`, { body: { answers, duration_seconds: Math.round((Date.now() - started.current) / 1000) } });
      await invalidate();
      setAnswers({});
      setParams({ attempt: a.id });
      toast[a.passed ? "success" : "info"](a.passed ? `Passed with ${Math.round(a.percent)}%` : `${Math.round(a.percent)}% — review the explanations and try again`);
      window.scrollTo({ top: 0 });
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setSubmitting(false);
    }
  };

  const a = attempt.data;
  const results = Object.fromEntries((a?.results ?? []).map((r) => [r.question_id, r]));
  const questions = a ? a.questions : qz.questions;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link to="/app/quizzes" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" aria-hidden /> Quiz centre
      </Link>
      <PageHeader
        title={qz.title}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <SourceLabel source={qz.source} provider={qz.ai_provider} />
            <span className="capitalize">
              {qz.kind} · {qz.difficulty} · {qz.question_count} questions · pass {qz.pass_percent}%
            </span>
          </span>
        }
        actions={
          attemptId ? (
            <Button onClick={() => setParams({})}>
              <RotateCcw /> Retake
            </Button>
          ) : undefined
        }
      />
      {generation && !attemptId && <AINotice notice={generation.notice} flags={generation.flags} />}
      {qz.source === "ai" && <Alert tone="info">AI-generated questions are checked for structure and topic, but may still contain mistakes. Flag anything that looks wrong.</Alert>}

      {attemptId ? (
        attempt.isLoading ? (
          <Spinner />
        ) : attempt.isError ? (
          <ErrorState error={attempt.error} />
        ) : (
          <>
            <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <p className="text-2xl font-semibold tabular-nums">
                  {a!.score}/{a!.max_score} · {Math.round(a!.percent)}%
                </p>
                <p className="text-xs text-muted-foreground">
                  Submitted {timeAgo(a!.submitted_at)} · practical and flagged questions are not scored
                </p>
              </div>
              <Badge tone={a!.passed ? "green" : "amber"} className="text-sm">
                {a!.passed ? "Passed" : "Not passed yet"}
              </Badge>
            </Card>
            <div className="space-y-3">
              {questions.map((q) => (
                <ResultCard key={q.id} q={q} r={results[q.id]} quizId={quizId} onFlag={() => setFlagging(q)} />
              ))}
            </div>
          </>
        )
      ) : (
        <>
          <div className="space-y-4">
            {qz.questions.map((q) => (
              <Card key={q.id} className="space-y-3 p-4">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-medium text-foreground">
                    {q.position + 1}. {q.prompt}
                  </p>
                  {q.flagged && <Badge tone="amber">Flagged · not scored</Badge>}
                </div>
                <QuestionInput q={q} value={answers[q.id]} disabled={submitting} onChange={(v) => setAnswers({ ...answers, [q.id]: v })} />
              </Card>
            ))}
          </div>
          <div className="sticky bottom-4 flex items-center justify-between gap-3 rounded-xl border border-border bg-card/95 p-3 shadow-lg backdrop-blur">
            <span className="text-sm text-muted-foreground">
              {done} of {qz.questions.length} answered
            </span>
            <Button onClick={submit} loading={submitting} disabled={done === 0}>
              Submit answers
            </Button>
          </div>
        </>
      )}

      {!attemptId && qz.attempts && qz.attempts.length > 0 && (
        <Card className="p-4">
          <p className="mb-2 text-sm font-semibold">Previous attempts</p>
          <ul className="space-y-1 text-sm">
            {qz.attempts.map((x) => (
              <li key={x.id} className="flex items-center justify-between">
                <button className="text-accent hover:underline" onClick={() => setParams({ attempt: x.id })}>
                  {timeAgo(x.submitted_at)}
                </button>
                <Badge tone={x.passed ? "green" : "amber"}>{Math.round(x.percent)}%</Badge>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {flagging && <FlagDialog quizId={quizId} q={flagging} onClose={() => (setFlagging(null), void attempt.refetch())} />}
    </div>
  );
}
