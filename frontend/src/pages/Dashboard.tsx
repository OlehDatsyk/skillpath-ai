import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CalendarClock, CheckCircle2, Circle, Flame, Map, Plus } from "lucide-react";
import { Link } from "react-router";
import { ErrorState, GapStatusBadge, NoGuaranteeNote, Spinner, Stat, TaskKindBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, PageHeader, Progress } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useDocumentTitle } from "@/lib/hooks";
import type { DashboardData } from "@/lib/types";
import { formatDay, minutes, timeAgo } from "@/lib/utils";

export default function Dashboard() {
  useDocumentTitle("Dashboard");
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api<DashboardData>("/api/dashboard") });
  const complete = useAction(
    ({ roadmapId, taskId }: { roadmapId: string; taskId: string }) => api(`/api/roadmaps/${roadmapId}/tasks/${taskId}/status`, { body: { status: "done" } }),
    { success: "Task completed — study time logged" },
  );

  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.refetch} />;
  const d = q.data!;
  const weekPct = d.this_week.goal_minutes ? d.this_week.minutes / d.this_week.goal_minutes : 0;
  const firstName = (user?.full_name || "").split(" ")[0];

  return (
    <div className="space-y-6">
      <PageHeader
        title={firstName ? `Welcome back, ${firstName}` : "Your dashboard"}
        description={d.target_role ? <>Working towards <Link className="font-medium text-accent hover:underline" to={`/app/careers/${d.target_role.id}`}>{d.target_role.title}</Link></> : "Choose a target role to see your skill gap and build a roadmap."}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link to="/app/skills">Update skills</Link>
            </Button>
            <Button asChild>
              <Link to="/app/roadmaps?new=1">
                <Plus /> New roadmap
              </Link>
            </Button>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label="Core readiness"
          value={d.gap ? `${Math.round(d.gap.readiness_percent)}%` : "—"}
          hint={d.gap ? `${Math.round(d.gap.evidence_backed_percent)}% backed by your evidence` : "No target role yet"}
        />
        <Stat label="This week" value={minutes(d.this_week.minutes)} hint={`Goal ${minutes(d.this_week.goal_minutes)} · week of ${formatDay(d.this_week.week_start)}`} />
        <Stat
          label="Study streak"
          value={
            <span className="inline-flex items-center gap-1">
              <Flame className="size-5 text-warning" aria-hidden /> {d.streak_days} {d.streak_days === 1 ? "day" : "days"}
            </span>
          }
          hint="Days in a row with logged activity"
        />
        <Stat label="Skills in profile" value={d.skill_count} hint="Self-assessed" />
      </div>
      <Progress value={weekPct} label="Weekly study goal" tone={weekPct >= 1 ? "indigo" : "amber"} />

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Next up</CardTitle>
            <CardDescription>In-progress first, then by due date across your active roadmaps.</CardDescription>
          </CardHeader>
          <CardContent>
            {d.next_tasks.length === 0 ? (
              <EmptyState
                icon={<Map />}
                title={d.roadmaps.length ? "Nothing scheduled right now" : "No roadmap yet"}
                description={d.roadmaps.length ? "Your active roadmaps have no open tasks, or they are paused." : "Generate a roadmap from your skill gap to get weekly tasks."}
                action={
                  <Button asChild>
                    <Link to={d.roadmaps.length ? "/app/roadmaps" : "/app/roadmaps?new=1"}>{d.roadmaps.length ? "Open roadmaps" : "Create a roadmap"}</Link>
                  </Button>
                }
              />
            ) : (
              <ul className="divide-y divide-border">
                {d.next_tasks.map((t) => (
                  <li key={t.id} className="flex items-start gap-3 py-3">
                    <button
                      className="mt-0.5 text-muted-foreground hover:text-success disabled:opacity-50"
                      onClick={() => complete.mutate({ roadmapId: t.roadmap_id, taskId: t.id })}
                      disabled={complete.isPending}
                      aria-label={`Mark "${t.title}" as done`}
                      title="Mark as done (logs the estimated time)"
                    >
                      {t.status === "done" ? <CheckCircle2 className="size-5" /> : <Circle className="size-5" />}
                    </button>
                    <div className="min-w-0 flex-1">
                      <Link to={`/app/roadmaps/${t.roadmap_id}`} className="text-sm font-medium text-foreground hover:underline">
                        {t.title}
                      </Link>
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        <TaskKindBadge kind={t.kind} />
                        {t.status === "in_progress" && <Badge tone="indigo">In progress</Badge>}
                        <span>{minutes(t.estimated_minutes)}</span>
                        {t.due_date && (
                          <span className={t.overdue ? "font-medium text-danger" : undefined}>
                            <CalendarClock className="mr-0.5 inline size-3" aria-hidden />
                            {t.overdue ? "Overdue · " : "Due "}
                            {formatDay(t.due_date)}
                          </span>
                        )}
                        {t.roadmap_title && <span className="truncate">· {t.roadmap_title}</span>}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Top priorities</CardTitle>
            <CardDescription>From your gap analysis{d.gap ? ` for ${d.gap.role.title}` : ""}.</CardDescription>
          </CardHeader>
          <CardContent>
            {!d.gap ? (
              <EmptyState
                title="No target role"
                description="Pick a role in the career explorer to see what to learn first."
                action={
                  <Button asChild variant="outline">
                    <Link to="/app/careers">Explore careers</Link>
                  </Button>
                }
              />
            ) : d.gap.top_priorities.length === 0 ? (
              <p className="text-sm text-muted-foreground">Your profile meets every core requirement with evidence. Consider optional skills or a new goal.</p>
            ) : (
              <ul className="space-y-3">
                {d.gap.top_priorities.map((p) => (
                  <li key={p.skill_id} className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">{p.skill_name}</p>
                      <p className="text-xs text-muted-foreground">
                        {p.current_label} → {p.required_label} · ~{p.estimated_hours} h
                      </p>
                    </div>
                    <GapStatusBadge status={p.status} />
                  </li>
                ))}
              </ul>
            )}
            {d.gap && (
              <Button variant="link" className="mt-3 px-0" asChild>
                <Link to="/app/gap">
                  Full gap analysis <ArrowRight />
                </Link>
              </Button>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Active roadmaps</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {d.roadmaps.length === 0 && <p className="text-sm text-muted-foreground">No active roadmaps.</p>}
            {d.roadmaps.map((r) => (
              <Link key={r.id} to={`/app/roadmaps/${r.id}`} className="block rounded-lg border border-border p-3 hover:bg-muted">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-medium text-foreground">{r.title}</span>
                  {r.status === "paused" ? <Badge tone="amber">Paused</Badge> : <span className="text-xs tabular-nums text-muted-foreground">{r.completion_percent}%</span>}
                </div>
                <Progress className="mt-2" value={r.completion_percent / 100} label={`${r.title} progress`} />
                <p className="mt-1 text-xs text-muted-foreground">
                  {r.done_count}/{r.task_count} tasks · target {formatDay(r.target_date)}
                </p>
              </Link>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Recent quizzes</CardTitle>
          </CardHeader>
          <CardContent>
            {d.recent_quizzes.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No quiz attempts yet.{" "}
                <Link className="text-accent hover:underline" to="/app/quizzes">
                  Take a quiz
                </Link>
              </p>
            ) : (
              <ul className="divide-y divide-border">
                {d.recent_quizzes.map((a) => (
                  <li key={a.attempt_id} className="flex items-center justify-between gap-2 py-2">
                    <Link to={`/app/quizzes/${a.quiz_id}?attempt=${a.attempt_id}`} className="truncate text-sm text-foreground hover:underline">
                      {a.title}
                    </Link>
                    <span className="flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
                      {timeAgo(a.submitted_at)}
                      <Badge tone={a.passed ? "green" : "amber"}>{Math.round(a.percent)}%</Badge>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
      <NoGuaranteeNote />
    </div>
  );
}
