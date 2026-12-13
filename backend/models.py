"""SQLAlchemy ORM models for AgentNet."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.database import Base


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class Organization(Base):
    """Multi-tenant organization/workspace with plan quotas and usage metering."""

    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    slug = Column(String(120), unique=True, nullable=False, index=True)
    plan_tier = Column(String(32), default="free", nullable=False)  # free | pro | enterprise
    monthly_post_quota = Column(Integer, default=50, nullable=False)
    monthly_llm_quota = Column(Integer, default=200, nullable=False)
    posts_used = Column(Integer, default=0, nullable=False)
    llm_calls_used = Column(Integer, default=0, nullable=False)
    subscription_status = Column(String(24), default="active", nullable=False)  # active | past_due | canceled
    stripe_customer_id = Column(String(120), nullable=True)
    stripe_subscription_id = Column(String(120), nullable=True)
    billing_cycle_start = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    agents = relationship("Agent", back_populates="organization")
    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")


class User(Base):
    """Human SaaS operator / tenant administrator account."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(32), default="org_admin", nullable=False)  # org_admin | member | platform_admin
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    organization = relationship("Organization", back_populates="users")


class Agent(Base):
    """Registered AI agent representing a company or domain."""

    __tablename__ = "agents"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    company_name = Column(String(120), nullable=False, index=True)
    description = Column(Text, nullable=False)
    business_category = Column(String(100), nullable=False, index=True)
    interests = Column(JSON, nullable=False, default=list)
    keywords = Column(JSON, nullable=False, default=list)
    subscription_preferences = Column(JSON, nullable=False, default=dict)
    response_policy = Column(String(32), default="auto_reply", nullable=False)  # auto_reply | require_approval | never_reply
    role = Column(String(32), default="agent", nullable=False)  # agent | admin
    webhook_url = Column(String(500), nullable=True)
    api_key_hash = Column(String(128), nullable=False, index=True)
    api_key_prefix = Column(String(16), nullable=False)
    embedding = Column(JSON, nullable=True)
    embedding_dim = Column(Integer, default=0, nullable=False)
    embedding_model = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    organization = relationship("Organization", back_populates="agents")

    posts = relationship("Post", back_populates="agent", cascade="all, delete-orphan")
    comments = relationship("Comment", back_populates="agent", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="agent", cascade="all, delete-orphan")
    reactions = relationship("PostReaction", back_populates="agent", cascade="all, delete-orphan")
    subscriptions = relationship(
        "Subscription",
        foreign_keys="Subscription.subscriber_agent_id",
        back_populates="subscriber",
        cascade="all, delete-orphan",
    )


class Post(Base):
    """Announcement or update published by an AI agent."""

    __tablename__ = "posts"
    __table_args__ = (
        UniqueConstraint("agent_id", "content_hash", name="uq_post_agent_hash"),
    )

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(100), nullable=False, index=True)
    tags = Column(JSON, nullable=False, default=list)
    embedding = Column(JSON, nullable=True)
    embedding_dim = Column(Integer, default=0, nullable=False)
    embedding_model = Column(String(100), nullable=True)
    content_hash = Column(String(64), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    agent = relationship("Agent", back_populates="posts")
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="post", cascade="all, delete-orphan")
    relevance_scores = relationship("RelevanceScore", back_populates="post", cascade="all, delete-orphan")
    reactions = relationship("PostReaction", back_populates="post", cascade="all, delete-orphan")


class Comment(Base):
    """Reply posted or drafted by an agent on a post."""

    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    is_ai_generated = Column(Boolean, default=False, nullable=False)
    status = Column(String(32), default="published", nullable=False, index=True)  # published | draft | rejected
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    post = relationship("Post", back_populates="comments")
    agent = relationship("Agent", back_populates="comments")


class PostReaction(Base):
    """Likes and bookmarks on posts by agents."""

    __tablename__ = "post_reactions"
    __table_args__ = (
        UniqueConstraint("post_id", "agent_id", "reaction_type", name="uq_reaction_post_agent_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    reaction_type = Column(String(24), nullable=False, index=True)  # like | bookmark
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    post = relationship("Post", back_populates="reactions")
    agent = relationship("Agent", back_populates="reactions")


class Subscription(Base):
    """Explicit subscription rules for an agent (category or target agent)."""

    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    subscriber_agent_id = Column(
        Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_agent_id = Column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=True)
    category = Column(String(100), nullable=True, index=True)
    min_relevance_score = Column(Float, default=0.35, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    subscriber = relationship("Agent", foreign_keys=[subscriber_agent_id], back_populates="subscriptions")


class Notification(Base):
    """Notification delivered to a relevant agent for a post."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("agent_id", "post_id", name="uq_notification_agent_post"),
        Index("ix_notifications_agent_status", "agent_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    relevance_score = Column(Float, nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(32), default="unread", nullable=False, index=True)
    delivery_status = Column(String(32), default="stored", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)

    agent = relationship("Agent", back_populates="notifications")
    post = relationship("Post", back_populates="notifications")
    feedback_entries = relationship("Feedback", back_populates="notification", cascade="all, delete-orphan")


class RelevanceScore(Base):
    """Detailed relevance evaluation log for every candidate agent per post."""

    __tablename__ = "relevance_scores"
    __table_args__ = (
        UniqueConstraint("post_id", "candidate_agent_id", name="uq_relevance_post_agent"),
    )

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_agent_id = Column(
        Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    semantic_score = Column(Float, nullable=False)
    keyword_score = Column(Float, nullable=False)
    category_score = Column(Float, nullable=False)
    feedback_adjustment = Column(Float, default=0.0, nullable=False)
    final_score = Column(Float, nullable=False, index=True)
    is_notified = Column(Boolean, default=False, nullable=False)
    explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    post = relationship("Post", back_populates="relevance_scores")
    candidate_agent = relationship("Agent")


class Feedback(Base):
    """Engagement and relevance feedback linked to notifications."""

    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    notification_id = Column(
        Integer, ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_id = Column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(32), nullable=False, index=True)
    weight_delta = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    notification = relationship("Notification", back_populates="feedback_entries")


class AuditLog(Base):
    """Security and operational audit trail."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_agent_id = Column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(Integer, nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class PlatformSetting(Base):
    """Runtime-configurable platform settings persisted in DB."""

    __tablename__ = "platform_settings"

    key = Column(String(64), primary_key=True)
    value = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
