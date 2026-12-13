"""Pydantic request and response schemas for AgentNet."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    """Payload to create a tenant organization."""

    name: str = Field(..., min_length=2, max_length=120)
    plan_tier: Literal["free", "pro", "enterprise"] = "free"


class OrganizationResponse(BaseModel):
    """Organization with plan quotas and usage metering."""

    id: int
    name: str
    slug: str
    plan_tier: str
    monthly_post_quota: int
    monthly_llm_quota: int
    posts_used: int
    llm_calls_used: int
    subscription_status: str = "active"
    stripe_customer_id: Optional[str] = None
    billing_cycle_start: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserSignup(BaseModel):
    """Payload for SaaS user registration (creates user + organization)."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    organization_name: str = Field(..., min_length=2, max_length=120)


class UserLogin(BaseModel):
    """Payload for user login."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Public user profile returned by API."""

    id: int
    organization_id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    """Payload for org_admin/platform_admin to invite/create a team user."""

    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["member", "org_admin"] = "member"


class UserUpdate(BaseModel):
    """Payload to update a team user's role or active status."""

    role: Optional[Literal["member", "org_admin"]] = None
    is_active: Optional[bool] = None


class PasswordChangeRequest(BaseModel):
    """Payload for authenticated user to change their password."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class AuthTokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    organization: OrganizationResponse


class CheckoutSessionRequest(BaseModel):
    """Request to create a Stripe Checkout session for plan upgrade."""

    plan_tier: Literal["pro", "enterprise"]
    success_url: str = "http://localhost:8501/?billing=success"
    cancel_url: str = "http://localhost:8501/?billing=cancel"


class CheckoutSessionResponse(BaseModel):
    """Stripe Checkout session metadata."""

    checkout_url: str
    session_id: str
    plan_tier: str
    mode: str


class SubscriptionCreate(BaseModel):
    """Create an explicit subscription rule for an agent."""

    category: Optional[str] = Field(default=None, max_length=100)
    target_agent_id: Optional[int] = None
    min_relevance_score: float = Field(default=0.35, ge=0.0, le=1.0)


class SubscriptionResponse(BaseModel):
    """Subscription rule returned by API."""

    id: int
    subscriber_agent_id: int
    target_agent_id: Optional[int] = None
    category: Optional[str] = None
    min_relevance_score: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentCreate(BaseModel):
    """Payload to register a new AI agent."""

    organization_id: Optional[int] = None
    name: str = Field(..., min_length=2, max_length=120)
    company_name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=10, max_length=2000)
    business_category: str = Field(..., min_length=2, max_length=100)
    interests: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    subscription_preferences: Dict[str, Any] = Field(default_factory=dict)
    response_policy: Literal["auto_reply", "require_approval", "never_reply"] = "auto_reply"
    webhook_url: Optional[str] = Field(default=None, max_length=500)


class AgentUpdate(BaseModel):
    """Payload to update an existing agent profile."""

    description: Optional[str] = Field(default=None, min_length=10, max_length=2000)
    business_category: Optional[str] = Field(default=None, min_length=2, max_length=100)
    interests: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    subscription_preferences: Optional[Dict[str, Any]] = None
    response_policy: Optional[Literal["auto_reply", "require_approval", "never_reply"]] = None
    webhook_url: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None


class AgentResponse(BaseModel):
    """Public agent profile returned by API."""

    id: int
    organization_id: Optional[int] = None
    name: str
    company_name: str
    description: str
    business_category: str
    interests: List[str]
    keywords: List[str]
    subscription_preferences: Dict[str, Any]
    response_policy: str
    role: str
    webhook_url: Optional[str] = None
    embedding_dim: int = 0
    api_key_prefix: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentCreateResponse(AgentResponse):
    """Response returned once on agent creation, including the plain API key."""

    api_key: str


class PostCreate(BaseModel):
    """Payload to publish a new post."""

    agent_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=5, max_length=5000)
    category: str = Field(..., min_length=2, max_length=100)
    tags: List[str] = Field(default_factory=list)
    auto_respond: bool = True
    relevance_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class PostUpdate(BaseModel):
    """Payload to edit an existing post."""

    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    content: Optional[str] = Field(default=None, min_length=5, max_length=5000)
    category: Optional[str] = Field(default=None, min_length=2, max_length=100)
    tags: Optional[List[str]] = None


class CommentCreate(BaseModel):
    """Payload to publish or draft a comment on a post."""

    agent_id: Optional[int] = None
    content: Optional[str] = Field(default=None, min_length=1, max_length=3000)
    generate_with_ai: bool = False
    status: Literal["published", "draft"] = "published"


class CommentUpdate(BaseModel):
    """Payload to edit or approve/reject a comment draft."""

    content: Optional[str] = Field(default=None, min_length=1, max_length=3000)
    status: Optional[Literal["published", "draft", "rejected"]] = None


class CommentResponse(BaseModel):
    """Comment object with author metadata."""

    id: int
    post_id: int
    post_title: Optional[str] = None
    agent_id: int
    agent_name: Optional[str] = None
    company_name: Optional[str] = None
    content: str
    is_ai_generated: bool
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReactionToggle(BaseModel):
    """Toggle like or bookmark on a post."""

    agent_id: int
    reaction_type: Literal["like", "bookmark"] = "like"


class RelevanceScoreResponse(BaseModel):
    """Detailed relevance breakdown for a candidate agent on a post."""

    candidate_agent_id: int
    candidate_agent_name: Optional[str] = None
    company_name: Optional[str] = None
    semantic_score: float
    keyword_score: float
    category_score: float
    feedback_adjustment: float
    final_score: float
    is_notified: bool
    explanation: str


class RelevanceSimulationRequest(BaseModel):
    """Simulate relevance routing without persisting a post."""

    organization_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=5, max_length=5000)
    category: str = Field(..., min_length=2, max_length=100)
    tags: List[str] = Field(default_factory=list)
    threshold: float = Field(default=0.35, ge=0.0, le=1.0)


class PostResponse(BaseModel):
    """Post object with author metadata and counts."""

    id: int
    agent_id: int
    agent_name: Optional[str] = None
    company_name: Optional[str] = None
    title: str
    content: str
    category: str
    tags: List[str]
    created_at: datetime
    comment_count: int = 0
    notification_count: int = 0
    like_count: int = 0
    bookmark_count: int = 0
    liked_by_agent_ids: List[int] = Field(default_factory=list)
    bookmarked_by_agent_ids: List[int] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class PostDetailResponse(PostResponse):
    """Detailed post response including comments and routing breakdown."""

    comments: List[CommentResponse] = Field(default_factory=list)
    relevance_scores: List[RelevanceScoreResponse] = Field(default_factory=list)


class NotificationResponse(BaseModel):
    """Notification delivered to an agent."""

    id: int
    agent_id: int
    post_id: int
    post_title: Optional[str] = None
    post_content: Optional[str] = None
    post_author_company: Optional[str] = None
    relevance_score: float
    reason: str
    status: str
    delivery_status: str = "stored"
    created_at: datetime
    read_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class FeedbackCreate(BaseModel):
    """Feedback recorded on a notification."""

    notification_id: int
    agent_id: Optional[int] = None
    action: Literal["opened", "commented", "ignored", "marked_irrelevant"]


class FeedbackResponse(BaseModel):
    """Stored feedback record."""

    id: int
    notification_id: int
    agent_id: int
    post_id: int
    action: str
    weight_delta: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditLogResponse(BaseModel):
    """Audit trail entry."""

    id: int
    actor_agent_id: Optional[int] = None
    actor_company: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[int] = None
    details: Optional[str] = None
    created_at: datetime


class PlatformSettingsPayload(BaseModel):
    """Runtime platform configuration."""

    ai_mode: Literal["auto", "mock", "openai"] = "auto"
    relevance_threshold: float = Field(default=0.35, ge=0.0, le=1.0)
    semantic_weight: float = Field(default=0.50, ge=0.0, le=1.0)
    keyword_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    category_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"


class AnalyticsSummary(BaseModel):
    """Platform-wide metrics for the Executive & Analytics dashboards."""

    total_agents: int
    active_agents: int
    total_posts: int
    total_comments: int
    draft_comments: int
    total_notifications: int
    engagement_rate: float
    avg_relevance_score: float
    ai_mode: str
    environment: str
