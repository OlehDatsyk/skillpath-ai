import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink, Gauge, Map, Pencil, Target, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ErrorState, LevelMeter, NoGuaranteeNote, Spinner, Table } from "@/components/common";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/overlay";
import { Alert, Badge, Card, CardContent, CardHeader, CardTitle, PageHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useCatalogSkills, useDocumentTitle, useMySkills } from "@/lib/hooks";
import type { RoleDetail } from "@/lib/types";
import { safeHref } from "@/lib/utils";
import { RoleEditorDialog } from "./Careers";

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="list-disc space-y-1 pl-5 text-sm text-foreground/90">
          {items.map((i) => (
            <li key={i}>{i}</li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export default function RolePage() {
  const { roleId } = useParams();
  const navigate = useNavigate();
  const { profile, reload } = useAuth();
  const q = useQuery({ queryKey: ["catalog", "role", roleId], queryFn: () => api<RoleDetail>(`/api/catalog/roles/${roleId}`) });
  const mine = useMySkills();
  const skills = useCatalogSkills();
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  useDocumentTitle(q.data?.title ?? "Role");
  const setTarget = useAction(() => api("/api/profile", { method: "PUT", body: { target_role_id: roleId } }), {
    success: "Target role updated",
    onSuccess: () => void reload(),
  });
  const remove = useAction(() => api(`/api/catalog/roles/${roleId}`, { method: "DELETE" }), {
    success: "Custom role deleted",
    onSuccess: () => {
      void reload();
      navigate("/app/careers");
    },
  });

  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.refetch} />;
  const role = q.data!;
  const levels = Object.fromEntries((mine.data ?? []).map((s) => [s.skill_id, s.level]));
  const refs = Object.fromEntries((skills.data ?? []).map((s) => [s.id, s.references]));
  const isTarget = profile?.target_role_id === role.id;

  return (
    <div className="space-y-6">
      <Link to="/app/careers" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" aria-hidden /> Career explorer
      </Link>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            {role.title} {role.is_custom ? <Badge>Custom role</Badge> : <Badge tone="blue">Curated reference</Badge>}
            {isTarget && (
              <Badge tone="green">
                <Target aria-hidden /> Your target
              </Badge>
            )}
          </span>
        }
        description={role.summary}
        actions={
          <>
            {role.is_custom && (
              <>
                <Button variant="outline" onClick={() => setEditing(true)}>
                  <Pencil /> Edit
                </Button>
                <Button variant="outline" onClick={() => setDeleting(true)}>
                  <Trash2 /> Delete
                </Button>
              </>
            )}
            {isTarget ? (
              <>
                <Button variant="outline" asChild>
                  <Link to="/app/gap">
                    <Gauge /> My gap
                  </Link>
                </Button>
                <Button asChild>
                  <Link to="/app/roadmaps?new=1">
                    <Map /> Build roadmap
                  </Link>
                </Button>
              </>
            ) : (
              <Button onClick={() => setTarget.mutate(undefined)} loading={setTarget.isPending}>
                <Target /> Set as target role
              </Button>
            )}
          </>
        }
      />
      <Alert tone="info">{role.reference_note || "Reference information only: not a job description, certification standard, or promise of employment or salary."}</Alert>
      {role.description && <p className="max-w-3xl whitespace-pre-line text-sm text-foreground/90">{role.description}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Skills in this profile</CardTitle>
        </CardHeader>
        <Table>
          <thead>
            <tr>
              <th>Skill</th>
              <th>Importance</th>
              <th>Profile asks for</th>
              <th>You (self-assessed)</th>
              <th>Official docs</th>
            </tr>
          </thead>
          <tbody>
            {role.requirements.map((r) => (
              <tr key={r.skill_id}>
                <td>
                  <span className="font-medium text-foreground">{r.skill_name}</span>
                  <span className="block text-xs text-muted-foreground">{r.category}</span>
                </td>
                <td>
                  <Badge tone={r.importance === "core" ? "indigo" : "neutral"} className="capitalize">
                    {r.importance}
                  </Badge>
                </td>
                <td>
                  <LevelMeter level={r.required_level} />
                </td>
                <td>
                  <LevelMeter level={levels[r.skill_id] ?? 0} required={r.required_level} />
                </td>
                <td>
                  {(refs[r.skill_id] ?? []).slice(0, 2).map((ref) => (
                    <a key={ref.url} href={safeHref(ref.url)} target="_blank" rel="noopener noreferrer" className="mr-2 inline-flex items-center gap-0.5 text-xs text-accent hover:underline">
                      {ref.title} <ExternalLink className="size-3" aria-hidden />
                    </a>
                  ))}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>

      <div className="grid gap-6 md:grid-cols-3">
        <List title="Typical responsibilities" items={role.responsibilities} />
        <List title="Learning areas" items={role.learning_areas} />
        <List title="Example projects" items={role.example_projects} />
      </div>
      <NoGuaranteeNote />
      {editing && <RoleEditorDialog open={editing} onOpenChange={setEditing} role={role} />}
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete ${role.title}?`}
        description="The custom role is removed. Roadmaps built from it keep their tasks and progress but can no longer be regenerated."
        loading={remove.isPending}
        onConfirm={() => remove.mutate(undefined)}
      />
    </div>
  );
}
