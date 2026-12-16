import { Loader2 } from "lucide-react";
import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router";
import AppShell from "@/components/AppShell";
import { useAuth } from "@/lib/auth";
import { LoginPage, RegisterPage } from "@/pages/Auth";
import Landing from "@/pages/Landing";
import NotFound from "@/pages/NotFound";

const Onboarding = lazy(() => import("@/pages/Onboarding"));
const Dashboard = lazy(() => import("@/pages/Dashboard"));
const Skills = lazy(() => import("@/pages/Skills"));
const Careers = lazy(() => import("@/pages/Careers"));
const RolePage = lazy(() => import("@/pages/Role"));
const GapPage = lazy(() => import("@/pages/Gap"));
const Roadmaps = lazy(() => import("@/pages/Roadmaps"));
const RoadmapPage = lazy(() => import("@/pages/Roadmap"));
const Tutor = lazy(() => import("@/pages/Tutor"));
const Quizzes = lazy(() => import("@/pages/Quizzes"));
const QuizPage = lazy(() => import("@/pages/Quiz"));
const Portfolio = lazy(() => import("@/pages/Portfolio"));
const AnalyticsPage = lazy(() => import("@/pages/Analytics"));
const Settings = lazy(() => import("@/pages/Settings"));

function FullPageSpinner() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center" role="status" aria-label="Loading">
      <Loader2 className="size-6 animate-spin text-muted-foreground" />
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <FullPageSpinner />;
  if (status === "anonymous") return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  return <>{children}</>;
}

function GuestOnly({ children }: { children: ReactNode }) {
  const { status, profile } = useAuth();
  if (status === "loading") return <FullPageSpinner />;
  // New accounts go straight to onboarding; everyone else to the dashboard.
  if (status === "authenticated") return <Navigate to={profile && !profile.onboarding_completed ? "/onboarding" : "/app"} replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Suspense fallback={<FullPageSpinner />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<GuestOnly><LoginPage /></GuestOnly>} />
        <Route path="/register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
        <Route path="/onboarding" element={<RequireAuth><Onboarding /></RequireAuth>} />
        <Route
          path="/app"
          element={
            <RequireAuth>
              <AppShell />
            </RequireAuth>
          }
        >
          <Route index element={<Dashboard />} />
          <Route path="skills" element={<Skills />} />
          <Route path="careers" element={<Careers />} />
          <Route path="careers/:roleId" element={<RolePage />} />
          <Route path="gap" element={<GapPage />} />
          <Route path="roadmaps" element={<Roadmaps />} />
          <Route path="roadmaps/:roadmapId" element={<RoadmapPage />} />
          <Route path="tutor" element={<Tutor />} />
          <Route path="quizzes" element={<Quizzes />} />
          <Route path="quizzes/:quizId" element={<QuizPage />} />
          <Route path="portfolio" element={<Portfolio />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<NotFound inApp />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
