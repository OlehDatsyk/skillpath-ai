import { useQuery } from "@tanstack/react-query";
import { BarChart3, Plus, Table2, Trash2 } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorState, Spinner, Stat, Table } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog, DialogContent } from "@/components/ui/overlay";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Field, Input, PageHeader, Progress, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAction, useCatalogSkills, useDocumentTitle } from "@/lib/hooks";
import type { Analytics, StudySession } from "@/lib/types";
import { formatDay, LEVEL_LABELS, minutes, todayISO } from "@/lib/utils";

const AXIS = { fontSize: 11, fill: "var(--muted-foreground)" };
const SERIES = "var(--chart-1)";

function shortDay(iso: string) {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function ChartTooltip({ active, payload, label, format }: { active?: boolean; payload?: { value: number; payload: Record<string, unknown> }[]; label?: string; format: (v: number, row: Record<string, unknown>) => ReactNode }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border bg-card px-3 py-2 text-xs shadow-lg">
      {label && <p className="font-medium text-foreground">{label}</p>}
      <p className="text-foreground/80">{format(payload[0].value, payload[0].payload)}</p>
    </div>
  );
}

/** A chart card with a "show as table" toggle, so values are never colour- or hover-only. */
function ChartCard({ title, description, chart, table, empty }: { title: string; description?: ReactNode; chart: ReactNode; table: ReactNode; empty?: boolean }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-2">
        <div>
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        {!empty && (
          <Button variant="ghost" size="sm" onClick={() => setAsTable(!asTable)} aria-pressed={asTable}>
            {asTable ? <BarChart3 /> : <Table2 />} {asTable ? "Chart" : "Table"}
          </Button>
        )}
      </CardHeader>
      <CardContent>{empty ? <p className="py-8 text-center text-sm text-muted-foreground">No data yet.</p> : asTable ? table : <div className="h-64">{chart}</div>}</CardContent>
    </Card>
  );
}

function LogSessionDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const skills = useCatalogSkills();
  const [mins, setMins] = useState(30);
  const [day, setDay] = useState(todayISO());
  const [skillId, setSkillId] = useState("");
  const [note, setNote] = useState("");
  const log = useAction(() => api("/api/study-sessions", { body: { minutes: mins, studied_on: day, skill_id: skillId || null, note } }), {
    success: "Study session logged",
    onSuccess: () => {
      onOpenChange(false);
      setNote("");
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    log.mutate(undefined);
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Log study time" description="For learning outside a roadmap task. Completing a task logs its time automatically.">
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Minutes" htmlFor="ss-min">
              <Input id="ss-min" type="number" min={1} max={960} value={mins} onChange={(e) => setMins(Number(e.target.value))} />
            </Field>
            <Field label="Date" htmlFor="ss-day">
              <Input id="ss-day" type="date" max={todayISO()} value={day} onChange={(e) => setDay(e.target.value)} />
            </Field>
          </div>
          <Field label="Skill (optional)" htmlFor="ss-skill">
            <Select id="ss-skill" value={skillId} onChange={(e) => setSkillId(e.target.value)}>
              <option value="">General</option>
              {(skills.data ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Note (optional)" htmlFor="ss-note">
            <Input id="ss-note" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
          </Field>
          <div className="flex justify-end">
            <Button type="submit" loading={log.isPending} disabled={!(mins >= 1 && mins <= 960)}>
              Log time
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Sessions() {
  const q = useQuery({ queryKey: ["analytics", "sessions"], queryFn: () => api<StudySession[]>("/api/study-sessions") });
  const [deleting, setDeleting] = useState<StudySession | null>(null);
  const del = useAction((id: string) => api(`/api/study-sessions/${id}`, { method: "DELETE" }), { success: "Session deleted", onSuccess: () => setDeleting(null) });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} />;
  if (!q.data!.length) return <p className="text-sm text-muted-foreground">No study sessions logged yet.</p>;
  return (
    <>
      <Table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Time</th>
            <th>Skill</th>
            <th>Note</th>
            <th>
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {q.data!.slice(0, 30).map((s) => (
            <tr key={s.id}>
              <td className="whitespace-nowrap">{formatDay(s.studied_on)}</td>
              <td className="tabular-nums">{minutes(s.minutes)}</td>
              <td className="text-muted-foreground">{s.skill_name ?? "—"}</td>
              <td className="max-w-64 truncate text-muted-foreground">{s.note || (s.task_id ? "Roadmap task" : "")}</td>
              <td className="text-right">
                <Button variant="ghost" size="sm" aria-label="Delete session" onClick={() => setDeleting(s)}>
                  <Trash2 />
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
      <ConfirmDialog
        open={Boolean(deleting)}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete this study session?"
        description="It is removed from your analytics. A completed task stays completed."
        loading={del.isPending}
        onConfirm={() => deleting && del.mutate(deleting.id)}
      />
    </>
  );
}

export default function AnalyticsPage() {
  useDocumentTitle("Progress");
  const [weeks, setWeeks] = useState(12);
  const [logging, setLogging] = useState(false);
  const q = useQuery({ queryKey: ["analytics", weeks], queryFn: () => api<Analytics>(`/api/analytics?weeks=${weeks}`) });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.refetch} />;
  const a = q.data!;
  const weekly = a.weekly.map((w) => ({ ...w, label: shortDay(w.week_start) }));
  const quiz = a.quiz_scores.map((s, i) => ({ ...s, n: i + 1, label: shortDay(s.submitted_at) }));
  const bySkill = [...a.study_by_skill].sort((x, y) => y.minutes - x.minutes).slice(0, 10);
  const levels = LEVEL_LABELS.map((label) => [label, a.level_distribution[label] ?? 0] as const).filter(([label, n]) => n > 0 || label !== "None");
  const levelTotal = levels.reduce((s, [, n]) => s + n, 0) || 1;
  const nothing = a.totals.study_minutes_all_time === 0 && a.totals.tasks_completed_all_time === 0 && a.totals.quiz_attempts === 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Progress"
        description={a.method}
        actions={
          <>
            <Select className="w-40" aria-label="Time range" value={weeks} onChange={(e) => setWeeks(Number(e.target.value))}>
              <option value={4}>Last 4 weeks</option>
              <option value={12}>Last 12 weeks</option>
              <option value={26}>Last 26 weeks</option>
              <option value={52}>Last 52 weeks</option>
            </Select>
            <Button onClick={() => setLogging(true)}>
              <Plus /> Log study time
            </Button>
          </>
        }
      />
      {nothing && <EmptyState icon={<BarChart3 />} title="No activity yet" description="Complete roadmap tasks, take quizzes or log study time and your progress shows up here." />}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label={`Study time (${weeks} wk)`} value={minutes(a.totals.study_minutes_window)} hint={`${minutes(a.totals.study_minutes_all_time)} all time`} />
        <Stat label={`Tasks completed (${weeks} wk)`} value={a.totals.tasks_completed_window} hint={`${a.totals.tasks_completed_all_time} all time`} />
        <Stat label="Quiz average" value={a.totals.average_quiz_percent === null ? "—" : `${Math.round(a.totals.average_quiz_percent)}%`} hint={`${a.totals.quiz_attempts} attempts`} />
        <Stat
          label="Consistency"
          value={`${a.consistency.current_streak_days} day streak`}
          hint={`Longest ${a.consistency.longest_streak_days} · ${a.consistency.weeks_meeting_goal}/${a.weekly.length} weeks met goal · ${a.consistency.active_days_last_28} active days in 28`}
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <ChartCard
          title="Weekly study time"
          description={`Minutes per week. Dashed line: your goal of ${minutes(a.consistency.weekly_goal_minutes)}.`}
          empty={weekly.every((w) => w.minutes === 0)}
          chart={
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekly} margin={{ top: 8, right: 8, bottom: 0, left: -12 }}>
                <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                <YAxis tick={AXIS} tickLine={false} axisLine={false} allowDecimals={false} />
                <Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v, row) => `${minutes(v)} · ${row.tasks_completed} tasks · ${row.met_goal ? "goal met" : "below goal"}`} />} />
                <ReferenceLine y={a.consistency.weekly_goal_minutes} ifOverflow="extendDomain" stroke="var(--muted-foreground)" strokeDasharray="4 4" />
                <Bar dataKey="minutes" fill={SERIES} radius={[4, 4, 0, 0]} maxBarSize={28} />
              </BarChart>
            </ResponsiveContainer>
          }
          table={
            <Table>
              <thead>
                <tr>
                  <th>Week of</th>
                  <th>Study time</th>
                  <th>Tasks</th>
                  <th>Quizzes</th>
                  <th>Goal met</th>
                </tr>
              </thead>
              <tbody>
                {weekly.map((w) => (
                  <tr key={w.week_start}>
                    <td>{formatDay(w.week_start)}</td>
                    <td className="tabular-nums">{minutes(w.minutes)}</td>
                    <td className="tabular-nums">{w.tasks_completed}</td>
                    <td className="tabular-nums">{w.quiz_attempts}</td>
                    <td>{w.met_goal ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          }
        />
        <ChartCard
          title="Quiz scores"
          description="Each attempt in order (percent)."
          empty={quiz.length === 0}
          chart={
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={quiz} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
                <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                <YAxis domain={[0, 100]} tick={AXIS} tickLine={false} axisLine={false} />
                <Tooltip cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }} content={<ChartTooltip format={(v, row) => `${Math.round(v)}% · ${row.quiz_title} · ${row.passed ? "passed" : "not passed"}`} />} />
                <Line type="monotone" dataKey="percent" stroke={SERIES} strokeWidth={2} dot={{ r: 4, fill: SERIES, stroke: "var(--card)", strokeWidth: 2 }} activeDot={{ r: 6 }} />
              </LineChart>
            </ResponsiveContainer>
          }
          table={
            <Table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Quiz</th>
                  <th>Score</th>
                </tr>
              </thead>
              <tbody>
                {[...quiz].reverse().map((s) => (
                  <tr key={s.n}>
                    <td>{formatDay(s.submitted_at)}</td>
                    <td>{s.quiz_title}</td>
                    <td className="tabular-nums">
                      {Math.round(s.percent)}% {s.passed ? "(passed)" : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          }
        />
        <ChartCard
          title="Study time by skill"
          description="Top 10 skills by logged minutes, all time."
          empty={bySkill.length === 0}
          chart={
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bySkill} layout="vertical" margin={{ top: 0, right: 12, bottom: 0, left: 8 }}>
                <CartesianGrid horizontal={false} stroke="var(--chart-grid)" />
                <XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} />
                <YAxis type="category" dataKey="skill" tick={AXIS} tickLine={false} axisLine={false} width={120} />
                <Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v) => minutes(v)} />} />
                <Bar dataKey="minutes" fill={SERIES} radius={[0, 4, 4, 0]} maxBarSize={18} />
              </BarChart>
            </ResponsiveContainer>
          }
          table={
            <Table>
              <thead>
                <tr>
                  <th>Skill</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                {bySkill.map((s) => (
                  <tr key={s.skill}>
                    <td>{s.skill}</td>
                    <td className="tabular-nums">{minutes(s.minutes)}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          }
        />
        <Card>
          <CardHeader>
            <CardTitle>Roadmap progress</CardTitle>
            <CardDescription>Completed tasks out of open (non-archived) tasks.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {a.roadmaps.length === 0 && <p className="text-sm text-muted-foreground">No roadmaps yet.</p>}
            {a.roadmaps.map((r) => (
              <div key={r.id}>
                <div className="flex justify-between text-sm">
                  <span className="truncate">{r.title}</span>
                  <span className="tabular-nums text-muted-foreground">
                    {r.done}/{r.total} · {r.percent}%
                  </span>
                </div>
                <Progress className="mt-1" value={r.percent / 100} label={`${r.title}: ${r.percent}%`} />
              </div>
            ))}
            <div className="border-t border-border pt-4">
              <p className="mb-2 text-sm font-medium">Skill profile by level (self-assessed)</p>
              {levels.map(([lvl, n]) => (
                <div key={lvl} className="mb-1.5 flex items-center gap-2 text-xs">
                  <span className="w-24 text-muted-foreground">{lvl}</span>
                  <Progress value={n / levelTotal} label={`${lvl}: ${n}`} />
                  <span className="w-6 text-right tabular-nums">{n}</span>
                </div>
              ))}
              {a.totals.skills_improved_window > 0 && <p className="mt-2 text-xs text-muted-foreground">{a.totals.skills_improved_window} skill(s) improved in this period.</p>}
            </div>
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Study sessions</CardTitle>
        </CardHeader>
        <CardContent>
          <Sessions />
        </CardContent>
      </Card>
      <LogSessionDialog open={logging} onOpenChange={setLogging} />
    </div>
  );
}
