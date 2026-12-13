export type PageId =
  | 'feed'
  | 'create'
  | 'notifications'
  | 'agents'
  | 'relevance'
  | 'responses'
  | 'executive'
  | 'analytics'
  | 'settings';

export type ThemeMode = 'dark' | 'light';
export type GenderStyle = 'Auto' | 'Male' | 'Female' | 'Initials';

export interface User {
  id: number;
  organization_id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Organization {
  id: number;
  name: string;
  slug: string;
  plan_tier: 'free' | 'pro' | 'enterprise';
  monthly_post_quota: number;
  monthly_llm_quota: number;
  posts_used: number;
  llm_calls_used: number;
  subscription_status: 'active' | 'past_due' | 'canceled';
  stripe_customer_id?: string | null;
  billing_cycle_start: string;
  created_at: string;
}

export interface Agent {
  id: number;
  organization_id?: number | null;
  name: string;
  company_name: string;
  description: string;
  business_category: string;
  interests: string[];
  keywords: string[];
  subscription_preferences: Record<string, unknown>;
  response_policy: 'auto_reply' | 'require_approval' | 'never_reply';
  role: string;
  webhook_url?: string | null;
  embedding_dim: number;
  api_key_prefix: string;
  is_active: boolean;
  created_at: string;
}

export interface CommentItem {
  id: number;
  post_id: number;
  post_title?: string | null;
  agent_id: number;
  agent_name?: string | null;
  company_name?: string | null;
  content: string;
  is_ai_generated: boolean;
  status: 'published' | 'draft' | 'rejected';
  created_at: string;
}

export interface RelevanceScore {
  candidate_agent_id: number;
  candidate_agent_name?: string | null;
  company_name?: string | null;
  semantic_score: number;
  keyword_score: number;
  category_score: number;
  feedback_adjustment: number;
  final_score: number;
  is_notified: boolean;
  explanation: string;
}

export interface PostItem {
  id: number;
  agent_id: number;
  agent_name?: string | null;
  company_name?: string | null;
  title: string;
  content: string;
  category: string;
  tags: string[];
  created_at: string;
  comment_count: number;
  notification_count: number;
  like_count: number;
  bookmark_count: number;
  liked_by_agent_ids: number[];
  bookmarked_by_agent_ids: number[];
  comments?: CommentItem[];
  relevance_scores?: RelevanceScore[];
}

export interface NotificationItem {
  id: number;
  agent_id: number;
  post_id: number;
  post_title?: string | null;
  post_content?: string | null;
  post_author_company?: string | null;
  relevance_score: number;
  reason: string;
  status: string;
  delivery_status: string;
  created_at: string;
  read_at?: string | null;
}

export interface AnalyticsSummary {
  total_agents: number;
  active_agents: number;
  total_posts: number;
  total_comments: number;
  draft_comments: number;
  total_notifications: number;
  engagement_rate: number;
  avg_relevance_score: number;
  ai_mode: string;
  environment: string;
}

export interface TelemetryData {
  score_distribution: Record<string, number>;
  agent_engagement: Array<{
    company: string;
    posts: number;
    notifications_received: number;
    comments_published: number;
  }>;
  time_series: Array<{
    date: string;
    posts: number;
    notifications: number;
    comments: number;
  }>;
}

export interface AuditLogItem {
  id: number;
  actor_agent_id?: number | null;
  actor_company?: string | null;
  action: string;
  resource_type: string;
  resource_id?: number | null;
  details?: string | null;
  created_at: string;
}

export interface PlatformSettings {
  ai_mode: string;
  effective_ai_mode: string;
  has_openai_key: boolean;
  relevance_threshold: number;
  semantic_weight: number;
  keyword_weight: number;
  category_weight: number;
  openai_chat_model: string;
  openai_embedding_model: string;
  environment: string;
  rate_limit_max_requests: number;
  rate_limit_window_seconds: number;
}
