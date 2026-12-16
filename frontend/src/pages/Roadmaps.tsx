import { useQuery } from "@tanstack/react-query";
import { Archive, ArchiveRestore, Map, MoreHorizontal, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { ErrorState, NoGuaranteeNote, SourceLabel, Spinner } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog, DialogContent, DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/overlay";
import { Alert, Badge, Card, EmptyState, Field, Input, PageHeader, Progress, Select } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useDocumentTitle, useMeta, useRoles } from "@/lib/hooks";
import type { Roadmap, RoadmapStatus, RoadmapSummary } from "@/lib/types";
import { formatDay, todayISO } from "@/lib/utils";

const STATUS_TONE: Record<RoadmapStatus, "green" | "amber" | "neutral" | "indigo"> = { active: "indigo", paused: "amber", completed: "green", archived: "neutral" };

function addWeeks(iso: string, weeks: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(y, m - 1, d + weeks * 7);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

export function CreateRoadmapDialog({ open, onOpenChange, initialRole }: { open: boolean; onOpenChange: (o: boolean) => void; initialRole?: string | null }) {
  const navigate = useNavigate();
  const { profile } = useAuth();
  const roles = useRoles();
  const meta = useMeta();
  const start0 = todayISO();
  const [roleId, setRoleId] = useState(initialRole || profile?.target_role_id || "");
  const [title, setTitle] = useState("");
  const [start, setStart] = useState(start0);
  const [target, setTarget] = useState(addWeeks(start0, profile?.target_weeks ?? 16));
  const [hours, setHours] = useState(profile?.weekly_hours ?? 5);
  const [optional, setOptional] = useState(true);
  const [useAi, setUseAi] = useState(false);
  const aiReady = Boolean(meta.data?.ai.configured);
  const create = useAction(
    () =>
      api<Roadmap>("/api/roadmaps", {
        body: { role_id: roleId || null, title: title.trim() || null, start_date: start, target_date: target, weekly_hours: hours, include_optional: optional, use_ai: useAi && aiReady },
      }),
    {
      success: (r) => `Roadmap created with ${r.task_count} tasks`,
      onSuccess: (r) => {
        onOpenChange(false);
        navigate(`/app/roadmaps/${r.id}`);
      },
    },
  );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate(undefined);
  };
  const invalidDates = target <= start;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title="Generate a learning roadmap"
        description="Built from your current gap analysis: phases of related skills, weekly goals, topics, exercises, mini-projects, revision and checkpoints, scheduled to your weekly hours."
      >
        <form onSubmit={submit} className="space-y-4">
          <Field label="Target role" htmlFor="rm-role">
            <Select id="rm-role" value={roleId} onChange={(e) => setRoleId(e.target.value)}>
              <option value="">Choose a role…</option>
              {(roles.data ?? []).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Title (optional)" htmlFor="rm-title">
            <Input id="rm-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder="Path to …" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Start" htmlFor="rm-start">
              <Input id="rm-start" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
            </Field>
            <Field label="Target date" htmlFor="rm-target" error={invalidDates ? "Must be after the start date." : null}>
              <Input id="rm-target" type="date" value={target} onChange={(e) => setTarget(e.target.value)} />
            </Field>
            <Field label="Hours / week" htmlFor="rm-hours">
              <Input id="rm-hours" type="number" min={0.5} max={60} step={0.5} value={hours} onChange={(e) => setHours(Number(e.target.value))} />
            </Field>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={optional} onChange={(e) => setOptional(e.target.checked)} /> Include optional skills
          </label>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={useAi && aiReady} disabled={!aiReady} onChange={(e) => setUseAi(e.target.checked)} />
            <span>
              Let the AI provider draft task wording
              <span className="block text-xs text-muted-foreground">
                {aiReady
                  ? `Uses ${meta.data?.ai.provider} (counts toward your daily AI limit). Output is validated; the rule-based plan is used if anything fails.`
                  : "AI is not configured on this server. The rule-based planner works without it."}
              </span>
            </span>
          </label>
          <NoGuaranteeNote>A roadmap is a study plan, not a promise of a job, qualification or career outcome.</NoGuaranteeNote>
          <div className="flex justify-end">
            <Button type="submit" loading={create.isPending} disabled={!roleId || invalidDates || !(hours >= 0.5 && hours <= 60)}>
              Generate roadmap
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function RoadmapCard({ r, onDelete }: { r: RoadmapSummary; onDelete: (r: RoadmapSummary) => void }) {
  const archive = useAction(() => api(`/api/roadmaps/${r.id}/${r.status === "archived" ? "restore" : "archive"}`, { method: "POST" }), {
    success: r.status === "archived" ? "Roadmap restored" : "Roadmap archived",
  });
  return (
    <Card className="flex flex-col p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <Link to={`/app/roadmaps/${r.id}`} className="block truncate font-semibold text-foreground hover:underline">
            {r.title}
          </Link>
          <p className="text-xs text-muted-foreground">{r.role_title ?? "Role deleted"}</p>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label={`Actions for ${r.title}`}>
              <MoreHorizontal />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => archive.mutate(undefined)}>
              {r.status === "archived" ? (
                <>
                  <ArchiveRestore /> Restore
                </>
              ) : (
                <>
                  <Archive /> Archive
                </>
              )}
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => onDelete(r)} className="text-danger">
              <Trash2 /> Delete…
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Badge tone={STATUS_TONE[r.status]} className="capitalize">
          {r.status}
        </Badge>
        <SourceLabel source={r.source} provider={r.ai_provider} />
        {r.version > 1 && <Badge>v{r.version}</Badge>}
      </div>
      <Progress className="mt-4" value={r.completion_percent / 100} label={`${r.title} completion`} />
      <p className="mt-2 text-xs text-muted-foreground">
        {r.done_count}/{r.task_count} tasks ({r.completion_percent}%) · {r.weekly_hours} h/week · {formatDay(r.start_date)} → {formatDay(r.target_date)}
      </p>
    </Card>
  );
}

export default function Roadmaps() {
  useDocumentTitle("Roadmaps");
  const [params, setParams] = useSearchParams();
  const creating = params.get("new") === "1";
  const q = useQuery({ queryKey: ["roadmaps"], queryFn: () => api<RoadmapSummary[]>("/api/roadmaps") });
  const [deleting, setDeleting] = useState<RoadmapSummary | null>(null);
  const [needsConfirm, setNeedsConfirm] = useState<string | null>(null);
  const del = useAction(
    async ({ id, confirm }: { id: string; confirm: boolean }) => {
      try {
        return await api(`/api/roadmaps/${id}${confirm ? "?confirm=true" : ""}`, { method: "DELETE" });
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) {
          setNeedsConfirm(e.message);
          throw new Error("Confirmation needed: this roadmap has completed tasks.");
        }
        throw e;
      }
    },
    {
      success: "Roadmap deleted",
      onSuccess: () => {
        setDeleting(null);
        setNeedsConfirm(null);
      },
    },
  );
  const open = (o: boolean) => setParams(o ? { new: "1", ...(params.get("role") ? { role: params.get("role")! } : {}) } : {});
  const active = (q.data ?? []).filter((r) => r.status !== "archived");
  const archived = (q.data ?? []).filter((r) => r.status === "archived");

  return (
    <div>
      <PageHeader
        title="Roadmaps"
        description="Personalised study plans. Edit, reorder, pause, change target dates or regenerate parts; completed work is never deleted silently."
        actions={
          <Button onClick={() => open(true)}>
            <Plus /> New roadmap
          </Button>
        }
      />
      {q.isLoading ? (
        <Spinner />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={q.refetch} />
      ) : !q.data?.length ? (
        <EmptyState
          icon={<Map />}
          title="No roadmaps yet"
          description="Generate one from your gap analysis. You can have several, for example one per target role."
          action={<Button onClick={() => open(true)}>Generate a roadmap</Button>}
        />
      ) : (
        <div className="space-y-8">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {active.map((r) => (
              <RoadmapCard key={r.id} r={r} onDelete={setDeleting} />
            ))}
          </div>
          {archived.length > 0 && (
            <section>
              <h2 className="mb-3 text-sm font-semibold text-muted-foreground">Archived</h2>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {archived.map((r) => (
                  <RoadmapCard key={r.id} r={r} onDelete={setDeleting} />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
      {creating && <CreateRoadmapDialog open={creating} onOpenChange={open} initialRole={params.get("role")} />}
      <ConfirmDialog
        open={Boolean(deleting)}
        onOpenChange={(o) => {
          if (!o) {
            setDeleting(null);
            setNeedsConfirm(null);
          }
        }}
        title={`Delete ${deleting?.title ?? "roadmap"}?`}
        description="This permanently deletes the roadmap, its phases and tasks. Your logged study time and quiz history are kept. Archive instead if you may want it back."
        confirmLabel={needsConfirm ? "Delete including completed tasks" : "Delete"}
        loading={del.isPending}
        onConfirm={() => deleting && del.mutate({ id: deleting.id, confirm: Boolean(needsConfirm) })}
      >
        {needsConfirm && <Alert tone="warning">{needsConfirm}</Alert>}
      </ConfirmDialog>
    </div>
  );
}
