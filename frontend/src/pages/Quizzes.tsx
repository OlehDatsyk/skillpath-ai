import { useQuery } from "@tanstack/react-query";
import { ClipboardCheck, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { ErrorState, SourceLabel, Spinner, Table } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog, DialogContent, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Card, EmptyState, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAction, useCatalogSkills, useDocumentTitle, useMeta } from "@/lib/hooks";
import type { AttemptSummary, QuestionType, Quiz, QuizSummary } from "@/lib/types";
import { timeAgo } from "@/lib/utils";

interface DraftQuestion {
  type: QuestionType;
  prompt: string;
  options: string;
  correct: string;
  accepted: string;
  rubric: string;
  explanation: string;
}

const EMPTY: DraftQuestion = { type: "single_choice", prompt: "", options: "", correct: "1", accepted: "", rubric: "", explanation: "" };
const splitLines = (s: string) =>
  s
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean);

/** Convert the builder's text fields into the API's question shape (pure helper, unit-tested). */
export function toQuestion(d: DraftQuestion) {
  const correct = d.correct
    .split(",")
    .map((x) => Number(x.trim()) - 1)
    .filter((n) => Number.isInteger(n) && n >= 0);
  return {
    type: d.type,
    prompt: d.prompt.trim(),
    options: d.type === "single_choice" || d.type === "multiple_choice" ? splitLines(d.options) : [],
    correct: d.type === "single_choice" || d.type === "multiple_choice" ? correct : [],
    accepted_answers: d.type === "short_answer" ? splitLines(d.accepted) : [],
    rubric: d.type === "practical" ? splitLines(d.rubric) : [],
    explanation: d.explanation.trim(),
  };
}

function CreateQuizDialog({ open, onOpenChange, initialSkill }: { open: boolean; onOpenChange: (o: boolean) => void; initialSkill?: string | null }) {
  const navigate = useNavigate();
  const skills = useCatalogSkills();
  const meta = useMeta();
  const [source, setSource] = useState<"bank" | "ai" | "user">("bank");
  const [skillId, setSkillId] = useState(initialSkill ?? "");
  const [topic, setTopic] = useState("");
  const [count, setCount] = useState(5);
  const [difficulty, setDifficulty] = useState<"beginner" | "intermediate" | "advanced">("beginner");
  const [kind, setKind] = useState<"quiz" | "checkpoint">("quiz");
  const [passPercent, setPassPercent] = useState(70);
  const [questions, setQuestions] = useState<DraftQuestion[]>([{ ...EMPTY }]);
  const create = useAction(
    () =>
      api<Quiz>("/api/quizzes", {
        body: {
          skill_id: skillId,
          topic,
          count,
          difficulty,
          kind,
          source,
          pass_percent: passPercent,
          questions: source === "user" ? questions.map(toQuestion) : [],
        },
      }),
    {
      success: (q) => `Quiz ready: ${q.question_count} questions`,
      onSuccess: (q) => {
        onOpenChange(false);
        navigate(`/app/quizzes/${q.id}`, { state: { generation: q.generation } });
      },
    },
  );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate(undefined);
  };
  const setQ = (i: number, patch: Partial<DraftQuestion>) => setQuestions(questions.map((q, j) => (j === i ? { ...q, ...patch } : q)));
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl" title="New quiz" description="Questions are always tied to the skill you choose. AI-generated questions are validated before you see them.">
        <form onSubmit={submit} className="space-y-4">
          <Tabs value={source} onValueChange={(v) => setSource(v as typeof source)}>
            <TabsList>
              <TabsTrigger value="bank">Question bank</TabsTrigger>
              <TabsTrigger value="ai">AI-generated</TabsTrigger>
              <TabsTrigger value="user">Write my own</TabsTrigger>
            </TabsList>
            <TabsContent value="ai">
              <p className="text-xs text-muted-foreground">
                {meta.data?.ai.configured
                  ? `Uses ${meta.data.ai.provider}; counts toward your daily AI limit. If generation or validation fails you get bank questions instead, clearly labelled.`
                  : "AI is not configured on this server, so you will get questions from the built-in bank, labelled as such."}
              </p>
            </TabsContent>
          </Tabs>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Skill" htmlFor="qz-skill">
              <Select id="qz-skill" value={skillId} onChange={(e) => setSkillId(e.target.value)}>
                <option value="">Choose a skill…</option>
                {(skills.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Topic (optional)" htmlFor="qz-topic">
              <Input id="qz-topic" value={topic} maxLength={200} onChange={(e) => setTopic(e.target.value)} />
            </Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-4">
            {source !== "user" && (
              <Field label="Questions" htmlFor="qz-count">
                <Input id="qz-count" type="number" min={1} max={15} value={count} onChange={(e) => setCount(Number(e.target.value))} />
              </Field>
            )}
            <Field label="Difficulty" htmlFor="qz-diff">
              <Select id="qz-diff" value={difficulty} onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </Select>
            </Field>
            <Field label="Type" htmlFor="qz-kind">
              <Select id="qz-kind" value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
                <option value="quiz">Practice quiz</option>
                <option value="checkpoint">Checkpoint</option>
              </Select>
            </Field>
            <Field label="Pass mark %" htmlFor="qz-pass">
              <Input id="qz-pass" type="number" min={1} max={100} value={passPercent} onChange={(e) => setPassPercent(Number(e.target.value))} />
            </Field>
          </div>
          {source === "user" && (
            <div className="space-y-3">
              {questions.map((q, i) => (
                <Card key={i} className="space-y-3 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">Question {i + 1}</span>
                    <div className="flex items-center gap-2">
                      <Select aria-label={`Type of question ${i + 1}`} className="w-44" value={q.type} onChange={(e) => setQ(i, { type: e.target.value as QuestionType })}>
                        <option value="single_choice">Single choice</option>
                        <option value="multiple_choice">Multiple choice</option>
                        <option value="short_answer">Short answer</option>
                        <option value="practical">Practical task</option>
                      </Select>
                      <Button variant="ghost" size="icon" disabled={questions.length === 1} aria-label={`Remove question ${i + 1}`} onClick={() => setQuestions(questions.filter((_, j) => j !== i))}>
                        <Trash2 />
                      </Button>
                    </div>
                  </div>
                  <Textarea aria-label={`Prompt for question ${i + 1}`} placeholder="Question prompt" value={q.prompt} onChange={(e) => setQ(i, { prompt: e.target.value })} />
                  {(q.type === "single_choice" || q.type === "multiple_choice") && (
                    <div className="grid gap-2 sm:grid-cols-3">
                      <Textarea className="sm:col-span-2" aria-label="Options, one per line" placeholder="Options, one per line" value={q.options} onChange={(e) => setQ(i, { options: e.target.value })} />
                      <Input aria-label="Correct option numbers" placeholder="Correct: 1 or 1,3" value={q.correct} onChange={(e) => setQ(i, { correct: e.target.value })} />
                    </div>
                  )}
                  {q.type === "short_answer" && (
                    <Textarea aria-label="Accepted answers, one per line" placeholder="Accepted answers, one per line" value={q.accepted} onChange={(e) => setQ(i, { accepted: e.target.value })} />
                  )}
                  {q.type === "practical" && (
                    <Textarea aria-label="Rubric, one point per line" placeholder="Rubric: what a good answer includes, one per line" value={q.rubric} onChange={(e) => setQ(i, { rubric: e.target.value })} />
                  )}
                  <Input aria-label="Explanation" placeholder="Explanation shown after answering (at least 10 characters)" value={q.explanation} onChange={(e) => setQ(i, { explanation: e.target.value })} />
                </Card>
              ))}
              <Button variant="outline" size="sm" disabled={questions.length >= 15} onClick={() => setQuestions([...questions, { ...EMPTY }])}>
                <Plus /> Add question
              </Button>
            </div>
          )}
          <div className="flex justify-end">
            <Button type="submit" loading={create.isPending} disabled={!skillId}>
              Create quiz
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function Quizzes() {
  useDocumentTitle("Quiz centre");
  const [params, setParams] = useSearchParams();
  const creating = params.get("new") === "1";
  const quizzes = useQuery({ queryKey: ["quizzes"], queryFn: () => api<QuizSummary[]>("/api/quizzes") });
  const attempts = useQuery({ queryKey: ["attempts"], queryFn: () => api<AttemptSummary[]>("/api/quizzes/attempts") });
  const [deleting, setDeleting] = useState<QuizSummary | null>(null);
  const del = useAction((id: string) => api(`/api/quizzes/${id}`, { method: "DELETE" }), { success: "Quiz deleted", onSuccess: () => setDeleting(null) });
  const open = (o: boolean) => setParams(o ? { new: "1", ...(params.get("skill") ? { skill: params.get("skill")! } : {}) } : {});

  return (
    <div>
      <PageHeader
        title="Quiz centre"
        description="Practise with multiple-choice, short-answer and practical questions. Every answer comes with an explanation."
        actions={
          <Button onClick={() => open(true)}>
            <Plus /> New quiz
          </Button>
        }
      />
      <Tabs defaultValue="quizzes">
        <TabsList>
          <TabsTrigger value="quizzes">Quizzes</TabsTrigger>
          <TabsTrigger value="history">Score history</TabsTrigger>
        </TabsList>
        <TabsContent value="quizzes">
          {quizzes.isLoading ? (
            <Spinner />
          ) : quizzes.isError ? (
            <ErrorState error={quizzes.error} retry={quizzes.refetch} />
          ) : !quizzes.data!.length ? (
            <EmptyState icon={<ClipboardCheck />} title="No quizzes yet" description="Create one for any skill. The built-in bank covers every catalogue skill." action={<Button onClick={() => open(true)}>Create a quiz</Button>} />
          ) : (
            <Card>
              <Table>
                <thead>
                  <tr>
                    <th>Quiz</th>
                    <th>Source</th>
                    <th>Questions</th>
                    <th>Attempts</th>
                    <th>Best</th>
                    <th>
                      <span className="sr-only">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {quizzes.data!.map((q) => (
                    <tr key={q.id}>
                      <td>
                        <Link to={`/app/quizzes/${q.id}`} className="font-medium text-foreground hover:underline">
                          {q.title}
                        </Link>
                        <span className="block text-xs capitalize text-muted-foreground">
                          {q.kind} · {q.difficulty} · pass {q.pass_percent}%
                        </span>
                      </td>
                      <td>
                        <SourceLabel source={q.source} provider={q.ai_provider} />
                      </td>
                      <td className="tabular-nums">{q.question_count}</td>
                      <td className="tabular-nums">{q.attempt_count}</td>
                      <td>{q.best_percent === null ? "—" : <Badge tone={q.best_percent >= q.pass_percent ? "green" : "amber"}>{Math.round(q.best_percent)}%</Badge>}</td>
                      <td className="whitespace-nowrap text-right">
                        <Button size="sm" variant="outline" asChild>
                          <Link to={`/app/quizzes/${q.id}`}>{q.attempt_count ? "Retake" : "Start"}</Link>
                        </Button>
                        <Button size="sm" variant="ghost" aria-label={`Delete ${q.title}`} onClick={() => setDeleting(q)}>
                          <Trash2 />
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </Card>
          )}
        </TabsContent>
        <TabsContent value="history">
          {attempts.isLoading ? (
            <Spinner />
          ) : attempts.isError ? (
            <ErrorState error={attempts.error} />
          ) : !attempts.data!.length ? (
            <EmptyState title="No attempts yet" />
          ) : (
            <Card>
              <Table>
                <thead>
                  <tr>
                    <th>When</th>
                    <th>Quiz</th>
                    <th>Skill</th>
                    <th>Score</th>
                    <th>Result</th>
                  </tr>
                </thead>
                <tbody>
                  {attempts.data!.map((a) => (
                    <tr key={a.id}>
                      <td className="whitespace-nowrap text-muted-foreground">{timeAgo(a.submitted_at)}</td>
                      <td>
                        <Link className="hover:underline" to={`/app/quizzes/${a.quiz_id}?attempt=${a.id}`}>
                          {a.quiz_title}
                        </Link>
                      </td>
                      <td className="text-muted-foreground">{a.skill_name ?? "—"}</td>
                      <td className="tabular-nums">
                        {a.score}/{a.max_score} ({Math.round(a.percent)}%)
                      </td>
                      <td>
                        <Badge tone={a.passed ? "green" : "amber"}>{a.passed ? "Passed" : "Not yet"}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </Card>
          )}
        </TabsContent>
      </Tabs>
      {creating && <CreateQuizDialog open={creating} onOpenChange={open} initialSkill={params.get("skill")} />}
      <ConfirmDialog
        open={Boolean(deleting)}
        onOpenChange={(o) => !o && setDeleting(null)}
        title={`Delete ${deleting?.title ?? "quiz"}?`}
        description="The quiz and its attempts are deleted. Passed attempts no longer count as evidence in the gap analysis."
        loading={del.isPending}
        onConfirm={() => deleting && del.mutate(deleting.id)}
      />
    </div>
  );
}
