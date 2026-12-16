import { useQuery } from "@tanstack/react-query";
import { Download, ExternalLink, FileUp, FolderGit2, Pencil, Plus, Sparkles, Trash2 } from "lucide-react";
import { type FormEvent, useRef, useState } from "react";
import { toast } from "sonner";
import { AINotice, ChipToggle, ErrorState, SourceLabel, Spinner } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog, DialogContent } from "@/components/ui/overlay";
import { Alert, Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api, downloadFile, errorMessage, uploadFile } from "@/lib/api";
import { useAction, useCatalogSkills, useDocumentTitle, useInvalidateLearning, useMeta } from "@/lib/hooks";
import type { EvidenceFile, PortfolioSummary, Project } from "@/lib/types";
import { bytes, formatDay, safeHref } from "@/lib/utils";

const STATUS: Record<Project["status"], { label: string; tone: "neutral" | "indigo" | "green" }> = {
  idea: { label: "Idea", tone: "neutral" },
  in_progress: { label: "In progress", tone: "indigo" },
  completed: { label: "Completed", tone: "green" },
};

function ProjectDialog({ project, onClose }: { project?: Project; onClose: () => void }) {
  const skills = useCatalogSkills();
  const [title, setTitle] = useState(project?.title ?? "");
  const [description, setDescription] = useState(project?.description ?? "");
  const [repo, setRepo] = useState(project?.repo_url ?? "");
  const [demo, setDemo] = useState(project?.demo_url ?? "");
  const [status, setStatus] = useState<Project["status"]>(project?.status ?? "in_progress");
  const [started, setStarted] = useState(project?.started_on ?? "");
  const [completed, setCompleted] = useState(project?.completed_on ?? "");
  const [skillIds, setSkillIds] = useState<string[]>(project?.skill_ids ?? []);
  const [outcomes, setOutcomes] = useState(project?.outcomes ?? "");
  const save = useAction(
    () =>
      api<Project>(project ? `/api/projects/${project.id}` : "/api/projects", {
        method: project ? "PUT" : "POST",
        body: {
          title: title.trim(),
          description,
          repo_url: repo.trim() || null,
          demo_url: demo.trim() || null,
          status,
          started_on: started || null,
          completed_on: completed || null,
          skill_ids: skillIds,
          outcomes,
        },
      }),
    { success: project ? "Project updated" : "Project added", onSuccess: onClose },
  );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate(undefined);
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={project ? "Edit project" : "Add a project"} description="Projects linked to skills count as evidence in your gap analysis. Links are recorded as entered; SkillPath does not verify them.">
        <form onSubmit={submit} className="space-y-4">
          <Field label="Title" htmlFor="pj-title">
            <Input id="pj-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="Description" htmlFor="pj-desc">
            <Textarea id="pj-desc" value={description} maxLength={6000} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="GitHub repository (optional)" htmlFor="pj-repo" hint="https://github.com/owner/repo — format checked only, never claimed as verified.">
              <Input id="pj-repo" type="url" value={repo} maxLength={300} onChange={(e) => setRepo(e.target.value)} placeholder="https://github.com/…" />
            </Field>
            <Field label="Demo link (optional)" htmlFor="pj-demo">
              <Input id="pj-demo" type="url" value={demo} maxLength={500} onChange={(e) => setDemo(e.target.value)} placeholder="https://" />
            </Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Status" htmlFor="pj-status">
              <Select id="pj-status" value={status} onChange={(e) => setStatus(e.target.value as Project["status"])}>
                <option value="idea">Idea</option>
                <option value="in_progress">In progress</option>
                <option value="completed">Completed</option>
              </Select>
            </Field>
            <Field label="Started" htmlFor="pj-start">
              <Input id="pj-start" type="date" value={started} onChange={(e) => setStarted(e.target.value)} />
            </Field>
            <Field label="Completed" htmlFor="pj-done">
              <Input id="pj-done" type="date" value={completed} onChange={(e) => setCompleted(e.target.value)} />
            </Field>
          </div>
          <div>
            <p className="mb-2 text-sm font-medium text-foreground/80">Skills demonstrated</p>
            <div className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
              {(skills.data ?? []).map((s) => (
                <ChipToggle
                  key={s.id}
                  selected={skillIds.includes(s.id)}
                  disabled={!skillIds.includes(s.id) && skillIds.length >= 30}
                  onClick={() => setSkillIds(skillIds.includes(s.id) ? skillIds.filter((x) => x !== s.id) : [...skillIds, s.id])}
                >
                  {s.name}
                </ChipToggle>
              ))}
            </div>
          </div>
          <Field label="What you learned / outcomes" htmlFor="pj-outcomes">
            <Textarea id="pj-outcomes" value={outcomes} maxLength={4000} onChange={(e) => setOutcomes(e.target.value)} />
          </Field>
          <div className="flex justify-end">
            <Button type="submit" loading={save.isPending} disabled={!title.trim()}>
              {project ? "Save project" : "Add project"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Files({ project }: { project: Project }) {
  const meta = useMeta();
  const invalidate = useInvalidateLearning();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState<EvidenceFile | null>(null);
  const remove = useAction((f: EvidenceFile) => api(`/api/projects/${project.id}/files/${f.id}`, { method: "DELETE" }), { success: "File deleted", onSuccess: () => setRemoving(null) });
  const limit = meta.data?.limits.max_upload_bytes ?? 2 * 1024 * 1024;
  const onPick = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > limit) {
      toast.error(`That file is larger than ${bytes(limit)}.`);
      return;
    }
    setBusy(true);
    try {
      await uploadFile(`/api/projects/${project.id}/files`, file);
      await invalidate();
      toast.success("Evidence uploaded");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };
  return (
    <div className="space-y-2">
      {project.files.length > 0 && (
        <ul className="space-y-1">
          {project.files.map((f) => (
            <li key={f.id} className="flex items-center justify-between gap-2 rounded-md bg-muted/60 px-2 py-1 text-xs">
              <span className="truncate">
                {f.filename} <span className="text-muted-foreground">· {bytes(f.size_bytes)}</span>
              </span>
              <span className="flex shrink-0">
                <Button variant="ghost" size="sm" aria-label={`Download ${f.filename}`} onClick={() => downloadFile(`/api/projects/${project.id}/files/${f.id}`, f.filename).catch((e) => toast.error(errorMessage(e)))}>
                  <Download />
                </Button>
                <Button variant="ghost" size="sm" aria-label={`Delete ${f.filename}`} onClick={() => setRemoving(f)}>
                  <Trash2 />
                </Button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <input
        ref={input}
        type="file"
        className="sr-only"
        id={`file-${project.id}`}
        accept=".png,.jpg,.jpeg,.webp,.pdf,.txt,.md"
        onChange={(e) => void onPick(e.target.files?.[0])}
      />
      <Button variant="outline" size="sm" loading={busy} onClick={() => input.current?.click()}>
        <FileUp /> Upload evidence
      </Button>
      <p className="text-xs text-muted-foreground">PNG, JPG, WebP, PDF, TXT or Markdown up to {bytes(limit)}. Files are private and only downloadable by you.</p>
      <ConfirmDialog
        open={Boolean(removing)}
        onOpenChange={(o) => !o && setRemoving(null)}
        title={`Delete ${removing?.filename ?? "file"}?`}
        description="The file is permanently deleted."
        loading={remove.isPending}
        onConfirm={() => removing && remove.mutate(removing)}
      />
    </div>
  );
}

function SummaryCard({ hasProjects }: { hasProjects: boolean }) {
  const meta = useMeta();
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const make = useAction((useAi: boolean) => api<PortfolioSummary>("/api/projects/summary", { body: { use_ai: useAi } }), { onSuccess: setSummary });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Portfolio summary</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">A short summary of your projects you can adapt for a CV or profile. Review it before using it anywhere.</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={!hasProjects} loading={make.isPending && make.variables === false} onClick={() => make.mutate(false)}>
            Rule-based summary
          </Button>
          <Button disabled={!hasProjects || !meta.data?.ai.configured} loading={make.isPending && make.variables === true} onClick={() => make.mutate(true)} title={meta.data?.ai.configured ? undefined : "AI is not configured on this server"}>
            <Sparkles /> AI summary
          </Button>
        </div>
        {summary && (
          <div className="space-y-2 rounded-lg border border-border p-3">
            <SourceLabel source={summary.source} provider={summary.provider} />
            {summary.source === "ai" && <AINotice notice={summary.notice} flags={summary.flags} />}
            <p className="font-semibold text-foreground">{summary.data.headline}</p>
            <p className="whitespace-pre-line text-sm">{summary.data.summary}</p>
            {summary.data.highlights.length > 0 && (
              <ul className="list-disc pl-5 text-sm">
                {summary.data.highlights.map((h) => (
                  <li key={h}>{h}</li>
                ))}
              </ul>
            )}
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                navigator.clipboard
                  .writeText([summary.data.headline, summary.data.summary, ...summary.data.highlights.map((h) => `- ${h}`)].join("\n\n"))
                  .then(() => toast.success("Copied"), () => toast.error("Copy failed"))
              }
            >
              Copy text
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default function Portfolio() {
  useDocumentTitle("Portfolio");
  const q = useQuery({ queryKey: ["projects"], queryFn: () => api<Project[]>("/api/projects") });
  const [editing, setEditing] = useState<Project | "new" | null>(null);
  const [deleting, setDeleting] = useState<Project | null>(null);
  const del = useAction((id: string) => api(`/api/projects/${id}`, { method: "DELETE" }), { success: "Project deleted", onSuccess: () => setDeleting(null) });
  return (
    <div className="space-y-6">
      <PageHeader
        title="Project portfolio"
        description="Projects, repositories, skills demonstrated and evidence files. Private to you."
        actions={
          <Button onClick={() => setEditing("new")}>
            <Plus /> Add project
          </Button>
        }
      />
      <Alert tone="info">SkillPath does not connect to GitHub. Repository links are checked for format only and are always shown as “not verified”.</Alert>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {q.isLoading ? (
            <Spinner />
          ) : q.isError ? (
            <ErrorState error={q.error} retry={q.refetch} />
          ) : !q.data!.length ? (
            <EmptyState icon={<FolderGit2 />} title="No projects yet" description="Add the mini-projects from your roadmap or anything you've built." action={<Button onClick={() => setEditing("new")}>Add a project</Button>} />
          ) : (
            q.data!.map((p) => (
              <Card key={p.id} className="p-5">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h2 className="font-semibold text-foreground">{p.title}</h2>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      <Badge tone={STATUS[p.status].tone}>{STATUS[p.status].label}</Badge>
                      {p.started_on && <span>Started {formatDay(p.started_on)}</span>}
                      {p.completed_on && <span>· Completed {formatDay(p.completed_on)}</span>}
                    </div>
                  </div>
                  <div className="flex shrink-0">
                    <Button variant="ghost" size="icon" aria-label={`Edit ${p.title}`} onClick={() => setEditing(p)}>
                      <Pencil />
                    </Button>
                    <Button variant="ghost" size="icon" aria-label={`Delete ${p.title}`} onClick={() => setDeleting(p)}>
                      <Trash2 />
                    </Button>
                  </div>
                </div>
                {p.description && <p className="mt-3 whitespace-pre-line text-sm text-foreground/90">{p.description}</p>}
                <div className="mt-3 flex flex-wrap gap-3 text-sm">
                  {safeHref(p.repo_url) && (
                    <a className="inline-flex items-center gap-1 text-accent hover:underline" href={safeHref(p.repo_url)} target="_blank" rel="noopener noreferrer nofollow">
                      Repository <ExternalLink className="size-3" aria-hidden />
                      <Badge className="ml-1" title="SkillPath does not check repositories">
                        Not verified
                      </Badge>
                    </a>
                  )}
                  {safeHref(p.demo_url) && (
                    <a className="inline-flex items-center gap-1 text-accent hover:underline" href={safeHref(p.demo_url)} target="_blank" rel="noopener noreferrer nofollow">
                      Demo <ExternalLink className="size-3" aria-hidden />
                    </a>
                  )}
                </div>
                {p.skills.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1">
                    {p.skills.map((s) => (
                      <Badge key={s} tone="indigo">
                        {s}
                      </Badge>
                    ))}
                  </div>
                )}
                {p.outcomes && <p className="mt-3 text-sm text-muted-foreground">{p.outcomes}</p>}
                <div className="mt-4 border-t border-border pt-3">
                  <Files project={p} />
                </div>
              </Card>
            ))
          )}
        </div>
        <SummaryCard hasProjects={Boolean(q.data?.length)} />
      </div>
      {editing && <ProjectDialog project={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
      <ConfirmDialog
        open={Boolean(deleting)}
        onOpenChange={(o) => !o && setDeleting(null)}
        title={`Delete ${deleting?.title ?? "project"}?`}
        description="The project and all its uploaded evidence files are permanently deleted. It no longer counts as evidence for its skills."
        loading={del.isPending}
        onConfirm={() => deleting && del.mutate(deleting.id)}
      />
    </div>
  );
}
