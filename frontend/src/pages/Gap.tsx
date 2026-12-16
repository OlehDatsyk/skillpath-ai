import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Gauge, Info, Map } from "lucide-react";
import { Fragment, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { ErrorState, GapStatusBadge, LevelMeter, NoGuaranteeNote, SelfReportedNote, Spinner, Stat, Table } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, PageHeader, Progress, Select } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useDocumentTitle, useRoles } from "@/lib/hooks";
import type { Gap, GapItem, GapStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const BAND_TONE = { high: "red", medium: "amber", low: "blue", none: "neutral" } as const;

function evidenceText(item: GapItem): string {
  const e = item.evidence;
  const parts = [];
  if (e.projects) parts.push(`${e.projects} project${e.projects > 1 ? "s" : ""}`);
  if (e.links) parts.push(`${e.links} link${e.links > 1 ? "s" : ""}`);
  if (e.quizzes_passed) parts.push(`${e.quizzes_passed} quiz pass${e.quizzes_passed > 1 ? "es" : ""}`);
  return parts.length ? parts.join(", ") : "None recorded";
}

function ItemsTable({ items, title }: { items: GapItem[]; title: string }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!items.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <Table>
        <thead>
          <tr>
            <th>Skill</th>
            <th>You → required</th>
            <th>Status</th>
            <th>Priority</th>
            <th>Evidence</th>
            <th className="text-right">Est. hours</th>
            <th>
              <span className="sr-only">Details</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <Fragment key={i.skill_id}>
              <tr>
                <td>
                  <span className="font-medium text-foreground">{i.skill_name}</span>
                  <span className="block text-xs text-muted-foreground">{i.category}</span>
                </td>
                <td>
                  <LevelMeter level={i.current_level} required={i.required_level} />
                  <span className="block text-xs text-muted-foreground">
                    Required: {i.required_label} · coverage {Math.round(i.coverage * 100)}%
                  </span>
                </td>
                <td>
                  <GapStatusBadge status={i.status} />
                  {i.low_confidence && (
                    <Badge tone="amber" className="ml-1">
                      Low confidence
                    </Badge>
                  )}
                </td>
                <td>
                  <Badge tone={BAND_TONE[i.priority_band]} className="capitalize" title={`Priority score ${i.priority}`}>
                    {i.priority_band === "none" ? "—" : i.priority_band}
                  </Badge>
                </td>
                <td className="text-xs text-muted-foreground">{evidenceText(i)}</td>
                <td className="text-right tabular-nums">{i.estimated_hours || "—"}</td>
                <td>
                  <Button variant="ghost" size="sm" aria-expanded={open === i.skill_id} aria-label={`Why: ${i.skill_name}`} onClick={() => setOpen(open === i.skill_id ? null : i.skill_id)}>
                    <ChevronDown className={cn("transition-transform", open === i.skill_id && "rotate-180")} /> Why
                  </Button>
                </td>
              </tr>
              {open === i.skill_id && (
                <tr>
                  <td colSpan={7} className="bg-muted/50">
                    <ul className="list-disc space-y-0.5 pl-5 text-xs text-foreground/80">
                      {i.reasons.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                      <li>
                        Weight {i.weight} · priority score {i.priority} · confidence {i.confidence ?? "—"}/5
                        {i.evidence.best_quiz_percent !== null && ` · best quiz ${Math.round(i.evidence.best_quiz_percent)}%`}
                      </li>
                    </ul>
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </Table>
    </Card>
  );
}

const ORDER: GapStatus[] = ["demonstrated", "self_reported", "needs_improvement", "missing"];
const COUNT_LABEL: Record<GapStatus, string> = {
  demonstrated: "Demonstrated",
  self_reported: "Self-reported only",
  needs_improvement: "Needs improvement",
  missing: "Missing",
};

export default function GapPage() {
  useDocumentTitle("Gap analysis");
  const { profile } = useAuth();
  const roles = useRoles();
  const [params, setParams] = useSearchParams();
  const roleId = params.get("role") || profile?.target_role_id || "";
  const q = useQuery({
    queryKey: ["gap", roleId],
    queryFn: () => api<Gap>(`/api/gap${roleId ? `?role_id=${roleId}` : ""}`),
    enabled: Boolean(roleId),
  });

  const picker = (
    <Select className="w-64" aria-label="Role to analyse" value={roleId} onChange={(e) => setParams(e.target.value ? { role: e.target.value } : {})}>
      <option value="">Choose a role…</option>
      {(roles.data ?? []).map((r) => (
        <option key={r.id} value={r.id}>
          {r.title}
          {r.id === profile?.target_role_id ? " (target)" : ""}
        </option>
      ))}
    </Select>
  );

  if (!roleId)
    return (
      <div>
        <PageHeader title="Gap analysis" actions={picker} />
        <EmptyState
          icon={<Gauge />}
          title="Choose a role to analyse"
          description="Set a target role in the career explorer, or pick any role above to see how your skill profile compares."
          action={
            <Button asChild>
              <Link to="/app/careers">Explore careers</Link>
            </Button>
          }
        />
      </div>
    );
  if (q.isLoading) return <Spinner />;
  if (q.isError) return q.error instanceof ApiError && q.error.status === 404 ? <ErrorState error={q.error} /> : <ErrorState error={q.error} retry={q.refetch} />;
  const g = q.data!;
  const core = g.items.filter((i) => i.importance === "core");
  const optional = g.items.filter((i) => i.importance === "optional");
  const coreTotal = core.length || 1;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Gap analysis: ${g.role.title}`}
        description="How your self-assessed skill profile compares with this role profile, and what to learn first."
        actions={
          <>
            {picker}
            <Button asChild>
              <Link to={`/app/roadmaps?new=1&role=${g.role.id}`}>
                <Map /> Build roadmap
              </Link>
            </Button>
          </>
        }
      />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Core readiness" value={`${Math.round(g.readiness_percent)}%`} hint="Weighted coverage of core skills (self-assessed)" />
        <Stat label="Backed by evidence" value={`${Math.round(g.evidence_backed_percent)}%`} hint="Counting only requirements with recorded evidence" />
        <Stat label="Optional coverage" value={g.optional_coverage_percent === null ? "—" : `${Math.round(g.optional_coverage_percent)}%`} hint="Never lowers readiness" />
        <Stat label="Estimated core hours" value={g.estimated_hours_core} hint={`+${g.estimated_hours_optional} h for optional skills · planning estimate`} />
      </div>

      <Card className="p-4">
        <p className="mb-3 text-sm font-medium text-foreground">Core requirements by status</p>
        <div className="grid gap-3 sm:grid-cols-4">
          {ORDER.map((s) => (
            <div key={s}>
              <div className="flex items-center justify-between text-sm">
                <GapStatusBadge status={s} />
                <span className="tabular-nums text-foreground">
                  {g.core_counts[s]} / {core.length}
                </span>
              </div>
              <Progress
                className="mt-2"
                value={g.core_counts[s] / coreTotal}
                tone={s === "demonstrated" ? "green" : s === "missing" ? "red" : s === "needs_improvement" ? "amber" : "indigo"}
                label={`${COUNT_LABEL[s]}: ${g.core_counts[s]} of ${core.length}`}
              />
            </div>
          ))}
        </div>
      </Card>

      {g.priorities.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Learn these first</CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="grid gap-3 sm:grid-cols-2">
              {g.priorities.map((p, idx) => (
                <li key={p.skill_id} className="flex items-start gap-3 rounded-lg border border-border p-3">
                  <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-accent/10 text-xs font-semibold text-accent">{idx + 1}</span>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-foreground">
                      {p.skill_name} <span className="text-xs font-normal text-muted-foreground">({p.importance})</span>
                    </p>
                    <p className="text-xs text-muted-foreground">{p.reasons[0]}</p>
                  </div>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      )}

      <ItemsTable title="Core skills" items={core} />
      <ItemsTable title="Optional skills" items={optional} />

      {g.strengths.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Other strengths</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {g.strengths.map((s) => (
              <Badge key={s.skill_id} tone="green">
                {s.skill_name} · {s.label}
              </Badge>
            ))}
          </CardContent>
        </Card>
      )}

      <Card>
        <details>
          <summary className="flex cursor-pointer items-center gap-2 p-4 text-sm font-semibold text-foreground">
            <Info className="size-4 text-accent" aria-hidden /> How this is calculated
          </summary>
          <ul className="list-disc space-y-1 px-9 pb-4 text-sm text-foreground/80">
            {g.method.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        </details>
      </Card>
      <SelfReportedNote />
      <NoGuaranteeNote>{g.disclaimer}</NoGuaranteeNote>
    </div>
  );
}
