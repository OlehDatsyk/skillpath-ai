import { Download, KeyRound, ShieldCheck, Trash2, User } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { ChipToggle, ErrorState, Spinner } from "@/components/common";
import { DAYS, EXPERIENCE, EXPLANATION, FORMATS } from "@/components/profileOptions";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Alert, Card, CardContent, CardDescription, CardHeader, CardTitle, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api, downloadFile, errorMessage, setAccessToken } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useDocumentTitle, useMeta, useProfile, useRoles } from "@/lib/hooks";
import type { Profile } from "@/lib/types";
import { passwordProblems } from "./Auth";
import { toggle } from "./Onboarding";

function AccountCard() {
  const { user, reload } = useAuth();
  const [name, setName] = useState(user?.full_name ?? "");
  const save = useAction(() => api("/api/auth/me", { method: "PATCH", body: { full_name: name } }), { success: "Name saved", onSuccess: () => void reload() });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Account</CardTitle>
        <CardDescription>Signed in as {user?.email}.</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="flex max-w-md items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(undefined);
          }}
        >
          <Field label="Display name" htmlFor="full-name" className="flex-1">
            <Input id="full-name" value={name} maxLength={200} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Button type="submit" loading={save.isPending}>
            Save
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function PreferencesCard() {
  const q = useProfile();
  const roles = useRoles();
  const { reload } = useAuth();
  const [p, setP] = useState<Profile | null>(null);
  useEffect(() => {
    if (q.data && !p) setP(q.data.profile);
  }, [q.data, p]);
  const save = useAction(
    () =>
      api("/api/profile", {
        method: "PUT",
        body: {
          experience_level: p!.experience_level,
          current_role: p!.current_role ?? "",
          experience_summary: p!.experience_summary ?? "",
          interests: p!.interests,
          career_goal: p!.career_goal ?? "",
          target_role_id: p!.target_role_id || null,
          clear_target_role: !p!.target_role_id,
          weekly_hours: p!.weekly_hours,
          study_days: p!.study_days,
          preferred_formats: p!.preferred_formats,
          target_weeks: p!.target_weeks,
          explanation_level: p!.explanation_level,
        },
      }),
    { success: "Preferences saved", onSuccess: () => void reload() },
  );
  if (q.isLoading || !p) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} retry={q.refetch} />;
  const set = (patch: Partial<Profile>) => setP({ ...p, ...patch });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate(undefined);
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>Learning preferences</CardTitle>
        <CardDescription>
          Used for gap analysis defaults, roadmap scheduling and tutor explanations. Existing roadmaps keep their own weekly hours.{" "}
          <Link className="text-accent hover:underline" to="/onboarding">
            Redo onboarding
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Experience" htmlFor="pref-exp">
              <Select id="pref-exp" value={p.experience_level ?? "new"} onChange={(e) => set({ experience_level: e.target.value as Profile["experience_level"] })}>
                {EXPERIENCE.map((x) => (
                  <option key={x.value} value={x.value}>
                    {x.label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Current role or situation" htmlFor="pref-role">
              <Input id="pref-role" value={p.current_role ?? ""} maxLength={160} onChange={(e) => set({ current_role: e.target.value })} />
            </Field>
          </div>
          <Field label="Target role" htmlFor="pref-target">
            <Select id="pref-target" value={p.target_role_id ?? ""} onChange={(e) => set({ target_role_id: e.target.value || null })}>
              <option value="">None</option>
              {(roles.data ?? []).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Career goal" htmlFor="pref-goal">
            <Textarea id="pref-goal" value={p.career_goal ?? ""} maxLength={2000} onChange={(e) => set({ career_goal: e.target.value })} />
          </Field>
          <Field label="Interests (comma separated)" htmlFor="pref-interests">
            <Input
              id="pref-interests"
              value={p.interests.join(", ")}
              onChange={(e) =>
                set({
                  interests: e.target.value
                    .split(",")
                    .map((x) => x.trimStart())
                    .slice(0, 12),
                })
              }
            />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Hours per week" htmlFor="pref-hours">
              <Input id="pref-hours" type="number" min={0.5} max={60} step={0.5} value={p.weekly_hours ?? 5} onChange={(e) => set({ weekly_hours: Number(e.target.value) })} />
            </Field>
            <Field label="Timeframe (weeks)" htmlFor="pref-weeks">
              <Input id="pref-weeks" type="number" min={1} max={156} value={p.target_weeks ?? 16} onChange={(e) => set({ target_weeks: Number(e.target.value) })} />
            </Field>
          </div>
          <div>
            <p className="mb-2 text-sm font-medium text-foreground/80">Study days</p>
            <div className="flex flex-wrap gap-2">
              {DAYS.map((d) => (
                <ChipToggle key={d.value} selected={p.study_days.includes(d.value)} onClick={() => set({ study_days: toggle(p.study_days, d.value) })}>
                  {d.label}
                </ChipToggle>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-2 text-sm font-medium text-foreground/80">Preferred formats</p>
            <div className="flex flex-wrap gap-2">
              {FORMATS.map((f) => (
                <ChipToggle key={f.value} selected={p.preferred_formats.includes(f.value)} onClick={() => set({ preferred_formats: toggle(p.preferred_formats, f.value) })}>
                  {f.label}
                </ChipToggle>
              ))}
            </div>
          </div>
          <Field label="Explanation level" htmlFor="pref-level">
            <Select id="pref-level" value={p.explanation_level ?? "beginner"} onChange={(e) => set({ explanation_level: e.target.value as Profile["explanation_level"] })}>
              {EXPLANATION.map((x) => (
                <option key={x.value} value={x.value}>
                  {x.label} — {x.hint}
                </option>
              ))}
            </Select>
          </Field>
          <Button type="submit" loading={save.isPending} disabled={!(p.weekly_hours >= 0.5 && p.weekly_hours <= 60) || !(p.target_weeks >= 1 && p.target_weeks <= 156)}>
            Save preferences
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function PasswordCard() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [pending, setPending] = useState(false);
  const problems = passwordProblems(next);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setPending(true);
    try {
      const t = await api<{ access_token: string }>("/api/auth/change-password", { body: { current_password: current, new_password: next } });
      setAccessToken(t.access_token);
      setCurrent("");
      setNext("");
      toast.success("Password changed. Other sessions were signed out.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setPending(false);
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>Password</CardTitle>
        <CardDescription>Changing it signs out every other session.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="max-w-md space-y-4">
          <Field label="Current password" htmlFor="pw-current">
            <Input id="pw-current" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
          </Field>
          <Field label="New password" htmlFor="pw-new" hint="At least 10 characters with 3 of: lowercase, uppercase, digit, symbol." error={next && problems.length ? `Needs ${problems.join(" and ")}.` : null}>
            <Input id="pw-new" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
          </Field>
          <Button type="submit" loading={pending} disabled={!current || !next || problems.length > 0}>
            <KeyRound /> Change password
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function AICard() {
  const meta = useMeta();
  if (!meta.data) return <Spinner />;
  const ai = meta.data.ai;
  return (
    <Card>
      <CardHeader>
        <CardTitle>AI features</CardTitle>
        <CardDescription>AI is configured by whoever runs this server, through environment variables. Keys are never shown in the app.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        {ai.configured ? (
          <Alert tone="success">
            Using <strong>{ai.provider}</strong> ({ai.model}). Up to {ai.requests_per_day} AI requests per learner per day.
          </Alert>
        ) : (
          <Alert tone="warning">{ai.message} Everything still works with built-in content, the question bank and rule-based planning.</Alert>
        )}
        <p className="text-muted-foreground">
          Only when you choose an AI option, the provider receives the text needed for that request: your question or answer, the skill and level, for roadmaps the skill names,
          gaps and weekly hours, and for an AI portfolio summary your project titles, skills and descriptions. Never your email, password, name or uploaded files.
        </p>
      </CardContent>
    </Card>
  );
}

function DataCard() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [exporting, setExporting] = useState(false);
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const [deleting, setDeleting] = useState(false);
  const doExport = async () => {
    setExporting(true);
    try {
      await downloadFile("/api/account/export", "skillpath-export.json");
      toast.success("Export downloaded");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setExporting(false);
    }
  };
  const doDelete = async (e: FormEvent) => {
    e.preventDefault();
    setDeleting(true);
    try {
      await api("/api/auth/delete-account", { body: { password } });
      await logout();
      toast.success("Your account and all its data were deleted");
      navigate("/", { replace: true });
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setDeleting(false);
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>Your data</CardTitle>
        <CardDescription>Your learning profile and progress are private: only you can see them. There are no public profiles.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <Button variant="outline" onClick={doExport} loading={exporting}>
            <Download /> Export all my data (JSON)
          </Button>
          <p className="mt-1 text-xs text-muted-foreground">Profile, skills, history, evidence, roadmaps, quizzes, tutor history, projects and study sessions. Uploaded file contents are listed by name and checksum.</p>
        </div>
        <div className="border-t border-border pt-4">
          <Button variant="destructive" onClick={() => setOpen(true)}>
            <Trash2 /> Delete my account
          </Button>
          <p className="mt-1 text-xs text-muted-foreground">Permanently deletes your account and everything in it. This cannot be undone.</p>
        </div>
      </CardContent>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="Delete your account?" description="Everything is permanently deleted: profile, skills, roadmaps, quizzes, tutor history, projects and uploaded files. Export first if you want a copy.">
          <form onSubmit={doDelete} className="space-y-4">
            <Field label="Your password" htmlFor="del-pw">
              <Input id="del-pw" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <Field label='Type "DELETE" to confirm' htmlFor="del-confirm">
              <Input id="del-confirm" value={confirmText} onChange={(e) => setConfirmText(e.target.value)} />
            </Field>
            <div className="flex justify-end">
              <Button type="submit" variant="destructive" loading={deleting} disabled={!password || confirmText !== "DELETE"}>
                Permanently delete
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

export default function Settings() {
  useDocumentTitle("Settings");
  return (
    <div>
      <PageHeader title="Settings" />
      <Tabs defaultValue="profile">
        <TabsList>
          <TabsTrigger value="profile">
            <User /> Profile
          </TabsTrigger>
          <TabsTrigger value="security">
            <KeyRound /> Security
          </TabsTrigger>
          <TabsTrigger value="privacy">
            <ShieldCheck /> Privacy & AI
          </TabsTrigger>
        </TabsList>
        <TabsContent value="profile" className="space-y-6">
          <AccountCard />
          <PreferencesCard />
        </TabsContent>
        <TabsContent value="security">
          <PasswordCard />
        </TabsContent>
        <TabsContent value="privacy" className="space-y-6">
          <AICard />
          <DataCard />
        </TabsContent>
      </Tabs>
    </div>
  );
}
