import type {
  Creator,
  CreatorDetailResponse,
  DiscoveryJob,
  HealthResponse,
  OutboxMessage,
  Platform,
  SeedingRequest,
  Sequence,
  SequenceStep,
  SettingsResponse,
  Stage,
  StatsResponse,
} from "./types";

function extractErrorMessage(raw: string, status: number): string {
  if (!raw) return `Request failed (${status})`;
  try {
    const parsed = JSON.parse(raw);
    if (typeof parsed?.detail === "string") return parsed.detail;
    if (Array.isArray(parsed?.detail)) {
      return parsed.detail
        .map((d: { loc?: (string | number)[]; msg?: string }) => {
          const field = Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "";
          return field ? `${field}: ${d.msg}` : d.msg || JSON.stringify(d);
        })
        .join("; ");
    }
  } catch {
    // non-JSON response body
  }
  return raw;
}

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(extractErrorMessage(text, res.status));
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<HealthResponse>("/api/health"),
  stats: () => req<StatsResponse>("/api/stats"),
  settings: () => req<SettingsResponse>("/api/settings"),
  saveSettings: (values: Record<string, string>) =>
    req<{ status: string; saved_keys: string[]; mode: "demo" | "live" }>("/api/settings", {
      method: "POST",
      body: JSON.stringify({ values }),
    }),
  resetDemo: () => req<{ status: string }>("/api/demo/reset", { method: "POST" }),

  creators: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== "all") qs.set(k, String(v));
    });
    return req<{ creators: Creator[]; total: number; limit: number; offset: number }>(
      `/api/creators?${qs.toString()}`
    );
  },

  createCreator: (payload: {
    platform: Platform;
    handle: string;
    display_name: string;
    niche: string;
    country_guess?: string;
    followers: number;
    avg_views: number;
    engagement_rate: number;
    bio?: string;
    email?: string | null;
    notes?: string;
  }) =>
    req<{ creator: Creator }>("/api/creators", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  creatorDetail: (id: number) => req<CreatorDetailResponse>(`/api/creators/${id}`),

  updateCreator: (
    id: number,
    patch: Partial<
      Pick<
        Creator,
        | "stage"
        | "email"
        | "notes"
        | "niche"
        | "discount_code"
        | "attributed_views"
        | "attributed_orders"
        | "attributed_revenue"
        | "seeding_cost"
      >
    >
  ) =>
    req<{ creator: Creator }>(`/api/creators/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),

  deleteCreator: (id: number) =>
    req<{ status: string; message: string }>(`/api/creators/${id}`, { method: "DELETE" }),

  extractContacts: (id: number) =>
    req<{ extracted: { emails: string[]; primary_email: string | null; links: string[]; source: string | null }; creator: Creator }>(
      `/api/creators/${id}/extract-contacts`,
      { method: "POST" }
    ),

  verifyEmail: (id: number) =>
    req<{ verification: { status: string; details: string; provider: string }; creator: Creator }>(
      `/api/creators/${id}/verify-email`,
      { method: "POST" }
    ),

  rescoreCreator: (id: number) =>
    req<{ scoring: { score: number; tier: string }; creator: Creator }>(`/api/creators/${id}/rescore`, {
      method: "POST",
    }),

  syncCrm: (id: number) =>
    req<{ sync: { message: string; lead_id: string }; creator: Creator }>(`/api/creators/${id}/sync-crm`, {
      method: "POST",
    }),

  createSeedingRequest: (
    id: number,
    payload: { product_name: string; sku: string; estimated_cogs: number; notes: string }
  ) =>
    req<{ seeding_request: SeedingRequest }>(`/api/creators/${id}/seeding`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  discover: (payload: {
    platform: Platform;
    keywords: string[];
    min_followers: number;
    max_followers: number;
    limit: number;
  }) =>
    req<{ job: DiscoveryJob; creators: Creator[] }>("/api/discover", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  discoveryJobs: () => req<{ jobs: DiscoveryJob[] }>("/api/discover/jobs"),

  pipeline: (platform?: string) => {
    const qs = platform && platform !== "all" ? `?platform=${encodeURIComponent(platform)}` : "";
    return req<{
      stages: Stage[];
      summary: { stage: Stage; count: number; total_followers: number; attributed_revenue: number }[];
      columns: Record<Stage, Creator[]>;
    }>(`/api/pipeline${qs}`);
  },

  seedingRequests: (status?: string) => {
    const qs = status && status !== "all" ? `?status=${encodeURIComponent(status)}` : "";
    return req<{ seeding_requests: SeedingRequest[] }>(`/api/seeding${qs}`);
  },

  updateSeedingRequest: (
    id: number,
    patch: { status?: string; shipping_address_status?: string; notes?: string }
  ) =>
    req<{ seeding_request: SeedingRequest }>(`/api/seeding/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),

  sequences: () => req<{ sequences: Sequence[] }>("/api/sequences"),

  createSequence: (payload: {
    name: string;
    description: string;
    product_name: string;
    steps: SequenceStep[];
    send_window_start: string;
    send_window_end: string;
    daily_cap: number;
    auto_stop_on_reply: boolean;
  }) =>
    req<{ sequence: Sequence }>("/api/sequences", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateSequence: (
    id: number,
    payload: Partial<{
      name: string;
      description: string;
      product_name: string;
      steps: SequenceStep[];
      send_window_start: string;
      send_window_end: string;
      daily_cap: number;
      auto_stop_on_reply: boolean;
      active: boolean;
    }>
  ) =>
    req<{ sequence: Sequence }>(`/api/sequences/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteSequence: (id: number) =>
    req<{ status: string }>(`/api/sequences/${id}`, { method: "DELETE" }),

  previewSequence: (id: number, creator_id?: number, step_number = 1) =>
    req<{
      from_email: string;
      to_email: string;
      step_number: number;
      delay_days: number;
      subject: string;
      body_text: string;
      creator_handle: string;
      recent_video: string;
    }>(`/api/sequences/${id}/preview`, {
      method: "POST",
      body: JSON.stringify({ creator_id: creator_id ?? null, step_number }),
    }),

  enrollSequence: (id: number, creator_ids: number[]) =>
    req<{
      enrolled_count: number;
      skipped: { creator_id: number; handle?: string; reason: string }[];
      daily_cap: number;
      sent_today: number;
    }>(`/api/sequences/${id}/enroll`, {
      method: "POST",
      body: JSON.stringify({ creator_ids }),
    }),

  outbox: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== "all") qs.set(k, String(v));
    });
    return req<{ messages: OutboxMessage[]; status_counts: Record<string, number> }>(
      `/api/outbox?${qs.toString()}`
    );
  },

  simulateReply: (messageId: number, reply_snippet?: string) =>
    req<{ status: string; stopped_followups: number }>(`/api/outbox/${messageId}/simulate-reply`, {
      method: "POST",
      body: JSON.stringify(reply_snippet ? { reply_snippet } : {}),
    }),
};

export function fmtCompact(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
}

export function fmtCurrency(n: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: n >= 1000 ? 0 : 2,
  }).format(n);
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}
