import { useQuery } from "@tanstack/react-query";
import { ExternalLink, History, Link2, ListChecks, Pencil, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { ErrorState, LevelMeter, SelfReportedNote, Spinner, Table } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog, DialogContent, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Card, EmptyState, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAction, useCatalogSkills, useCategories, useDocumentTitle, useMySkills } from "@/lib/hooks";
import type { Evidence, EvidenceKind, SkillHistory, UserSkill } from "@/lib/types";
import { formatDay, LEVEL_HINTS, LEVEL_LABELS, safeHref, timeAgo } from "@/lib/utils";

const CONFIDENCE = ["", "Very unsure", "Unsure", "Okay", "Confident", "Very confident"];
const EVIDENCE_KINDS: { value: EvidenceKind; label: string }[] = [
  { value: "link", label: "Link" },
  { value: "project", label: "Project" },
  { value: "certificate", label: "Certificate" },
  { value: "course", label: "Course" },
  { value: "work", label: "Work example" },
  { value: "note", label: "Note" },
];

function LevelSelect({ id, value, onChange }: { id: string; value: number; onChange: (v: number) => void }) {
  return (
    <Select id={id} value={value} onChange={(e) => onChange(Number(e.target.value))}>
      {LEVEL_LABELS.map((label, i) => (
        <option key={label} value={i}>
          {i} · {label} — {LEVEL_HINTS[i]}
        </option>
      ))}
    </Select>
  );
}

function ConfidenceSelect({ id, value, onChange }: { id: string; value: number; onChange: (v: number) => void }) {
  return (
    <Select id={id} value={value} onChange={(e) => onChange(Number(e.target.value))}>
      {[1, 2, 3, 4, 5].map((c) => (
        <option key={c} value={c}>
          {c} · {CONFIDENCE[c]}
        </option>
      ))}
    </Select>
  );
}

function AddSkillDialog({ open, onOpenChange, existing }: { open: boolean; onOpenChange: (o: boolean) => void; existing: Set<string> }) {
  const catalog = useCatalogSkills();
  const categories = useCategories();
  const [mode, setMode] = useState<"catalog" | "custom">("catalog");
  const [skillId, setSkillId] = useState("");
  const [level, setLevel] = useState(1);
  const [confidence, setConfidence] = useState(3);
  const [name, setName] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [description, setDescription] = useState("");
  const [topics, setTopics] = useState("");
  const available = (catalog.data ?? []).filter((s) => !existing.has(s.id));
  const reset = () => {
    setSkillId("");
    setLevel(1);
    setConfidence(3);
    setName("");
    setDescription("");
    setTopics("");
    onOpenChange(false);
  };
  const add = useAction(
    async () => {
      let id = skillId;
      if (mode === "custom") {
        const created = await api<{ id: string }>("/api/catalog/skills", {
          body: {
            name: name.trim(),
            category_id: categoryId || categories.data?.[0]?.id,
            description: description.trim(),
            topics: topics
              .split(",")
              .map((t) => t.trim())
              .filter(Boolean)
              .slice(0, 12),
          },
        });
        id = created.id;
      }
      return api("/api/me/skills", { body: { skill_id: id, level, confidence } });
    },
    { success: "Skill added to your profile", onSuccess: reset },
  );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    add.mutate(undefined);
  };
  const valid = mode === "catalog" ? Boolean(skillId) : name.trim().length >= 2;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Add a skill" description="Rate it honestly: the gap analysis and roadmap are only as good as this self-assessment.">
        <form onSubmit={submit} className="space-y-4">
          <Tabs value={mode} onValueChange={(v) => setMode(v as "catalog" | "custom")}>
            <TabsList>
              <TabsTrigger value="catalog">From the catalogue</TabsTrigger>
              <TabsTrigger value="custom">Custom skill</TabsTrigger>
            </TabsList>
            <TabsContent value="catalog" className="space-y-4">
              <Field label="Skill" htmlFor="add-skill">
                <Select id="add-skill" value={skillId} onChange={(e) => setSkillId(e.target.value)}>
                  <option value="">Choose a skill…</option>
                  {available.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.category})
                    </option>
                  ))}
                </Select>
              </Field>
            </TabsContent>
            <TabsContent value="custom" className="space-y-4">
              <p className="text-xs text-muted-foreground">Custom skills are private to you and can be used in custom roles.</p>
              <Field label="Name" htmlFor="custom-name">
                <Input id="custom-name" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
              </Field>
              <Field label="Category" htmlFor="custom-category">
                <Select id="custom-category" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
                  {(categories.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Description (optional)" htmlFor="custom-desc">
                <Textarea id="custom-desc" value={description} maxLength={2000} onChange={(e) => setDescription(e.target.value)} />
              </Field>
              <Field label="Topics, comma separated (optional)" htmlFor="custom-topics" hint="Used to build roadmap tasks for this skill.">
                <Input id="custom-topics" value={topics} onChange={(e) => setTopics(e.target.value)} />
              </Field>
            </TabsContent>
          </Tabs>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Your level" htmlFor="add-level">
              <LevelSelect id="add-level" value={level} onChange={setLevel} />
            </Field>
            <Field label="Confidence in that rating" htmlFor="add-conf">
              <ConfidenceSelect id="add-conf" value={confidence} onChange={setConfidence} />
            </Field>
          </div>
          <div className="flex justify-end">
            <Button type="submit" loading={add.isPending} disabled={!valid}>
              Add skill
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function EditSkillDialog({ skill, onClose }: { skill: UserSkill; onClose: () => void }) {
  const [level, setLevel] = useState(skill.level);
  const [confidence, setConfidence] = useState(skill.confidence);
  const [notes, setNotes] = useState(skill.notes ?? "");
  const [practiced, setPracticed] = useState(skill.last_practiced_on ?? "");
  const save = useAction(
    () =>
      api(`/api/me/skills/${skill.id}`, {
        method: "PATCH",
        body: { level, confidence, notes, last_practiced_on: practiced || null },
      }),
    { success: "Skill updated", onSuccess: onClose },
  );
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`Edit ${skill.skill_name}`} description="Changes are kept in your skill history so you can see progress over time.">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(undefined);
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Level" htmlFor="edit-level">
              <LevelSelect id="edit-level" value={level} onChange={setLevel} />
            </Field>
            <Field label="Confidence" htmlFor="edit-conf">
              <ConfidenceSelect id="edit-conf" value={confidence} onChange={setConfidence} />
            </Field>
          </div>
          <Field label="Last practised" htmlFor="edit-practiced">
            <Input id="edit-practiced" type="date" value={practiced} onChange={(e) => setPracticed(e.target.value)} />
          </Field>
          <Field label="Notes" htmlFor="edit-notes">
            <Textarea id="edit-notes" value={notes} maxLength={2000} onChange={(e) => setNotes(e.target.value)} />
          </Field>
          <div className="flex justify-end">
            <Button type="submit" loading={save.isPending}>
              Save
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function EvidenceDialog({ skill, onClose }: { skill: UserSkill; onClose: () => void }) {
  const list = useQuery({ queryKey: ["me", "evidence", skill.skill_id], queryFn: () => api<Evidence[]>(`/api/me/skills/${skill.skill_id}/evidence`) });
  const [kind, setKind] = useState<EvidenceKind>("link");
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [description, setDescription] = useState("");
  const add = useAction(
    () => api(`/api/me/skills/${skill.skill_id}/evidence`, { body: { kind, title: title.trim(), url: url.trim() || null, description } }),
    {
      success: "Evidence recorded",
      onSuccess: () => {
        setTitle("");
        setUrl("");
        setDescription("");
        list.refetch();
      },
    },
  );
  const remove = useAction((id: string) => api(`/api/me/evidence/${id}`, { method: "DELETE" }), { success: "Evidence removed", onSuccess: () => list.refetch() });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent
        className="max-w-2xl"
        title={`Evidence for ${skill.skill_name}`}
        description="Links, certificates or notes that show your skill. SkillPath records them as you enter them; it does not verify them."
      >
        {list.isLoading ? (
          <Spinner />
        ) : list.data?.length ? (
          <ul className="mb-4 divide-y divide-border rounded-lg border border-border">
            {list.data.map((e) => (
              <li key={e.id} className="flex items-start justify-between gap-3 p-3">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-foreground">
                    {e.title} <Badge className="ml-1 capitalize">{e.kind}</Badge>
                  </p>
                  {e.url && safeHref(e.url) && (
                    <a className="mt-0.5 inline-flex items-center gap-1 break-all text-xs text-accent hover:underline" href={safeHref(e.url)} target="_blank" rel="noopener noreferrer nofollow">
                      {e.url} <ExternalLink className="size-3" aria-hidden />
                    </a>
                  )}
                  {e.description && <p className="mt-1 text-xs text-muted-foreground">{e.description}</p>}
                  <p className="mt-1 text-xs text-muted-foreground">Recorded {timeAgo(e.created_at)} · not verified</p>
                </div>
                <Button variant="ghost" size="icon" aria-label={`Remove ${e.title}`} onClick={() => remove.mutate(e.id)}>
                  <Trash2 />
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mb-4 text-sm text-muted-foreground">No evidence yet. Projects you link to this skill in the portfolio and quizzes you pass also count.</p>
        )}
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            add.mutate(undefined);
          }}
        >
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Type" htmlFor="ev-kind">
              <Select id="ev-kind" value={kind} onChange={(e) => setKind(e.target.value as EvidenceKind)}>
                {EVIDENCE_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Title" htmlFor="ev-title" className="sm:col-span-2">
              <Input id="ev-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
            </Field>
          </div>
          <Field label="URL (optional, https)" htmlFor="ev-url">
            <Input id="ev-url" type="url" value={url} maxLength={500} onChange={(e) => setUrl(e.target.value)} placeholder="https://" />
          </Field>
          <Field label="Description (optional)" htmlFor="ev-desc">
            <Textarea id="ev-desc" value={description} maxLength={2000} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <div className="flex justify-end">
            <Button type="submit" loading={add.isPending} disabled={!title.trim()}>
              <Link2 /> Add evidence
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function HistoryTab() {
  const q = useQuery({ queryKey: ["me", "skill-history"], queryFn: () => api<SkillHistory[]>("/api/me/skill-history") });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.refetch} />;
  if (!q.data?.length) return <EmptyState icon={<History />} title="No changes yet" description="Every change to a level or confidence rating is recorded here." />;
  return (
    <Card>
      <Table>
        <thead>
          <tr>
            <th>When</th>
            <th>Skill</th>
            <th>Level</th>
            <th>Confidence</th>
            <th>Source</th>
          </tr>
        </thead>
        <tbody>
          {q.data.map((h) => (
            <tr key={h.id}>
              <td className="whitespace-nowrap text-muted-foreground">{timeAgo(h.created_at)}</td>
              <td className="font-medium text-foreground">{h.skill_name}</td>
              <td>
                {h.old_level === null ? "—" : LEVEL_LABELS[h.old_level]} → <span className="font-medium">{h.new_label}</span>
              </td>
              <td className="tabular-nums">
                {h.old_confidence ?? "—"} → {h.new_confidence ?? "—"}
              </td>
              <td className="capitalize text-muted-foreground">{h.source.replace("_", " ")}</td>
            </tr>
          ))}
        </tbody>
      </Table>
    </Card>
  );
}

export default function Skills() {
  useDocumentTitle("Skill profile");
  const mine = useMySkills();
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<UserSkill | null>(null);
  const [evidenceFor, setEvidenceFor] = useState<UserSkill | null>(null);
  const [removing, setRemoving] = useState<UserSkill | null>(null);
  const [filter, setFilter] = useState("");
  const remove = useAction((s: UserSkill) => api(`/api/me/skills/${s.id}`, { method: "DELETE" }), { success: "Skill removed from your profile", onSuccess: () => setRemoving(null) });
  const existing = useMemo(() => new Set((mine.data ?? []).map((s) => s.skill_id)), [mine.data]);
  const grouped = useMemo(() => {
    const out: Record<string, UserSkill[]> = {};
    for (const s of mine.data ?? []) {
      if (filter && !s.skill_name.toLowerCase().includes(filter.toLowerCase())) continue;
      (out[s.category] ??= []).push(s);
    }
    return Object.entries(out);
  }, [mine.data, filter]);

  return (
    <div>
      <PageHeader
        title="Skill profile"
        description="Your self-assessed skills, confidence, evidence and how they changed over time."
        actions={
          <Button onClick={() => setAdding(true)}>
            <Plus /> Add skill
          </Button>
        }
      />
      <SelfReportedNote className="mb-4" />
      <Tabs defaultValue="skills">
        <TabsList>
          <TabsTrigger value="skills">Skills</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>
        <TabsContent value="skills">
          {mine.isLoading ? (
            <Spinner />
          ) : mine.isError ? (
            <ErrorState error={mine.error} retry={mine.refetch} />
          ) : !mine.data?.length ? (
            <EmptyState
              icon={<ListChecks />}
              title="Your skill profile is empty"
              description="Add the skills you already have, even at beginner level. The gap analysis compares them with your target role."
              action={<Button onClick={() => setAdding(true)}>Add your first skill</Button>}
            />
          ) : (
            <div className="space-y-4">
              <Input className="max-w-xs" placeholder="Filter skills" aria-label="Filter skills" value={filter} onChange={(e) => setFilter(e.target.value)} />
              {grouped.map(([category, items]) => (
                <Card key={category}>
                  <h2 className="border-b border-border px-4 py-3 text-sm font-semibold text-foreground">{category}</h2>
                  <ul className="divide-y divide-border">
                    {items.map((s) => (
                      <li key={s.id} className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                        <div className="min-w-0">
                          <p className="text-sm font-medium text-foreground">
                            {s.skill_name} {s.is_custom_skill && <Badge className="ml-1">Custom</Badge>}
                          </p>
                          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                            <LevelMeter level={s.level} />
                            <span>Confidence {s.confidence}/5</span>
                            <span>{s.evidence_count} evidence</span>
                            {s.last_practiced_on && <span>Practised {formatDay(s.last_practiced_on)}</span>}
                          </div>
                          {s.notes && <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">{s.notes}</p>}
                        </div>
                        <div className="flex shrink-0 gap-1">
                          <Button size="sm" variant="outline" onClick={() => setEvidenceFor(s)}>
                            <Link2 /> Evidence
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setEditing(s)} aria-label={`Edit ${s.skill_name}`}>
                            <Pencil />
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setRemoving(s)} aria-label={`Remove ${s.skill_name}`}>
                            <Trash2 />
                          </Button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>
        <TabsContent value="history">
          <HistoryTab />
        </TabsContent>
      </Tabs>
      <AddSkillDialog open={adding} onOpenChange={setAdding} existing={existing} />
      {editing && <EditSkillDialog skill={editing} onClose={() => setEditing(null)} />}
      {evidenceFor && <EvidenceDialog skill={evidenceFor} onClose={() => setEvidenceFor(null)} />}
      <ConfirmDialog
        open={Boolean(removing)}
        onOpenChange={(o) => !o && setRemoving(null)}
        title={`Remove ${removing?.skill_name ?? "skill"}?`}
        description="The skill leaves your profile and the gap analysis treats it as missing. Its history and any evidence you recorded are kept; add the skill again to use them."
        confirmLabel="Remove"
        loading={remove.isPending}
        onConfirm={() => removing && remove.mutate(removing)}
      />
    </div>
  );
}
