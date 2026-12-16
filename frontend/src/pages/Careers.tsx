import { useQuery } from "@tanstack/react-query";
import { Briefcase, GitCompare, Plus, Target, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ErrorState, NoGuaranteeNote, Spinner, Table } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/overlay";
import { Badge, Card, EmptyState, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useCatalogSkills, useDocumentTitle, useRoles } from "@/lib/hooks";
import type { GapComparison, RoleDetail } from "@/lib/types";
import { LEVEL_LABELS } from "@/lib/utils";

interface ReqDraft {
  skill_id: string;
  importance: "core" | "optional";
  required_level: number;
}

const lines = (text: string) =>
  text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
    .slice(0, 12);

/** Create or edit a custom (private) role. */
export function RoleEditorDialog({ open, onOpenChange, role }: { open: boolean; onOpenChange: (o: boolean) => void; role?: RoleDetail }) {
  const navigate = useNavigate();
  const skills = useCatalogSkills();
  const [title, setTitle] = useState(role?.title ?? "");
  const [summary, setSummary] = useState(role?.summary ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [responsibilities, setResponsibilities] = useState((role?.responsibilities ?? []).join("\n"));
  const [projects, setProjects] = useState((role?.example_projects ?? []).join("\n"));
  const [reqs, setReqs] = useState<ReqDraft[]>(role?.requirements.map((r) => ({ skill_id: r.skill_id, importance: r.importance, required_level: r.required_level })) ?? []);
  const [newSkill, setNewSkill] = useState("");
  const save = useAction(
    () =>
      api<RoleDetail>(role ? `/api/catalog/roles/${role.id}` : "/api/catalog/roles", {
        method: role ? "PUT" : "POST",
        body: {
          title: title.trim(),
          summary: summary.trim(),
          description: description.trim(),
          responsibilities: lines(responsibilities),
          example_projects: lines(projects),
          learning_areas: role?.learning_areas ?? [],
          requirements: reqs,
        },
      }),
    {
      success: role ? "Role updated" : "Custom role created",
      onSuccess: (r) => {
        onOpenChange(false);
        if (!role) navigate(`/app/careers/${r.id}`);
      },
    },
  );
  const names = Object.fromEntries((skills.data ?? []).map((s) => [s.id, s.name]));
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate(undefined);
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl" title={role ? `Edit ${role.title}` : "Create a custom role"} description="Custom roles are private to you. Use them when the curated catalogue doesn't match your goal.">
        <form onSubmit={submit} className="space-y-4">
          <Field label="Title" htmlFor="role-title">
            <Input id="role-title" value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="One-line summary" htmlFor="role-summary">
            <Input id="role-summary" value={summary} maxLength={400} onChange={(e) => setSummary(e.target.value)} />
          </Field>
          <Field label="Description" htmlFor="role-desc">
            <Textarea id="role-desc" value={description} maxLength={4000} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Responsibilities (one per line)" htmlFor="role-resp">
              <Textarea id="role-resp" value={responsibilities} onChange={(e) => setResponsibilities(e.target.value)} />
            </Field>
            <Field label="Example projects (one per line)" htmlFor="role-proj">
              <Textarea id="role-proj" value={projects} onChange={(e) => setProjects(e.target.value)} />
            </Field>
          </div>
          <div>
            <p className="mb-2 text-sm font-medium text-foreground/80">Required skills</p>
            {reqs.length === 0 && <p className="mb-2 text-xs text-muted-foreground">Add at least one skill.</p>}
            <ul className="space-y-2">
              {reqs.map((r, i) => (
                <li key={r.skill_id} className="flex flex-wrap items-center gap-2 rounded-lg border border-border p-2">
                  <span className="min-w-32 flex-1 text-sm font-medium">{names[r.skill_id] ?? "Skill"}</span>
                  <Select
                    aria-label="Importance"
                    className="w-32"
                    value={r.importance}
                    onChange={(e) => setReqs(reqs.map((x, j) => (j === i ? { ...x, importance: e.target.value as "core" | "optional" } : x)))}
                  >
                    <option value="core">Core</option>
                    <option value="optional">Optional</option>
                  </Select>
                  <Select
                    aria-label="Required level"
                    className="w-40"
                    value={r.required_level}
                    onChange={(e) => setReqs(reqs.map((x, j) => (j === i ? { ...x, required_level: Number(e.target.value) } : x)))}
                  >
                    {[1, 2, 3, 4].map((l) => (
                      <option key={l} value={l}>
                        {LEVEL_LABELS[l]}
                      </option>
                    ))}
                  </Select>
                  <Button variant="ghost" size="icon" aria-label={`Remove ${names[r.skill_id] ?? "skill"}`} onClick={() => setReqs(reqs.filter((_, j) => j !== i))}>
                    <Trash2 />
                  </Button>
                </li>
              ))}
            </ul>
            <div className="mt-2 flex gap-2">
              <Select aria-label="Skill to add" value={newSkill} onChange={(e) => setNewSkill(e.target.value)}>
                <option value="">Add a skill…</option>
                {(skills.data ?? [])
                  .filter((s) => !reqs.some((r) => r.skill_id === s.id))
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.category})
                    </option>
                  ))}
              </Select>
              <Button
                variant="outline"
                disabled={!newSkill || reqs.length >= 40}
                onClick={() => {
                  setReqs([...reqs, { skill_id: newSkill, importance: "core", required_level: 2 }]);
                  setNewSkill("");
                }}
              >
                Add
              </Button>
            </div>
          </div>
          <div className="flex justify-end">
            <Button type="submit" loading={save.isPending} disabled={title.trim().length < 2 || reqs.length === 0}>
              {role ? "Save role" : "Create role"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Comparison({ ids }: { ids: string[] }) {
  const q = useQuery({
    queryKey: ["gap", "compare", ids],
    queryFn: () => api<GapComparison[]>(`/api/gap/compare?role_ids=${ids.join(",")}`),
    enabled: ids.length >= 2,
  });
  if (ids.length < 2) return null;
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} />;
  return (
    <Card className="mb-6">
      <h2 className="px-4 pt-4 text-sm font-semibold text-foreground">Comparison for your current profile</h2>
      <Table>
        <thead>
          <tr>
            <th>Role</th>
            <th>Core readiness</th>
            <th>Backed by evidence</th>
            <th>Core skills missing</th>
            <th>Est. hours (core)</th>
          </tr>
        </thead>
        <tbody>
          {q.data!.map((c) => (
            <tr key={c.role.id}>
              <td className="font-medium">
                <Link className="hover:underline" to={`/app/careers/${c.role.id}`}>
                  {c.role.title}
                </Link>
              </td>
              <td className="tabular-nums">{Math.round(c.readiness_percent)}%</td>
              <td className="tabular-nums">{Math.round(c.evidence_backed_percent)}%</td>
              <td className="tabular-nums">{c.core_counts.missing}</td>
              <td className="tabular-nums">{c.estimated_hours_core}</td>
            </tr>
          ))}
        </tbody>
      </Table>
      <NoGuaranteeNote className="p-4 pt-2" />
    </Card>
  );
}

export default function Careers() {
  useDocumentTitle("Career explorer");
  const roles = useRoles();
  const { profile, reload } = useAuth();
  const [search, setSearch] = useState("");
  const [compare, setCompare] = useState<string[]>([]);
  const [creating, setCreating] = useState(false);
  const [family, setFamily] = useState("");
  const setTarget = useAction((id: string) => api("/api/profile", { method: "PUT", body: { target_role_id: id } }), {
    success: "Target role updated",
    onSuccess: () => void reload(),
  });
  const families = [...new Set((roles.data ?? []).map((r) => r.family))];
  const list = (roles.data ?? []).filter(
    (r) => (!family || r.family === family) && (!search || `${r.title} ${r.summary}`.toLowerCase().includes(search.toLowerCase())),
  );
  return (
    <div>
      <PageHeader
        title="Career explorer"
        description="Curated role profiles describing typical skills, responsibilities and projects. They are reference information, not job descriptions, certification standards or promises of employment or salary."
        actions={
          <Button variant="outline" onClick={() => setCreating(true)}>
            <Plus /> Custom role
          </Button>
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Input className="max-w-xs" placeholder="Search roles" aria-label="Search roles" value={search} onChange={(e) => setSearch(e.target.value)} />
        <Select className="w-48" aria-label="Filter by family" value={family} onChange={(e) => setFamily(e.target.value)}>
          <option value="">All families</option>
          {families.map((f) => (
            <option key={f} value={f}>
              {f}
            </option>
          ))}
        </Select>
        {compare.length > 0 && (
          <span className="text-sm text-muted-foreground">
            <GitCompare className="mr-1 inline size-4" aria-hidden />
            {compare.length < 2 ? "Select one more role to compare" : `Comparing ${compare.length} roles`}
            <Button variant="link" size="sm" onClick={() => setCompare([])}>
              Clear
            </Button>
          </span>
        )}
      </div>
      <Comparison ids={compare} />
      {roles.isLoading ? (
        <Spinner />
      ) : roles.isError ? (
        <ErrorState error={roles.error} retry={roles.refetch} />
      ) : list.length === 0 ? (
        <EmptyState icon={<Briefcase />} title="No roles match" description="Try another search or create a custom role." />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {list.map((r) => {
            const isTarget = profile?.target_role_id === r.id;
            return (
              <Card key={r.id} className="flex flex-col p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{r.family}</p>
                    <Link to={`/app/careers/${r.id}`} className="mt-1 block text-base font-semibold text-foreground hover:underline">
                      {r.title}
                    </Link>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    {isTarget && (
                      <Badge tone="green">
                        <Target aria-hidden /> Target
                      </Badge>
                    )}
                    {r.is_custom && <Badge>Custom</Badge>}
                  </div>
                </div>
                <p className="mt-2 flex-1 text-sm text-muted-foreground">{r.summary}</p>
                <p className="mt-3 text-xs text-muted-foreground">
                  {r.core_count} core · {r.optional_count} optional skills
                </p>
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <Button size="sm" asChild variant="outline">
                    <Link to={`/app/careers/${r.id}`}>Details</Link>
                  </Button>
                  {!isTarget && (
                    <Button size="sm" onClick={() => setTarget.mutate(r.id)} disabled={setTarget.isPending}>
                      Set as target
                    </Button>
                  )}
                  <label className="ml-auto flex items-center gap-1.5 text-xs text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={compare.includes(r.id)}
                      disabled={!compare.includes(r.id) && compare.length >= 5}
                      onChange={() => setCompare(compare.includes(r.id) ? compare.filter((c) => c !== r.id) : [...compare, r.id])}
                    />
                    Compare
                  </label>
                </div>
              </Card>
            );
          })}
        </div>
      )}
      {creating && <RoleEditorDialog open={creating} onOpenChange={setCreating} />}
    </div>
  );
}
