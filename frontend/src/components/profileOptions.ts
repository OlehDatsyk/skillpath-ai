export const EXPERIENCE: { value: "new" | "some" | "working" | "experienced"; label: string; hint: string }[] = [
  { value: "new", label: "New to tech", hint: "Little or no experience yet." },
  { value: "some", label: "Some experience", hint: "Courses, hobby projects or a related job." },
  { value: "working", label: "Working in tech", hint: "Already in a technical role, changing direction." },
  { value: "experienced", label: "Experienced", hint: "Several years in a technical role." },
];

export const FORMATS: { value: string; label: string }[] = [
  { value: "reading", label: "Reading docs and articles" },
  { value: "video", label: "Video lessons" },
  { value: "hands_on", label: "Hands-on exercises" },
  { value: "projects", label: "Building projects" },
  { value: "quizzes", label: "Quizzes and recall" },
  { value: "mentoring", label: "Discussion and mentoring" },
];

export const DAYS: { value: string; label: string }[] = [
  { value: "mon", label: "Mon" },
  { value: "tue", label: "Tue" },
  { value: "wed", label: "Wed" },
  { value: "thu", label: "Thu" },
  { value: "fri", label: "Fri" },
  { value: "sat", label: "Sat" },
  { value: "sun", label: "Sun" },
];

export const INTEREST_SUGGESTIONS = ["Frontend", "Backend", "Data", "Machine learning", "DevOps", "Cloud", "Testing", "Security", "Accessibility", "APIs"];

export const EXPLANATION: { value: "beginner" | "intermediate" | "advanced"; label: string; hint: string }[] = [
  { value: "beginner", label: "Beginner", hint: "Plain language, small steps, more examples." },
  { value: "intermediate", label: "Intermediate", hint: "Assumes the basics; focuses on why and trade-offs." },
  { value: "advanced", label: "Advanced", hint: "Concise, precise, edge cases and internals." },
];
