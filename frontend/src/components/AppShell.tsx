import {
  BarChart3,
  Bot,
  Briefcase,
  Check,
  ClipboardCheck,
  FolderGit2,
  Gauge,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Map,
  Menu,
  Monitor,
  Moon,
  Settings,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/overlay";
import { Alert } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth";
import { setTheme, storedTheme, type Theme } from "@/lib/theme";
import { cn } from "@/lib/utils";

const NAV = [
  {
    section: "Plan",
    items: [
      { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
      { to: "/app/skills", label: "Skill profile", icon: ListChecks },
      { to: "/app/careers", label: "Career explorer", icon: Briefcase },
      { to: "/app/gap", label: "Gap analysis", icon: Gauge },
      { to: "/app/roadmaps", label: "Roadmaps", icon: Map },
    ],
  },
  {
    section: "Learn",
    items: [
      { to: "/app/tutor", label: "AI tutor", icon: Bot },
      { to: "/app/quizzes", label: "Quiz centre", icon: ClipboardCheck },
      { to: "/app/portfolio", label: "Portfolio", icon: FolderGit2 },
      { to: "/app/analytics", label: "Progress", icon: BarChart3 },
    ],
  },
];

export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-semibold text-foreground", className)}>
      <img src="/favicon.svg" alt="" className="size-7" />
      SkillPath AI
    </span>
  );
}

const THEMES: { value: Theme; label: string; icon: typeof Sun }[] = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "Same as system", icon: Monitor },
];

function UserMenu() {
  const [theme, setCurrent] = useState<Theme>(storedTheme);
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-sm hover:bg-muted" aria-label="Account menu">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-muted text-sm font-semibold text-foreground/80">
            {(user?.full_name || user?.email || "?").slice(0, 1).toUpperCase()}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate font-medium text-foreground">{user?.full_name || "Account"}</span>
            <span className="block truncate text-xs text-muted-foreground">{user?.email}</span>
          </span>
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top" className="w-56">
        <DropdownMenuItem onSelect={() => navigate("/app/settings")}>
          <Settings /> Settings
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuLabel>Appearance</DropdownMenuLabel>
        {THEMES.map(({ value, label, icon: Icon }) => (
          <DropdownMenuItem
            key={value}
            onSelect={() => {
              setTheme(value);
              setCurrent(value);
            }}
          >
            <Icon /> <span className="flex-1">{label}</span>
            {theme === value && <Check aria-label="selected" />}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onSelect={async () => {
            await logout();
            navigate("/login");
          }}
        >
          <LogOut /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

const linkClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
    isActive ? "bg-accent/10 text-accent" : "text-foreground/80 hover:bg-muted hover:text-foreground",
  );

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col gap-4 p-4">
      <Link to="/app" onClick={onNavigate} className="px-1">
        <Logo />
      </Link>
      <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto" aria-label="Main">
        {NAV.map((group) => (
          <div key={group.section} className="mb-2">
            <p className="px-3 pb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">{group.section}</p>
            {group.items.map(({ to, label, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} onClick={onNavigate} className={linkClass}>
                <Icon className="size-4" aria-hidden /> {label}
              </NavLink>
            ))}
          </div>
        ))}
        <div className="mt-auto border-t border-border pt-3">
          <NavLink to="/app/settings" onClick={onNavigate} className={linkClass}>
            <Settings className="size-4" aria-hidden /> Settings
          </NavLink>
        </div>
      </nav>
      <UserMenu />
    </div>
  );
}

function OnboardingBanner() {
  const { profile } = useAuth();
  if (!profile || profile.onboarding_completed) return null;
  return (
    <Alert tone="info" className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <span>
        <Sparkles className="mr-1 inline size-4 text-accent" aria-hidden />
        Finish the short onboarding so SkillPath can plan around your goal, time and preferred way of learning.
      </span>
      <Button asChild size="sm">
        <Link to="/onboarding">Start onboarding</Link>
      </Button>
    </Alert>
  );
}

export default function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  return (
    <div className="min-h-screen bg-background">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 border-r border-border bg-card lg:block">
        <Sidebar />
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button className="absolute inset-0 bg-black/50" aria-label="Close menu" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-card shadow-xl">
            <button
              className="absolute right-3 top-4 rounded-md p-1 text-muted-foreground hover:bg-muted"
              onClick={() => setMobileOpen(false)}
              aria-label="Close menu"
            >
              <X className="size-5" />
            </button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}
      <div className="lg:pl-60">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-border bg-card/90 px-4 backdrop-blur lg:hidden">
          <Button variant="ghost" size="icon" onClick={() => setMobileOpen(true)} aria-label="Open menu">
            <Menu />
          </Button>
          <Logo />
        </header>
        <main id="main" className="mx-auto w-full max-w-[84rem] px-4 py-6 sm:px-6 lg:px-8">
          <OnboardingBanner />
          <Outlet />
        </main>
      </div>
    </div>
  );
}
