import { QueryClient, useQuery } from "@tanstack/react-query";
export const client = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});
export const levels = ["Critical", "High", "Medium", "Low"] as const;
export type Level = (typeof levels)[number];
export type Account = { email: string; demo: boolean; repositories: string[] };
export type Incident = {
  id: string;
  title: string;
  services: string[];
  severity: Level;
  created: string;
  resolved: string | null;
  description: string;
  repository: string;
  logs: string;
};
export type Evidence = {
  id: string;
  kind: string;
  text: string;
  source: string;
  count?: number;
};
export type Claim = {
  cause: string;
  citations: string[];
  status?: string;
  reason?: string;
};
export type Report = {
  summary: string;
  title: string;
  services: string[];
  timeline: string[];
  evidence: Evidence[];
  hypotheses: Claim[];
  action: string;
  impact: string;
  risk: string;
  questions: string;
  factors: string;
  prevention: string;
};
export type Run = {
  id: string;
  incident: string;
  status: string;
  created: string;
  result: Report;
};
export type Step = {
  id: string;
  phase: string;
  agent: string;
  detail: string;
  created: string;
  payload: Partial<Report>;
};
export async function api<T>(path: string, data?: object): Promise<T> {
  const form = data instanceof FormData;
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: form
            ? { "X-Ops": "1" }
            : { "Content-Type": "application/json", "X-Ops": "1" },
          body: form ? data : JSON.stringify(data),
        }
      : {},
  );
  if (!res.ok) {
    if (res.status === 401 && path !== "login") {
      client.clear();
      if (location.pathname != "/login") location.replace("/login");
    }
    const error = await res.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : "Unable to process request. Check your input or connection.",
    );
  }
  return res.json();
}
export function useData<T>(path: string, refresh = false) {
  return useQuery({
    queryKey: [path],
    queryFn: () => api<T>(path),
    refetchInterval: refresh ? 8000 : false,
  });
}
export const date = (value: string) =>
  new Date(value).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
export const code = (id: string) => "INC-" + id.slice(0, 5).toUpperCase();
