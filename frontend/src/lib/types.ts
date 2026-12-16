/** Shapes returned by the SkillPath API (see backend/app/schemas.py and the routers). */

export type Level = 0 | 1 | 2 | 3 | 4;
export type ExplanationLevel = "beginner" | "intermediate" | "advanced";
export type ExperienceLevel = "new" | "some" | "working" | "experienced";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "learner" | "admin";
  created_at: string | null;
}

export interface Profile {
  experience_level: ExperienceLevel;
  experience_summary: string;
  current_role: string;
  interests: string[];
  career_goal: string;
  target_role_id: string | null;
  weekly_hours: number;
  study_days: string[];
  preferred_formats: string[];
  target_weeks: number;
  explanation_level: ExplanationLevel;
  onboarding_completed: boolean;
  onboarding_completed_at: string | null;
  updated_at: string | null;
}

export interface Meta {
  name: string;
  version: string;
  registration_enabled: boolean;
  levels: Record<string, string>;
  experience_levels: ExperienceLevel[];
  formats: string[];
  explanation_levels: ExplanationLevel[];
  task_kinds: TaskKind[];
  ai: AIStatus;
  limits: { max_upload_bytes: number; max_files_per_user: number; upload_types: string[] };
}

export interface AIStatus {
  configured: boolean;
  provider: string | null;
  model: string | null;
  message: string;
  requests_per_day: number;
  available_providers?: string[];
}

export interface Category {
  id: string;
  slug: string;
  name: string;
  description: string;
  position: number;
}

export interface Reference {
  title: string;
  url: string;
  kind?: string;
}

export interface Skill {
  id: string;
  slug: string;
  name: string;
  category_id: string;
  category: string;
  description: string;
  topics: string[];
  hours_per_level: number;
  references: Reference[];
  is_custom: boolean;
}

export interface RoleSummary {
  id: string;
  slug: string;
  title: string;
  family: string;
  summary: string;
  is_custom: boolean;
  core_count: number;
  optional_count: number;
}

export interface Requirement {
  skill_id: string;
  skill_name: string;
  skill_slug: string;
  category: string;
  importance: "core" | "optional";
  required_level: number;
  required_label: string;
  weight: number;
}

export interface RoleDetail extends RoleSummary {
  description: string;
  responsibilities: string[];
  learning_areas: string[];
  example_projects: string[];
  reference_note: string;
  requirements: Requirement[];
}

export interface UserSkill {
  id: string;
  skill_id: string;
  skill_name: string;
  skill_slug: string;
  category: string;
  is_custom_skill: boolean;
  level: number;
  level_label: string;
  confidence: number;
  notes: string;
  last_practiced_on: string | null;
  evidence_count: number;
  self_reported: true;
  updated_at: string | null;
}

export interface SkillHistory {
  id: string;
  skill_id: string;
  skill_name: string;
  old_level: number | null;
  new_level: number;
  new_label: string;
  old_confidence: number | null;
  new_confidence: number | null;
  source: string;
  created_at: string;
}

export type EvidenceKind = "project" | "link" | "certificate" | "course" | "work" | "note";

export interface Evidence {
  id: string;
  skill_id: string;
  kind: EvidenceKind;
  title: string;
  url: string | null;
  description: string;
  project_id: string | null;
  verified: false;
  created_at: string;
}

export type GapStatus = "demonstrated" | "self_reported" | "needs_improvement" | "missing";

export interface GapItem {
  skill_id: string;
  skill_name: string;
  skill_slug: string;
  category: string;
  importance: "core" | "optional";
  weight: number;
  required_level: number;
  required_label: string;
  current_level: number;
  current_label: string;
  confidence: number | null;
  low_confidence: boolean;
  coverage: number;
  status: GapStatus;
  priority: number;
  priority_band: "high" | "medium" | "low" | "none";
  estimated_hours: number;
  evidence: { links: number; projects: number; quizzes_passed: number; best_quiz_percent: number | null; has_evidence: boolean };
  reasons: string[];
}

export type GapCounts = Record<GapStatus, number>;

export interface Gap {
  role: { id: string; title: string; slug: string; is_curated: boolean };
  readiness_percent: number;
  evidence_backed_percent: number;
  optional_coverage_percent: number | null;
  core_counts: GapCounts;
  optional_counts: GapCounts;
  estimated_hours_core: number;
  estimated_hours_optional: number;
  items: GapItem[];
  priorities: GapItem[];
  strengths: { skill_id: string; skill_name: string; level: number; label: string }[];
  method: string[];
  disclaimer: string;
}

export type GapComparison = Pick<Gap, "role" | "readiness_percent" | "evidence_backed_percent" | "optional_coverage_percent" | "core_counts" | "estimated_hours_core">;

export type TaskKind = "topic" | "exercise" | "mini_project" | "revision" | "checkpoint";
export type TaskStatus = "todo" | "in_progress" | "done" | "skipped";
export type RoadmapStatus = "active" | "paused" | "completed" | "archived";

export interface Task {
  id: string;
  phase_id: string;
  position: number;
  week: number;
  kind: TaskKind;
  title: string;
  description: string;
  skill_id: string | null;
  skill_name: string | null;
  estimated_minutes: number;
  status: TaskStatus;
  completed_at: string | null;
  actual_minutes: number | null;
  due_date: string | null;
  origin: string;
  edited_by_user: boolean;
  archived_at: string | null;
  archive_reason: string | null;
}

export interface Phase {
  id: string;
  position: number;
  title: string;
  description: string;
  skill_ids: string[];
  skill_names: string[];
  generation: number;
  tasks: Task[];
  task_count: number;
  done_count: number;
  estimated_minutes: number;
  remaining_minutes: number;
}

export interface Feasibility {
  remaining_minutes: number;
  weeks_needed: number;
  projected_end_date: string;
  target_date: string;
  on_track: boolean;
  weekly_hours: number;
  weekly_hours_needed_for_target: number | null;
}

export interface RoadmapSummary {
  id: string;
  title: string;
  status: RoadmapStatus;
  role_id: string | null;
  role_title: string | null;
  start_date: string;
  target_date: string;
  weekly_hours: number;
  paused_at: string | null;
  paused_days_total: number;
  source: string;
  ai_provider: string | null;
  version: number;
  task_count: number;
  done_count: number;
  completion_percent: number;
  plan_notes: string[];
  gap_snapshot: { readiness_percent?: number; [k: string]: unknown };
  created_at: string;
  updated_at: string;
}

export interface Roadmap extends RoadmapSummary {
  phases: Phase[];
  archived_tasks: Task[];
  weeks: { week: number; tasks: number; done: number; minutes: number }[];
  feasibility: Feasibility;
  estimated_minutes_total: number;
  completed_minutes: number;
  regeneration?: {
    kept_completed: number;
    kept_in_progress: number;
    kept_user_tasks: number;
    kept_unchanged: number;
    archived: number;
    added: number;
    skipped_duplicates: number;
    new_phases: number;
    notices: string[];
  };
  generation?: { source: string; provider: string | null; notice: string | null };
}

export interface RoadmapEvent {
  id: string;
  kind: string;
  summary: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export type QuestionType = "single_choice" | "multiple_choice" | "short_answer" | "practical";

export interface Question {
  id: string;
  position: number;
  type: QuestionType;
  prompt: string;
  options: string[];
  points: number;
  flagged: boolean;
  flag_reason: string;
  rubric?: string[];
  correct?: number[];
  accepted_answers?: string[];
  explanation?: string;
}

export interface QuizSummary {
  id: string;
  title: string;
  topic: string;
  skill_id: string | null;
  skill_name: string | null;
  task_id: string | null;
  kind: "quiz" | "checkpoint";
  difficulty: ExplanationLevel;
  source: "bank" | "ai" | "user";
  ai_provider: string | null;
  pass_percent: number;
  question_count: number;
  attempt_count: number;
  best_percent: number | null;
  last_attempt_at: string | null;
  created_at: string;
}

export interface AttemptSummary {
  id: string;
  quiz_id: string;
  score: number;
  max_score: number;
  percent: number;
  passed: boolean;
  duration_seconds: number | null;
  submitted_at: string;
  quiz_title?: string;
  skill_name?: string | null;
}

export interface QuestionResult {
  question_id: string;
  type: QuestionType;
  max_points: number;
  points: number;
  correct: boolean;
  graded: boolean;
  explanation: string;
  correct_answer: string;
  your_answer: { selected?: number[]; text?: string } | null;
  feedback: string;
}

export interface Attempt extends AttemptSummary {
  results: QuestionResult[];
  graded_questions?: number;
  questions: Question[];
}

export interface Quiz extends QuizSummary {
  questions: Question[];
  attempts?: AttemptSummary[];
  generation?: { source: string; provider: string | null; flags: string[]; notice: string | null };
}

export interface EvidenceFile {
  id: string;
  project_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  created_at: string;
}

export interface Project {
  id: string;
  title: string;
  description: string;
  repo_url: string | null;
  repo_verified: false;
  demo_url: string | null;
  status: "idea" | "in_progress" | "completed";
  started_on: string | null;
  completed_on: string | null;
  skill_ids: string[];
  skills: string[];
  outcomes: string;
  roadmap_task_id: string | null;
  files: EvidenceFile[];
  created_at: string;
  updated_at: string;
}

export interface AIMeta {
  source: "ai" | "builtin" | "bank" | string;
  provider: string | null;
  model: string | null;
  flags: string[];
  notice: string | null;
}

export interface ResourceItem {
  title: string;
  kind: "official_docs" | "search_term" | "practice_idea";
  detail: string;
}

export interface Explanation {
  title: string;
  explanation: string;
  key_points: string[];
  example: string;
  common_mistakes: string[];
  check_questions: string[];
  resources: ResourceItem[];
  confidence: string;
  uncertainty_note: string;
}

export interface Exercise {
  title: string;
  prompt: string;
  language: string;
  starter_code: string;
  hints: string[];
  solution_outline: string;
  test_cases: { input: string; expected: string }[];
  confidence: string;
  uncertainty_note: string;
}

export interface Review {
  verdict: "correct" | "partially_correct" | "incorrect" | "cannot_tell";
  score: number;
  feedback: string;
  mistakes: { issue: string; explanation: string }[];
  suggestions: string[];
  confidence: string;
  uncertainty_note: string;
  rubric?: string[];
}

export type TutorMode = "explain" | "exercise" | "review";

export interface TutorMessage extends AIMeta {
  id: string;
  mode: TutorMode;
  level: ExplanationLevel;
  skill_name: string | null;
  prompt?: string;
  data: Explanation | Exercise | Review;
  created_at: string;
}

export interface PortfolioSummary extends AIMeta {
  data: { headline: string; summary: string; highlights: string[] };
}

export interface StudySession {
  id: string;
  minutes: number;
  studied_on: string;
  skill_id: string | null;
  skill_name: string | null;
  task_id: string | null;
  note: string;
  created_at: string;
}

export interface Analytics {
  weeks: number;
  totals: {
    study_minutes_all_time: number;
    study_minutes_window: number;
    tasks_completed_all_time: number;
    tasks_completed_window: number;
    quiz_attempts: number;
    average_quiz_percent: number | null;
    skills_improved_window: number;
    [k: string]: number | null;
  };
  consistency: {
    active_days_last_28: number;
    current_streak_days: number;
    longest_streak_days: number;
    weeks_meeting_goal: number;
    weekly_goal_minutes: number;
    [k: string]: number | undefined;
  };
  weekly: { week_start: string; minutes: number; tasks_completed: number; quiz_attempts: number; goal_minutes: number; met_goal: boolean }[];
  daily: { date: string; minutes: number; tasks: number; quizzes: number }[];
  quiz_scores: { submitted_at: string; percent: number; passed: boolean; quiz_title: string; skill_name: string | null }[];
  skill_timeline: { skill: string; points: { at: string; level: number; source: string }[] }[];
  level_distribution: Record<string, number>;
  study_by_skill: { skill: string; minutes: number }[];
  roadmaps: { id: string; title: string; status: string; total: number; done: number; percent: number }[];
  method: string;
}

export interface DashboardData {
  onboarding_completed: boolean;
  target_role: { id: string; title: string } | null;
  gap: (Pick<Gap, "role" | "readiness_percent" | "evidence_backed_percent" | "core_counts" | "estimated_hours_core"> & { top_priorities: GapItem[] }) | null;
  roadmaps: RoadmapSummary[];
  next_tasks: (Task & { roadmap_id: string; roadmap_title: string | null; overdue: boolean })[];
  this_week: { minutes: number; goal_minutes: number; week_start: string };
  streak_days: number;
  recent_quizzes: { quiz_id: string; attempt_id: string; title: string; percent: number; passed: boolean; submitted_at?: string }[];
  skill_count: number;
  [k: string]: unknown;
}
