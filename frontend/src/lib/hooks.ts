import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { toast } from "sonner";
import { api, errorMessage } from "./api";
import type { Category, Meta, Profile, RoleSummary, Skill, UserSkill } from "./types";

export function usePublicConfig() {
  return useQuery({
    queryKey: ["public-config"],
    queryFn: () => api<{ registration_enabled: boolean }>("/api/auth/config", { auth: false }),
    staleTime: Infinity,
  });
}

/** Server capabilities: levels, formats, AI status, upload limits. */
export function useMeta() {
  return useQuery({ queryKey: ["meta"], queryFn: () => api<Meta>("/api/meta", { auth: false }), staleTime: 5 * 60_000 });
}

export function useDocumentTitle(title: string | undefined) {
  useEffect(() => {
    document.title = title ? `${title} · SkillPath AI` : "SkillPath AI";
  }, [title]);
}

export function useCatalogSkills() {
  return useQuery({ queryKey: ["catalog", "skills"], queryFn: () => api<Skill[]>("/api/catalog/skills"), staleTime: 60_000 });
}

export function useCategories() {
  return useQuery({ queryKey: ["catalog", "categories"], queryFn: () => api<Category[]>("/api/catalog/categories"), staleTime: 5 * 60_000 });
}

export function useRoles() {
  return useQuery({ queryKey: ["catalog", "roles"], queryFn: () => api<RoleSummary[]>("/api/catalog/roles"), staleTime: 60_000 });
}

export function useMySkills() {
  return useQuery({ queryKey: ["me", "skills"], queryFn: () => api<UserSkill[]>("/api/me/skills") });
}

export function useProfile() {
  return useQuery({
    queryKey: ["profile"],
    queryFn: () => api<{ profile: Profile; options: { experience_levels: string[]; formats: string[]; days: string[] } }>("/api/profile"),
  });
}

/** Invalidate everything that depends on the learner's skills, roles or plans. */
export function useInvalidateLearning() {
  const qc = useQueryClient();
  return () =>
    Promise.all(
      [["me"], ["gap"], ["dashboard"], ["roadmaps"], ["roadmap"], ["analytics"], ["profile"], ["quizzes"], ["projects"], ["tutor"], ["attempts"]].map((queryKey) =>
        qc.invalidateQueries({ queryKey }),
      ),
    );
}

/** A mutation that shows a toast on error and invalidates learning data on success. */
export function useAction<TVars, TOut>(fn: (vars: TVars) => Promise<TOut>, options: { success?: string | ((out: TOut) => string); onSuccess?: (out: TOut) => void } = {}) {
  const invalidate = useInvalidateLearning();
  return useMutation({
    mutationFn: fn,
    onSuccess: async (out) => {
      await invalidate();
      if (options.success) toast.success(typeof options.success === "function" ? options.success(out) : options.success);
      options.onSuccess?.(out);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
}

/** Build a query string, skipping empty values. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== null && v !== undefined && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}
