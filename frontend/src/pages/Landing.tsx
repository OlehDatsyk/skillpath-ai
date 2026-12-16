import { Bot, ClipboardCheck, FolderGit2, Gauge, Lock, Map } from "lucide-react";
import { Link } from "react-router";
import { Logo } from "@/components/AppShell";
import { NoGuaranteeNote } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth";
import { useDocumentTitle, usePublicConfig } from "@/lib/hooks";

const FEATURES = [
  { icon: Gauge, title: "Explainable skill gap", text: "Compare your self-assessed skills with a curated role profile. Every number shows how it was calculated." },
  { icon: Map, title: "A roadmap that fits your week", text: "Phases, weekly goals, exercises, mini-projects, revision and checkpoints, scheduled around the hours you actually have." },
  { icon: ClipboardCheck, title: "Quizzes with explanations", text: "Multiple choice, short answer and practical tasks. Scores are tracked; questions you flag stop counting." },
  { icon: Bot, title: "Optional AI tutor", text: "Explanations, exercises and answer reviews at your level. Works without AI keys using built-in content." },
  { icon: FolderGit2, title: "Project portfolio", text: "Record projects, link repositories and upload evidence. Links are recorded as you entered them, never claimed as verified." },
  { icon: Lock, title: "Private by default", text: "Your profile and progress are visible only to you. Export everything or delete your account at any time." },
];

export default function Landing() {
  useDocumentTitle(undefined);
  const { status } = useAuth();
  const config = usePublicConfig();
  const signedIn = status === "authenticated";
  return (
    <div className="min-h-screen bg-background">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
        <Logo />
        <nav className="flex items-center gap-2" aria-label="Account">
          {signedIn ? (
            <Button asChild>
              <Link to="/app">Open dashboard</Link>
            </Button>
          ) : (
            <>
              <Button variant="ghost" asChild>
                <Link to="/login">Sign in</Link>
              </Button>
              {config.data?.registration_enabled !== false && (
                <Button asChild>
                  <Link to="/register">Create account</Link>
                </Button>
              )}
            </>
          )}
        </nav>
      </header>
      <main>
        <section className="mx-auto max-w-4xl px-4 pb-12 pt-12 text-center sm:px-6 sm:pt-20">
          <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-5xl">Plan your path into a tech role, one honest step at a time.</h1>
          <p className="mx-auto mt-5 max-w-2xl text-base text-muted-foreground sm:text-lg">
            SkillPath AI turns your career goal, current skills and available time into a personalised learning roadmap. It shows what you already have, what is missing
            and why, then helps you practise and track real progress.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Button size="lg" asChild>
              <Link to={signedIn ? "/app" : "/register"}>{signedIn ? "Continue learning" : "Start for free"}</Link>
            </Button>
            {!signedIn && (
              <Button size="lg" variant="outline" asChild>
                <Link to="/login">I already have an account</Link>
              </Button>
            )}
          </div>
          <NoGuaranteeNote className="mx-auto mt-6 max-w-2xl justify-center text-left" />
        </section>
        <section className="mx-auto grid max-w-6xl gap-4 px-4 pb-20 sm:grid-cols-2 sm:px-6 lg:grid-cols-3" aria-label="Features">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <Card key={title} className="p-5">
              <div className="mb-3 inline-flex rounded-lg bg-accent/10 p-2 text-accent">
                <Icon className="size-5" aria-hidden />
              </div>
              <h2 className="font-semibold text-foreground">{title}</h2>
              <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            </Card>
          ))}
        </section>
      </main>
      <footer className="border-t border-border py-6 text-center text-xs text-muted-foreground">
        SkillPath AI · open source (MIT) · role profiles are reference information, not job descriptions or promises of employment or salary.
      </footer>
    </div>
  );
}
