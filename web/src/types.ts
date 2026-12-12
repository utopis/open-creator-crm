export type Platform = "youtube" | "tiktok" | "instagram";
export type Stage = "found" | "contacted" | "replied" | "agreed" | "seeded" | "posted";
export type EmailStatus = "safe" | "risky" | "invalid" | "unknown";

export interface IntegrationStatus {
  id: string;
  name: string;
  repo: string;
  license: string;
  category: string;
  configured: boolean;
  package_installed: boolean;
  mode: string;
  env_keys: string[];
  notes: string;
}

export interface HealthResponse {
  status: string;
  mode: "demo" | "live";
  version: string;
  port: number;
  database: string;
  creators_count: number;
  integrations: IntegrationStatus[];
}

export interface ScoreBreakdown {
  engagement_rate?: { points: number; max: number; value: string };
  view_follower_ratio?: { points: number; max: number; value: string };
  niche_match?: { points: number; max: number; matched_keywords: string[] };
  brand_safety_and_contact?: {
    points: number;
    max: number;
    safety_status: string;
    email_status: string;
  };
  classifier?: string;
  llm_note?: string;
}

export interface EmailVerification {
  email?: string | null;
  status?: EmailStatus;
  provider?: string;
  syntax_valid?: boolean;
  mx_found?: boolean;
  disposable?: boolean;
  role_account?: boolean;
  details?: string;
}

export interface Creator {
  id: number;
  platform: Platform;
  handle: string;
  display_name: string;
  first_name: string;
  profile_url: string;
  avatar_seed: string;
  niche: string;
  country_guess: string;
  followers: number;
  avg_views: number;
  engagement_rate: number;
  view_follower_ratio: number;
  bio: string;
  links: string[];
  email: string | null;
  email_source: string | null;
  email_status: EmailStatus;
  email_verification: EmailVerification;
  score: number;
  score_breakdown: ScoreBreakdown;
  brand_safety_status: "safe" | "caution" | "flagged";
  brand_safety_flags: string[];
  stage: Stage;
  krayin_lead_id: string | null;
  krayin_synced_at: string | null;
  discount_code: string | null;
  attributed_views: number;
  attributed_orders: number;
  attributed_revenue: number;
  seeding_cost: number;
  unsubscribed: boolean;
  unsubscribe_token: string;
  notes: string;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreatorPost {
  id: number;
  creator_id: number;
  external_id: string;
  title: string;
  caption: string;
  url: string;
  views: number;
  likes: number;
  comments: number;
  published_at: string;
}

export interface TimelineEvent {
  id: number;
  creator_id: number;
  event_type: string;
  summary: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface SeedingRequest {
  id: number;
  creator_id: number;
  handle?: string;
  display_name?: string;
  platform?: Platform;
  email?: string | null;
  creator_stage?: Stage;
  product_name: string;
  sku: string;
  estimated_cogs: number;
  shipping_address_status: string;
  status: "pending_approval" | "approved" | "shipped" | "cancelled";
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface OutboxMessage {
  id: number;
  creator_id: number;
  sequence_id: number | null;
  enrollment_id: number | null;
  step_number: number;
  to_email: string;
  from_email: string;
  subject: string;
  body_text: string;
  status: string;
  provider: string;
  provider_message_id: string | null;
  scheduled_for: string;
  sent_at: string | null;
  replied_at: string | null;
  reply_snippet: string | null;
  created_at: string;
  handle?: string;
  display_name?: string;
  platform?: Platform;
  creator_stage?: Stage;
  sequence_name?: string;
}

export interface CreatorDetailResponse {
  creator: Creator;
  posts: CreatorPost[];
  timeline: TimelineEvent[];
  outbox: OutboxMessage[];
  seeding_requests: SeedingRequest[];
}

export interface SequenceStep {
  step: number;
  delay_days: number;
  subject: string;
  body: string;
}

export interface Sequence {
  id: number;
  name: string;
  description: string;
  product_name: string;
  steps: SequenceStep[];
  send_window_start: string;
  send_window_end: string;
  daily_cap: number;
  auto_stop_on_reply: boolean;
  active: boolean;
  enrolled_count?: number;
  replied_count?: number;
  active_count?: number;
  created_at: string;
  updated_at: string;
}

export interface DiscoveryJob {
  id: number;
  platform: Platform;
  keywords: string[];
  min_followers: number;
  max_followers: number;
  status: string;
  mode: string;
  found_count: number;
  new_count: number;
  cached: boolean;
  message: string;
  created_at: string;
  completed_at: string | null;
}

export interface StatsResponse {
  kpis: {
    creators_found: number;
    verified_emails: number;
    total_with_email: number;
    contacted: number;
    replied: number;
    reply_rate: number;
    agreed: number;
    seeded: number;
    posted: number;
    attributed_views: number;
    attributed_orders: number;
    attributed_revenue: number;
    total_seeding_cost: number;
    roi_multiple: number;
    avg_score: number;
    pending_seeding_approvals: number;
  };
  pipeline_funnel: { stage: Stage; label: string; count: number; revenue: number }[];
  by_platform: {
    platform: Platform;
    creators: number;
    verified: number;
    posted: number;
    avg_score: number;
    revenue: number;
  }[];
  by_niche: {
    niche: string;
    creators: number;
    avg_er: number;
    avg_score: number;
    revenue: number;
  }[];
  by_email_status: { status: EmailStatus; count: number }[];
  velocity: {
    period: string;
    discovered: number;
    contacted: number;
    posted: number;
    revenue: number;
  }[];
  top_posted: Creator[];
}

export interface EnvEntry {
  key: string;
  group: string;
  secret: boolean;
  label: string;
  placeholder: string;
  help: string;
  configured: boolean;
  masked_value: string;
}

export interface SettingsResponse {
  mode: "demo" | "live";
  integrations: IntegrationStatus[];
  env_entries: EnvEntry[];
  compliance: {
    can_spam_required_fields: string[];
    gdpr_and_privacy: string;
    scraping_limits: string[];
  };
}
