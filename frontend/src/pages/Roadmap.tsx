import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  CalendarClock,
  CheckCircle2,
  Circle,
  CircleDot,
  MoreHorizontal,
  Pause,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Timer,
  Trash2,
} from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Link, useParams } from "react-router";
import { toast } from "sonner";
import { ErrorState, NoGuaranteeNote, SourceLabel, Spinner, Stat, Table, TASK_KIND_LABEL, TaskKindBadge, TaskStatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/overlay";
import { Alert, Badge, Card, EmptyState, Field, Input, PageHeader, Progress, Select, Textarea } from "@/components/ui/primitives";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useCatalogSkills, useDocumentTitle, useInvalidateLearning, useMeta } from "@/lib/hooks";
import type { Phase, Roadmap, RoadmapEvent, Task, TaskKind, TaskStatus } from "@/lib/types";
import { cn, formatDay, minutes, timeAgo } from "@/lib/utils";

/** Mutations on a roadmap all return the fresh roadmap; write it straight into the cache. */
function useRoadmapAction<T>(roadmapId: string, fn: (vars: T) => Promise<Roadmap>, success?: string | ((r: Roadmap) => string)) {
  const qc = useQueryClient();
  const invalidate = useInvalidateLearning();
  const [pending, setPending] = useState(false);
  const run = async (vars: T): Promise<Roadmap | null> => {
    setPending(true);
    try {
      const r = await fn(vars);
      qc.setQueryData(["roadmap", roadmapId], r);
      void invalidate();
      if (success) toast.success(typeof success === "function" ? success(r) : success);
      return r;
    } catch (e) {
      toast.error(errorMessage(e));
      return null;
    } finally {
      setPending(false);
    }
  };
  return { run, pending };
}

/** Move one item up or down in a list (pure helper, unit-tested). */
export function move<T>(list: T[], index: number, delta: -1 | 1): T[] {
  const target = index + delta;
  if (target < 0 || target >= list.length) return list;
  const out = [...list];
  [out[index], out[target]] = [out[target], out[index]];
  return out;
}

const KINDS: TaskKind[] = ["topic", "exercise", "mini_project", "revision", "checkpoint"];

function TaskDialog({ roadmap, phase, task, onClose }: { roadmap: Roadmap; phase: Phase; task?: Task; onClose: () => void }) {
  const skills = useCatalogSkills();
  const [title, setTitle] = useState(task?.title ?? "");
  const [description, setDescription] = useState(task?.description ?? "");
  const [kind, setKind] = useState<TaskKind>(task?.kind ?? "topic");
  const [mins, setMins] = useState(task?.estimated_minutes ?? 60);
  const [skillId, setSkillId] = useState(task?.skill_id ?? "");
  const [phaseId, setPhaseId] = useState(phase.id);
  const action = useRoadmapAction(roadmap.id, () =>
    task
      ? api<Roadmap>(`/api/roadmaps/${roadmap.id}/tasks/${task.id}`, {
          method: "PATCH",
          body: { title, description, kind, estimated_minutes: mins, skill_id: skillId || null, clear_skill: !skillId, phase_id: phaseId !== task.phase_id ? phaseId : null },
        })
      : api<Roadmap>(`/api/roadmaps/${roadmap.id}/tasks`, { body: { phase_id: phaseId, title, description, kind, estimated_minutes: mins, skill_id: skillId || null } }),
    task ? "Task updated" : "Task added",
  );
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await action.run(undefined)) onClose();
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={task ? "Edit task" : `Add a task to “${phase.title}”`} description={task ? "Edited tasks are kept when you regenerate this phase (unless you choose to replace edited tasks)." : undefined}>
        <form onSubmit={submit} className="space-y-4">
          <Field label="Title" htmlFor="task-title">
            <Input id="task-title" value={title} maxLength={240} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="Description" htmlFor="task-desc">
            <Textarea id="task-desc" value={description} maxLength={4000} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Type" htmlFor="task-kind">
              <Select id="task-kind" value={kind} onChange={(e) => setKind(e.target.value as TaskKind)}>
                {KINDS.map((k) => (
                  <option key={k} value={k}>
                    {TASK_KIND_LABEL[k]}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Estimated minutes" htmlFor="task-mins">
              <Input id="task-mins" type="number" min={5} max={1200} step={5} value={mins} onChange={(e) => setMins(Number(e.target.value))} />
            </Field>
            <Field label="Phase" htmlFor="task-phase">
              <Select id="task-phase" value={phaseId} onChange={(e) => setPhaseId(e.target.value)}>
                {roadmap.phases.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <Field label="Skill (optional)" htmlFor="task-skill">
            <Select id="task-skill" value={skillId} onChange={(e) => setSkillId(e.target.value)}>
              <option value="">No specific skill</option>
              {(skills.data ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </Field>
          <div className="flex justify-end">
            <Button type="submit" loading={action.pending} disabled={!title.trim() || !(mins >= 5 && mins <= 1200)}>
              {task ? "Save task" : "Add task"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function CompleteDialog({ roadmap, task, onClose }: { roadmap: Roadmap; task: Task; onClose: () => void }) {
  const [actual, setActual] = useState(task.estimated_minutes);
  const [log, setLog] = useState(true);
  const [note, setNote] = useState("");
  const action = useRoadmapAction(
    roadmap.id,
    () => api<Roadmap>(`/api/roadmaps/${roadmap.id}/tasks/${task.id}/status`, { body: { status: "done", actual_minutes: actual, log_study_time: log, note } }),
    "Task completed",
  );
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`Complete “${task.title}”`} description="Record how long it really took; analytics use your actual time.">
        <form
          className="space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            if (await action.run(undefined)) onClose();
          }}
        >
          <Field label="Minutes spent" htmlFor="actual">
            <Input id="actual" type="number" min={1} max={1200} value={actual} onChange={(e) => setActual(Number(e.target.value))} />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={log} onChange={(e) => setLog(e.target.checked)} /> Log this time as a study session
          </label>
          <Field label="Note (optional)" htmlFor="note">
            <Input id="note" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
          </Field>
          <div className="flex justify-end">
            <Button type="submit" loading={action.pending} disabled={!(actual >= 1 && actual <= 1200)}>
              Mark as done
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function TaskRow({
  roadmap,
  task,
  index,
  count,
  onEdit,
  onComplete,
  onStatus,
  onMove,
  onArchive,
  readOnly,
}: {
  roadmap: Roadmap;
  task: Task;
  index: number;
  count: number;
  onEdit: () => void;
  onComplete: () => void;
  onStatus: (s: TaskStatus) => void;
  onMove: (delta: -1 | 1) => void;
  onArchive: () => void;
  readOnly: boolean;
}) {
  const overdue = task.due_date && task.status !== "done" && task.status !== "skipped" && task.due_date < new Date().toISOString().slice(0, 10);
  const Icon = task.status === "done" ? CheckCircle2 : task.status === "in_progress" ? CircleDot : Circle;
  return (
    <li className={cn("flex items-start gap-3 px-4 py-3", task.status === "done" && "bg-success/5", task.status === "skipped" && "opacity-70")}>
      <button
        className={cn("mt-0.5 shrink-0", task.status === "done" ? "text-success" : "text-muted-foreground hover:text-success", readOnly && "pointer-events-none")}
        onClick={() => (task.status === "done" ? onStatus("todo") : onStatus("done"))}
        disabled={readOnly}
        aria-label={task.status === "done" ? `Mark "${task.title}" as not done` : `Mark "${task.title}" as done`}
        title={task.status === "done" ? "Mark as not done" : "Mark as done (logs the estimated time)"}
      >
        <Icon className="size-5" />
      </button>
      <div className="min-w-0 flex-1">
        <p className={cn("text-sm font-medium text-foreground", task.status === "done" && "line-through decoration-muted-foreground/50")}>{task.title}</p>
        {task.description && <p className="mt-0.5 whitespace-pre-line text-xs text-muted-foreground">{task.description}</p>}
        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <TaskKindBadge kind={task.kind} />
          {task.status !== "todo" && task.status !== "done" && <TaskStatusBadge status={task.status} />}
          <span>
            <Timer className="mr-0.5 inline size-3" aria-hidden />
            {minutes(task.estimated_minutes)}
            {task.actual_minutes ? ` (took ${minutes(task.actual_minutes)})` : ""}
          </span>
          <span>Week {task.week}</span>
          {task.due_date && (
            <span className={overdue ? "font-medium text-danger" : undefined}>
              <CalendarClock className="mr-0.5 inline size-3" aria-hidden />
              {overdue ? "Overdue · " : "Due "}
              {formatDay(task.due_date)}
            </span>
          )}
          {task.skill_name && <span>· {task.skill_name}</span>}
          {task.edited_by_user && <Badge>Edited</Badge>}
          {task.origin === "user" && <Badge>Added by you</Badge>}
          {task.origin === "ai" && <Badge tone="amber">AI-drafted</Badge>}
        </div>
      </div>
      {!readOnly && (
        <div className="flex shrink-0 items-center">
          <Button variant="ghost" size="icon" className="hidden sm:inline-flex" disabled={index === 0} onClick={() => onMove(-1)} aria-label={`Move "${task.title}" up`}>
            <ArrowUp />
          </Button>
          <Button variant="ghost" size="icon" className="hidden sm:inline-flex" disabled={index === count - 1} onClick={() => onMove(1)} aria-label={`Move "${task.title}" down`}>
            <ArrowDown />
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" aria-label={`More actions for "${task.title}"`}>
                <MoreHorizontal />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuLabel>Status</DropdownMenuLabel>
              <DropdownMenuItem onSelect={() => onStatus("todo")} disabled={task.status === "todo"}>
                <Circle /> To do
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={() => onStatus("in_progress")} disabled={task.status === "in_progress"}>
                <CircleDot /> In progress
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={onComplete} disabled={task.status === "done"}>
                <CheckCircle2 /> Done (record time)…
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={() => onStatus("skipped")} disabled={task.status === "skipped"}>
                Skip
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => onMove(-1)} disabled={index === 0}>
                <ArrowUp /> Move up
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={() => onMove(1)} disabled={index === count - 1}>
                <ArrowDown /> Move down
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={onEdit}>
                <Pencil /> Edit…
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={onArchive}>
                <Archive /> Remove (archive)
              </DropdownMenuItem>
              {roadmap.status === "paused" && <DropdownMenuLabel className="max-w-56">Roadmap is paused: due dates resume when you resume it.</DropdownMenuLabel>}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      )}
    </li>
  );
}

function PhaseCard({ roadmap, phase, readOnly }: { roadmap: Roadmap; phase: Phase; readOnly: boolean }) {
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [adding, setAdding] = useState(false);
  const [completing, setCompleting] = useState<Task | null>(null);
  const [archiving, setArchiving] = useState<Task | null>(null);
  const [editingPhase, setEditingPhase] = useState(false);
  const [title, setTitle] = useState(phase.title);
  const [description, setDescription] = useState(phase.description);
  const base = `/api/roadmaps/${roadmap.id}`;
  const status = useRoadmapAction(roadmap.id, ({ task, s }: { task: Task; s: TaskStatus }) => api<Roadmap>(`${base}/tasks/${task.id}/status`, { body: { status: s } }));
  const reorder = useRoadmapAction(roadmap.id, (ids: string[]) => api<Roadmap>(`${base}/phases/${phase.id}/order`, { method: "PUT", body: { task_ids: ids } }));
  const archive = useRoadmapAction(
    roadmap.id,
    (t: Task) => api<Roadmap>(`${base}/tasks/${t.id}${t.status === "done" ? "?confirm_completed=true" : ""}`, { method: "DELETE" }),
    "Task archived. Restore it from the Archived tab.",
  );
  const savePhase = useRoadmapAction(roadmap.id, () => api<Roadmap>(`${base}/phases/${phase.id}`, { method: "PATCH", body: { title, description } }), "Phase updated");
  const pct = phase.task_count ? phase.done_count / phase.task_count : 0;

  return (
    <Card>
      <div className="flex flex-col gap-3 border-b border-border p-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h3 className="text-base font-semibold text-foreground">{phase.title}</h3>
          {phase.description && <p className="mt-1 text-sm text-muted-foreground">{phase.description}</p>}
          <p className="mt-1 text-xs text-muted-foreground">
            {phase.done_count}/{phase.task_count} done · {minutes(phase.remaining_minutes)} remaining
            {phase.skill_names.length > 0 && ` · ${phase.skill_names.filter(Boolean).join(", ")}`}
          </p>
        </div>
        {!readOnly && (
          <div className="flex shrink-0 gap-2">
            <Button size="sm" variant="outline" onClick={() => setEditingPhase(true)}>
              <Pencil /> Rename
            </Button>
            <Button size="sm" variant="outline" onClick={() => setAdding(true)}>
              <Plus /> Task
            </Button>
          </div>
        )}
      </div>
      <Progress value={pct} tone={pct >= 1 ? "green" : "indigo"} label={`${phase.title} progress`} className="h-1 rounded-none" />
      {phase.tasks.length === 0 ? (
        <p className="p-4 text-sm text-muted-foreground">No open tasks in this phase.</p>
      ) : (
        <ul className="divide-y divide-border">
          {phase.tasks.map((t, i) => (
            <TaskRow
              key={t.id}
              roadmap={roadmap}
              task={t}
              index={i}
              count={phase.tasks.length}
              readOnly={readOnly}
              onEdit={() => setEditingTask(t)}
              onComplete={() => setCompleting(t)}
              onStatus={(s) => void status.run({ task: t, s })}
              onMove={(delta) => {
                const ids = move(
                  phase.tasks.map((x) => x.id),
                  i,
                  delta,
                );
                void reorder.run(ids);
              }}
              onArchive={() => (t.status === "done" ? setArchiving(t) : void archive.run(t))}
            />
          ))}
        </ul>
      )}
      {(adding || editingTask) && <TaskDialog roadmap={roadmap} phase={phase} task={editingTask ?? undefined} onClose={() => (setAdding(false), setEditingTask(null))} />}
      {completing && <CompleteDialog roadmap={roadmap} task={completing} onClose={() => setCompleting(null)} />}
      <ConfirmDialog
        open={Boolean(archiving)}
        onOpenChange={(o) => !o && setArchiving(null)}
        title="Archive a completed task?"
        description="It moves to the Archived tab (restorable). Your logged study time is kept either way."
        confirmLabel="Archive"
        loading={archive.pending}
        onConfirm={async () => {
          if (archiving && (await archive.run(archiving))) setArchiving(null);
        }}
      />
      <Dialog open={editingPhase} onOpenChange={setEditingPhase}>
        <DialogContent title="Edit phase">
          <form
            className="space-y-4"
            onSubmit={async (e) => {
              e.preventDefault();
              if (await savePhase.run(undefined)) setEditingPhase(false);
            }}
          >
            <Field label="Title" htmlFor="phase-title">
              <Input id="phase-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
            </Field>
            <Field label="Description" htmlFor="phase-desc">
              <Textarea id="phase-desc" value={description} maxLength={2000} onChange={(e) => setDescription(e.target.value)} />
            </Field>
            <div className="flex justify-end">
              <Button type="submit" loading={savePhase.pending} disabled={!title.trim()}>
                Save
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

function RegenerateDialog({ roadmap, onClose }: { roadmap: Roadmap; onClose: () => void }) {
  const meta = useMeta();
  const [selected, setSelected] = useState<string[]>([]);
  const [all, setAll] = useState(false);
  const [replaceEdited, setReplaceEdited] = useState(false);
  const [optional, setOptional] = useState(true);
  const [useAi, setUseAi] = useState(false);
  const aiReady = Boolean(meta.data?.ai.configured);
  const action = useRoadmapAction(
    roadmap.id,
    () =>
      api<Roadmap>(`/api/roadmaps/${roadmap.id}/regenerate`, {
        body: { phase_ids: all ? [] : selected, all_phases: all, replace_edited: replaceEdited, include_optional: optional, use_ai: useAi && aiReady },
      }),
    (r) => {
      const g = r.regeneration;
      return g ? `Regenerated: kept ${g.kept_completed} completed and ${g.kept_unchanged} unchanged, added ${g.added}, archived ${g.archived}` : "Regenerated";
    },
  );
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent
        title="Regenerate part of this roadmap"
        description="Rebuilds the chosen phases from your CURRENT skill profile. Completed, in-progress and skipped tasks are always kept; replaced unstarted tasks go to the archive, never deleted."
      >
        <form
          className="space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            const r = await action.run(undefined);
            if (r) {
              r.regeneration?.notices.forEach((n) => toast.warning(n));
              onClose();
            }
          }}
        >
          <label className="flex items-center gap-2 text-sm font-medium">
            <input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> All phases (also adds phases for new gaps)
          </label>
          {!all && (
            <fieldset className="space-y-1.5 rounded-lg border border-border p-3">
              <legend className="px-1 text-xs text-muted-foreground">Phases to regenerate</legend>
              {roadmap.phases.map((p) => (
                <label key={p.id} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={selected.includes(p.id)} onChange={() => setSelected(selected.includes(p.id) ? selected.filter((x) => x !== p.id) : [...selected, p.id])} />
                  {p.title} <span className="text-xs text-muted-foreground">({p.done_count}/{p.task_count} done)</span>
                </label>
              ))}
            </fieldset>
          )}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={replaceEdited} onChange={(e) => setReplaceEdited(e.target.checked)} /> Also replace unstarted tasks I edited or added
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={optional} onChange={(e) => setOptional(e.target.checked)} /> Include optional skills
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={useAi && aiReady} disabled={!aiReady} onChange={(e) => setUseAi(e.target.checked)} />
            Use the AI provider to draft new tasks {!aiReady && <span className="text-xs text-muted-foreground">(not configured)</span>}
          </label>
          <div className="flex justify-end">
            <Button type="submit" loading={action.pending} disabled={!all && selected.length === 0}>
              <RefreshCw /> Regenerate
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function SettingsDialog({ roadmap, onClose, mode }: { roadmap: Roadmap; onClose: () => void; mode: "details" | "target" }) {
  const [title, setTitle] = useState(roadmap.title);
  const [hours, setHours] = useState(roadmap.weekly_hours);
  const [target, setTarget] = useState(roadmap.target_date);
  const [adjust, setAdjust] = useState(false);
  const action = useRoadmapAction(
    roadmap.id,
    () =>
      mode === "details"
        ? api<Roadmap>(`/api/roadmaps/${roadmap.id}`, { method: "PATCH", body: { title, weekly_hours: hours } })
        : api<Roadmap>(`/api/roadmaps/${roadmap.id}/target-date`, { body: { target_date: target, adjust_weekly_hours: adjust } }),
    mode === "details" ? "Roadmap updated and rescheduled" : "Target date changed",
  );
  const f = roadmap.feasibility;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={mode === "details" ? "Roadmap details" : "Change target date"} description={mode === "details" ? "Changing weekly hours reschedules every open task." : `Currently projected to finish ${formatDay(f.projected_end_date)}.`}>
        <form
          className="space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            if (await action.run(undefined)) onClose();
          }}
        >
          {mode === "details" ? (
            <>
              <Field label="Title" htmlFor="rd-title">
                <Input id="rd-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
              </Field>
              <Field label="Hours per week" htmlFor="rd-hours">
                <Input id="rd-hours" type="number" min={0.5} max={60} step={0.5} value={hours} onChange={(e) => setHours(Number(e.target.value))} />
              </Field>
            </>
          ) : (
            <>
              <Field label="New target date" htmlFor="rd-target">
                <Input id="rd-target" type="date" value={target} onChange={(e) => setTarget(e.target.value)} />
              </Field>
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" className="mt-1" checked={adjust} onChange={(e) => setAdjust(e.target.checked)} />
                <span>
                  Adjust my weekly hours so the remaining work fits
                  <span className="block text-xs text-muted-foreground">Otherwise the schedule stays the same and SkillPath tells you whether the date is realistic.</span>
                </span>
              </label>
            </>
          )}
          <div className="flex justify-end">
            <Button type="submit" loading={action.pending} disabled={mode === "details" ? !title.trim() || !(hours >= 0.5 && hours <= 60) : !target}>
              Save
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function WeekView({ roadmap }: { roadmap: Roadmap }) {
  const weeks = roadmap.weeks.map((w) => w.week);
  const firstOpen = roadmap.weeks.find((w) => w.done < w.tasks)?.week ?? weeks[0] ?? 1;
  const [week, setWeek] = useState(firstOpen);
  const q = useQuery({
    queryKey: ["roadmap", roadmap.id, "week", week, roadmap.updated_at],
    queryFn: () => api<{ week: number; starts_on: string; ends_on: string; tasks: Task[]; planned_minutes: number; weeks_total: number }>(`/api/roadmaps/${roadmap.id}/weeks/${week}`),
    enabled: weeks.length > 0,
  });
  if (!weeks.length) return <EmptyState title="No scheduled tasks" />;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" disabled={week <= weeks[0]} onClick={() => setWeek(week - 1)} aria-label="Previous week">
          <ArrowUp className="-rotate-90" />
        </Button>
        <Select className="w-48" aria-label="Week" value={week} onChange={(e) => setWeek(Number(e.target.value))}>
          {roadmap.weeks.map((w) => (
            <option key={w.week} value={w.week}>
              Week {w.week} ({w.done}/{w.tasks} done)
            </option>
          ))}
        </Select>
        <Button variant="outline" size="sm" disabled={week >= weeks[weeks.length - 1]} onClick={() => setWeek(week + 1)} aria-label="Next week">
          <ArrowDown className="-rotate-90" />
        </Button>
        {q.data && (
          <span className="text-sm text-muted-foreground">
            {formatDay(q.data.starts_on)} – {formatDay(q.data.ends_on)} · planned {minutes(q.data.planned_minutes)} of {minutes(roadmap.weekly_hours * 60)}
          </span>
        )}
      </div>
      {q.isLoading ? (
        <Spinner />
      ) : q.isError ? (
        <ErrorState error={q.error} />
      ) : q.data!.tasks.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nothing planned this week.</p>
      ) : (
        <Card>
          <ul className="divide-y divide-border">
            {q.data!.tasks.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-foreground">{t.title}</p>
                  <div className="mt-1 flex flex-wrap gap-2 text-xs text-muted-foreground">
                    <TaskKindBadge kind={t.kind} /> {minutes(t.estimated_minutes)} {t.due_date && `· due ${formatDay(t.due_date)}`}
                  </div>
                </div>
                <TaskStatusBadge status={t.status} />
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

function ArchivedTasks({ roadmap, readOnly }: { roadmap: Roadmap; readOnly: boolean }) {
  const restore = useRoadmapAction(roadmap.id, (t: Task) => api<Roadmap>(`/api/roadmaps/${roadmap.id}/tasks/${t.id}/restore`, { method: "POST" }), "Task restored");
  if (!roadmap.archived_tasks.length)
    return <EmptyState icon={<Archive />} title="No archived tasks" description="Tasks you remove, and unstarted tasks replaced by regeneration, appear here. Nothing is deleted." />;
  return (
    <Card>
      <Table>
        <thead>
          <tr>
            <th>Task</th>
            <th>Status</th>
            <th>Why archived</th>
            <th>When</th>
            <th>
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {roadmap.archived_tasks.map((t) => (
            <tr key={t.id}>
              <td>
                <span className="font-medium">{t.title}</span>
                <span className="block text-xs text-muted-foreground">{TASK_KIND_LABEL[t.kind]}</span>
              </td>
              <td>
                <TaskStatusBadge status={t.status} />
              </td>
              <td className="capitalize text-muted-foreground">{(t.archive_reason ?? "").replace(/_/g, " ")}</td>
              <td className="whitespace-nowrap text-muted-foreground">{timeAgo(t.archived_at)}</td>
              <td className="text-right">
                {!readOnly && (
                  <Button size="sm" variant="outline" onClick={() => void restore.run(t)} disabled={restore.pending}>
                    <ArchiveRestore /> Restore
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
    </Card>
  );
}

function Events({ roadmapId }: { roadmapId: string }) {
  const q = useQuery({ queryKey: ["roadmap", roadmapId, "events"], queryFn: () => api<RoadmapEvent[]>(`/api/roadmaps/${roadmapId}/events`) });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} />;
  return (
    <Card>
      <ul className="divide-y divide-border">
        {q.data!.map((e) => (
          <li key={e.id} className="flex items-start justify-between gap-3 px-4 py-2.5 text-sm">
            <span className="text-foreground">{e.summary}</span>
            <span className="shrink-0 text-xs text-muted-foreground">{timeAgo(e.created_at)}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function HeaderButton({ onClick, children, disabled }: { onClick: () => void; children: ReactNode; disabled?: boolean }) {
  return (
    <Button variant="outline" onClick={onClick} disabled={disabled}>
      {children}
    </Button>
  );
}

export default function RoadmapPage() {
  const { roadmapId = "" } = useParams();
  const q = useQuery({ queryKey: ["roadmap", roadmapId], queryFn: () => api<Roadmap>(`/api/roadmaps/${roadmapId}`) });
  useDocumentTitle(q.data?.title ?? "Roadmap");
  const [dialog, setDialog] = useState<null | "regenerate" | "details" | "target">(null);
  const lifecycle = useRoadmapAction(roadmapId, (action: "pause" | "resume" | "archive" | "restore") => api<Roadmap>(`/api/roadmaps/${roadmapId}/${action}`, { method: "POST" }), (r) =>
    r.status === "paused" ? "Roadmap paused: due dates will shift by the paused time" : r.status === "archived" ? "Roadmap archived" : "Roadmap is active",
  );

  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.error instanceof ApiError && q.error.status === 404 ? undefined : q.refetch} />;
  const r = q.data!;
  const readOnly = r.status === "archived";
  const f = r.feasibility;

  return (
    <div className="space-y-6">
      <Link to="/app/roadmaps" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" aria-hidden /> Roadmaps
      </Link>
      <PageHeader
        title={r.title}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <Badge className="capitalize" tone={r.status === "paused" ? "amber" : r.status === "completed" ? "green" : r.status === "archived" ? "neutral" : "indigo"}>
              {r.status}
            </Badge>
            <SourceLabel source={r.source} provider={r.ai_provider} />
            {r.role_id ? (
              <Link className="text-accent hover:underline" to={`/app/careers/${r.role_id}`}>
                {r.role_title}
              </Link>
            ) : (
              <span>Role deleted</span>
            )}
            <span>
              {formatDay(r.start_date)} → {formatDay(r.target_date)} · {r.weekly_hours} h/week
            </span>
          </span>
        }
        actions={
          readOnly ? (
            <Button onClick={() => void lifecycle.run("restore")} loading={lifecycle.pending}>
              <ArchiveRestore /> Restore
            </Button>
          ) : (
            <>
              {r.status === "paused" ? (
                <Button onClick={() => void lifecycle.run("resume")} loading={lifecycle.pending}>
                  <Play /> Resume
                </Button>
              ) : (
                <HeaderButton onClick={() => void lifecycle.run("pause")} disabled={r.status !== "active" || lifecycle.pending}>
                  <Pause /> Pause
                </HeaderButton>
              )}
              <HeaderButton onClick={() => setDialog("target")}>
                <CalendarClock /> Target date
              </HeaderButton>
              <HeaderButton onClick={() => setDialog("regenerate")} disabled={!r.role_id}>
                <RefreshCw /> Regenerate
              </HeaderButton>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline" size="icon" aria-label="More roadmap actions">
                    <MoreHorizontal />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem onSelect={() => setDialog("details")}>
                    <Pencil /> Rename / weekly hours…
                  </DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => void lifecycle.run("archive")}>
                    <Archive /> Archive
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link to="/app/roadmaps">
                      <Trash2 /> Delete from the roadmap list…
                    </Link>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </>
          )
        }
      />
      {r.status === "paused" && (
        <Alert tone="warning" title="Paused">
          Due dates are on hold since {formatDay(r.paused_at)}. When you resume, every open task shifts by the paused time.
        </Alert>
      )}
      {readOnly && <Alert tone="info">This roadmap is archived and read-only. Restore it to keep working on it.</Alert>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Completion" value={`${r.completion_percent}%`} hint={`${r.done_count} of ${r.task_count} tasks`} />
        <Stat label="Time" value={minutes(r.completed_minutes)} hint={`of ${minutes(r.estimated_minutes_total)} estimated`} />
        <Stat
          label="Projected finish"
          value={formatDay(f.projected_end_date)}
          hint={
            <span className={f.on_track ? "text-success" : "text-warning"}>
              {f.on_track ? "On track for the target date" : `Behind target ${formatDay(f.target_date)}`}
            </span>
          }
        />
        <Stat
          label="Hours / week needed"
          value={f.weekly_hours_needed_for_target ?? "—"}
          hint={`You planned ${f.weekly_hours} h · ${f.weeks_needed} week${f.weeks_needed === 1 ? "" : "s"} of work left`}
        />
      </div>
      {r.plan_notes.length > 0 && (
        <Alert tone="info" title="Planning notes">
          <ul className="list-disc space-y-0.5 pl-5">
            {r.plan_notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </Alert>
      )}

      <Tabs defaultValue="phases">
        <TabsList>
          <TabsTrigger value="phases">Phases</TabsTrigger>
          <TabsTrigger value="week">Weekly view</TabsTrigger>
          <TabsTrigger value="archived">Archived ({r.archived_tasks.length})</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>
        <TabsContent value="phases" className="space-y-4">
          {r.phases.map((p) => (
            <PhaseCard key={`${p.id}-${p.generation}`} roadmap={r} phase={p} readOnly={readOnly} />
          ))}
        </TabsContent>
        <TabsContent value="week">
          <WeekView roadmap={r} />
        </TabsContent>
        <TabsContent value="archived">
          <ArchivedTasks roadmap={r} readOnly={readOnly} />
        </TabsContent>
        <TabsContent value="history">
          <Events roadmapId={r.id} />
        </TabsContent>
      </Tabs>
      <NoGuaranteeNote>Estimates are planning figures. Real learning time varies; adjust the plan whenever it stops fitting your life.</NoGuaranteeNote>
      {dialog === "regenerate" && <RegenerateDialog roadmap={r} onClose={() => setDialog(null)} />}
      {(dialog === "details" || dialog === "target") && <SettingsDialog roadmap={r} mode={dialog} onClose={() => setDialog(null)} />}
    </div>
  );
}
