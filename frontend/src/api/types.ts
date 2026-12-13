export type DiffAction = "reused" | "shifted" | "inserted" | "expired";
export type TocDiffStatus = "unchanged" | "added" | "removed" | "modified" | "shifted";

export interface UsageTotals {
  prompt_tokens: number;
  output_tokens: number;
  total_tokens: number;
  events: number;
  input_cost_usd?: number;
  output_cost_usd?: number;
  cost_usd?: number;
  priced_tokens?: number;
  unpriced_tokens?: number;
}

export interface UsageBySource extends UsageTotals {
  source: string;
}

export interface UsageByModel {
  model: string;
  provider?: string;
  model_id?: string;
  prompt_tokens?: number;
  output_tokens?: number;
  total_tokens: number;
  events: number;
  sources: string[];
  input_cost_usd?: number;
  output_cost_usd?: number;
  cost_usd?: number;
  input_price_per_m?: number | null;
  output_price_per_m?: number | null;
  price_source?: string;
  priced?: boolean;
}

export interface UsageByUser extends UsageTotals {
  username?: string;
  user_id: string;
}

export interface UsageByDay {
  day: string;
  prompt_tokens?: number;
  output_tokens?: number;
  total_tokens: number;
  events: number;
  cost_usd?: number;
}

export interface UsagePricingMeta {
  base_currency: string;
  priced_token_share: number;
  unpriced_models: string[];
  fx_rates: Record<string, number>;
  fx_source: string;
  fx_updated_at: string | null;
  catalog_source: string;
}

export interface UsageSummary {
  tenant_id: string;
  days: number;
  scope: "workspace" | "me";
  actor?: string;
  totals: UsageTotals;
  estimated_events: number;
  estimated_share: number;
  pricing?: UsagePricingMeta;
  by_source: UsageBySource[];
  by_model: UsageByModel[];
  by_user: UsageByUser[];
  by_day: UsageByDay[];
}

export interface ApiKeyScope {
  scope: string;
  description: string;
}

export interface ApiKeyView {
  key_id: string;
  name: string;
  prefix: string;
  scopes: string[];
  created_by: string;
  created_at: string | null;
  last_used_at: string | null;
  revoked: boolean;
}

export interface BenchmarkBaseline {
  system: string;
  metric: string;
  value: number;
  source: string;
  url: string;
  delta?: number;
}

export interface BenchmarkTraceHit {
  external_id: string;
  title: string;
  version: number;
  section: string;
  score: number;
  vector: number | null;
  visual?: number | null;
  lexical: number | null;
  rrf?: number | null;
  rerank: number | null;
  tree_prior: number | null;
  modality: string;
  snippet?: string;
}

export interface BenchmarkQueryTimings {
  embed_ms: number;
  tree_prior_ms: number;
  recall_ms: number;
  rerank_ms: number;
  total_ms: number;
}

export interface BenchmarkPerQuery {
  index?: number;
  query: string;
  expected: string[];
  retrieved: string[];
  "ndcg@10": number;
  "mrr@10": number;
  "recall@5": number;
  latency_ms: number;
  timings?: BenchmarkQueryTimings;
  fused_candidates?: number;
  unique_docs?: number;
  channels: SearchChannelReport;
  degradations: SearchDegradation[];
  hits: BenchmarkTraceHit[];
}

export interface BenchmarkIndexedDocEvent {
  index: number;
  external_id: string;
  title: string;
  chunks: number;
  reused: number;
  inserted: number;
  reuse_ratio: number;
  timings: {
    parse_ms: number;
    diff_ms: number;
    embed_ms: number;
    commit_ms: number;
    total_ms: number;
  };
}

export interface BenchmarkIndexingSummary {
  skipped: boolean;
  chunks_total: number;
  chunks_reused: number;
  chunks_inserted: number;
  avg_parse_ms: number;
  avg_diff_ms: number;
  avg_embed_ms: number;
  avg_commit_ms: number;
  recent_docs?: BenchmarkIndexedDocEvent[];
}

export interface BenchmarkLiveEvent {
  ts: string;
  kind: string;
  message: string;
  meta?: Record<string, unknown>;
}

export interface BenchmarkLiveState {
  stage: "queued" | "loading" | "indexing" | "querying" | "completed" | "failed";
  active_item: string;
  active_index: number;
  docs_total: number;
  docs_done: number;
  queries_total: number;
  queries_done: number;
  started_at?: string;
  elapsed_ms: number;
  indexing: BenchmarkIndexingSummary;
  querying: {
    running_ndcg10: number;
    running_mrr10: number;
    running_recall5: number;
    running_recall10: number;
    avg_embed_ms: number;
    avg_tree_prior_ms: number;
    avg_recall_ms: number;
    avg_rerank_ms: number;
    avg_total_ms: number;
    channel_totals: SearchChannelReport;
    latest_trace: BenchmarkPerQuery | null;
    recent_traces: BenchmarkPerQuery[];
  };
  retrieval_config: Record<string, unknown>;
  events: BenchmarkLiveEvent[];
}

export interface BenchmarkResult {
  dataset: string;
  mode: "sample" | "full";
  documents: number;
  queries: number;
  metrics: {
    "ndcg@10": number;
    "mrr@10": number;
    "recall@5": number;
    "recall@10": number;
    p50_latency_ms: number;
    p95_latency_ms: number;
  };
  per_query: BenchmarkPerQuery[];
  comparisons: BenchmarkBaseline[];
  comparable: boolean;
  comparison_note: string;
  comparison_blocker?: "mock" | "degraded" | null;
  degraded_queries?: number;
  duration_ms: number;
  retrieval_config: Record<string, unknown>;
  indexing_summary?: BenchmarkIndexingSummary;
}

export interface BenchmarkRun {
  run_id: string;
  dataset: string;
  collection?: string | null;
  mode: "sample" | "full";
  status: "queued" | "running" | "completed" | "failed";
  progress: { phase: string; done: number; total: number };
  created_at: string;
  finished_at: string | null;
  error: string;
  live?: BenchmarkLiveState | null;
  result: BenchmarkResult | null;
}

export interface SearchDegradation {
  code: string;
  severity: "info" | "warning";
  detail: string;
}

export interface SearchChannelReport {
  dense_text: number;
  dense_visual: number;
  lexical: number;
  tree: number;
}

export interface SystemHealth {
  status: "ok" | "degraded";
  version: string;
  initialized: boolean;
  storage: "sqlite" | "postgres";
  cache: "memory" | "redis";
  ai_enabled: boolean;
  /** Optional modules mounted for this deployment, e.g. ["sso", "ai"]. */
  features: string[];
}

export interface ChatConversation {
  conversation_id: string;
  collection_name: string;
  title: string;
  model: string;
  created_at: string;
  updated_at: string;
  message_count?: number;
}

export interface UpdateCheckResult {
  stale?: boolean;
  status: "ok" | "no_releases" | "error";
  current_version: string;
  latest_version: string;
  has_update: boolean;
  repo_url: string;
  release_url: string;
  release_name: string;
  release_tag: string;
  release_body: string;
  published_at: string;
  detail: string;
}

export type UserRole = "admin" | "member" | "viewer" | "pending";

export interface WorkspaceSsoSettings {
  issuer: string;
  client_id: string;
  has_secret: boolean;
  revision: string;
  tested_at: string | null;
  enabled: boolean;
  linked: boolean;
  can_manage: boolean;
  callback_url: string;
  login_url: string;
}

export interface WorkspaceBillingView {
  plan: string;
  can_manage: boolean;
  status: string;
  current_period_end: string;
  cancel_at_period_end: boolean;
  payment_failed_at: string | null;
  updated_at: string;
  has_customer: boolean;
  subscription_id: string;
  price_id: string;
  free_plan: string;
  purchasable_plans: string[];
}

export interface TenantView {
  tenant_id: string;
  name: string;
  slug: string;
  plan: "personal" | "team" | "enterprise";
  created_at: string;
  member_count?: number;
  owner_user_id?: string;
  access_status?: "active" | "disabled" | "banned";
  access_reason?: string;
}

export interface UserView {
  user_id: string;
  email: string;
  username: string;
  role: UserRole;
  effective_role?: UserRole;
  tenant_id: string;
  tenant_ids: string[];
  home_tenant_id?: string | null;
  sso_workspace_id?: string;
  tenant_roles?: Record<string, UserRole>;
  avatar_color: string;
  avatar_url?: string;
  bio?: string;
  title?: string;
  is_active: boolean;
  access_status?: "active" | "disabled" | "banned";
  access_reason?: string;
  permissions: string[];
  created_at: string;
  email_verified?: boolean;
  required_terms_version?: string | null;
  oauth_accounts?: { provider: string; email: string; linked_at: string }[];
  passkeys?: { credential_id: string; name: string; created_at: string }[];
  profile_visibility?: "public" | "private";
  people_enabled?: boolean;
}

export interface DemoStatusInfo {
  enabled: boolean;
  workspace_name: string;
  reset_interval_hours: number;
  readonly: boolean;
  max_chat_turns: number;
  max_chat_message_chars: number;
  allowed_benchmark_datasets: string[];
}

export interface AuthStatusResponse {
  initialized: boolean;
  total_users: number;
  total_tenants: number;
  allow_open_signup: boolean;
  default_signup_role: "member" | "viewer" | "pending";
  min_password_length: number;
  session_ttl_hours: number;
  allowed_email_domains: string[];
  allow_workspace_creation: boolean;
  current_user: UserView | null;
  active_tenant: TenantView | null;
  tenants: TenantView[];
  demo_mode?: boolean;
  demo?: DemoStatusInfo;
  login_prism_stage?: boolean;
  platform_contact_email?: string | null;
  access_block?: {
    code: "access_blocked";
    scope: "user" | "workspace";
    status: "disabled" | "banned";
    reason?: string;
    message?: string;
    appeal_email?: string;
    recovery_tenant_ids?: string[];
    tenant_id?: string;
  } | null;
  appeal_contact_user_id?: string;
}

export interface PasskeyCreationOptions {
  challenge: string;
  rp: { name: string; id: string };
  user: { id: string; name: string; displayName: string };
  pubKeyCredParams: { type: "public-key"; alg: number }[];
  timeout: number;
  attestation: "none";
  authenticatorSelection: {
    residentKey: "preferred";
    userVerification: "preferred";
  };
  excludeCredentials: { type: "public-key"; id: string }[];
}

export interface PasskeyRequestOptions {
  challenge: string;
  timeout: number;
  rpId: string;
  userVerification: "preferred";
}

export interface PasskeyVerifyPayload {
  id: string;
  name?: string;
  response: Record<string, string>;
}

export interface PeopleMember {
  user_id: string;
  username: string;
  email: string;
  avatar_url: string;
  avatar_color?: string;
  role: string;
  profile_public: boolean;
  title?: string;
  bio?: string;
}

export interface PublicProfile {
  user_id: string;
  username: string;
  email: string;
  avatar_url: string;
  avatar_color: string;
  title: string;
  bio: string;
}

export interface JoinLink {
  link_id: string;
  role: string;
  expires_at: string;
  expired: boolean;
  max_uses: number;
  use_count: number;
  created_at: string;
  token: string;
  url: string;
}

export interface JoinLinkPreview {
  workspace: string;
  role: string;
  expires_at: string;
  remaining_uses: number;
}

export interface PeopleInvite {
  invite_id: string;
  tenant_id: string;
  workspace: string;
  role: string;
  inviter: string;
  expires_at: string;
  created_at: string;
}

export interface PeopleDirectory {
  members: PeopleMember[];
  incoming: PeopleInvite[];
}

export interface CustomOauthProvider {
  id: string;
  name: string;
  enabled: boolean;
  client_id: string;
  has_secret: boolean;
  authorize_url: string;
  token_url: string;
  userinfo_url: string;
  issuer: string;
  jwks_url: string;
  token_auth_method: "client_secret_post" | "client_secret_basic";
  configuration_error: string;
  scopes: string;
  icon_url: string;
  callback_url: string;
}

export interface AuthProviders {
  github: boolean;
  google: boolean;
  passkey: boolean;
  email_verification: boolean;
  password_reset: boolean;
  custom: { id: string; name: string; has_icon: boolean }[];
}

export interface WorkspaceInviteResult {
  status: "joined" | "invited";
  email: string;
  role: string;
  tenant_id: string;
  invite_id?: string;
  token?: string;
  invite_url?: string;
  email_sent?: boolean;
  expires_at?: string;
}

export interface IdentityProviderConfig {
  enabled: boolean;
  client_id: string;
  has_secret: boolean;
  callback_url: string;
}

export interface IdentityConfig {
  public_base_url: string;
  resolved_base_url: string;
  oauth: {
    github: IdentityProviderConfig;
    google: IdentityProviderConfig;
    custom: CustomOauthProvider[];
  };
  smtp: {
    enabled: boolean;
    host: string;
    port: number;
    username: string;
    from_address: string;
    from_name: string;
    security: "starttls" | "ssl" | "none";
    require_verification: boolean;
    allow_password_reset: boolean;
    has_password: boolean;
  };
}

export interface IdentityConfigUpdate {
  public_base_url?: string;
  oauth?: {
    github?: { enabled?: boolean; client_id?: string; client_secret?: string; clear_secret?: boolean };
    google?: { enabled?: boolean; client_id?: string; client_secret?: string; clear_secret?: boolean };
    custom?: {
      id?: string;
      name: string;
      enabled?: boolean;
      client_id?: string;
      client_secret?: string;
      clear_secret?: boolean;
      authorize_url?: string;
      token_url?: string;
      userinfo_url?: string;
      issuer?: string;
      jwks_url?: string;
      token_auth_method?: "client_secret_post" | "client_secret_basic";
      scopes?: string;
      icon_url?: string;
    }[];
  };
  smtp?: Record<string, string | number | boolean>;
}

export interface InfrastructureItem {
  id: string;
  name: string;
  active: boolean;
  mode: string;
  endpoint: string;
}

