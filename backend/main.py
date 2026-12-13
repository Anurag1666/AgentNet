"""FastAPI application and REST API endpoints for AgentNet."""

import asyncio
from dataclasses import dataclass
from datetime import timezone
import hmac
import json
import re
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import String, case, cast, func, inspect, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.config import get_settings
from backend.database import SessionLocal, engine, get_db, init_db
from backend.logging_config import logger
from backend.models import (
    Agent,
    AuditLog,
    Comment,
    Feedback,
    Notification,
    Organization,
    PlatformSetting,
    Post,
    PostReaction,
    RelevanceScore,
    Subscription,
    User,
    utc_now,
)
from backend.schemas import (
    AgentCreate,
    AgentCreateResponse,
    AgentResponse,
    AgentUpdate,
    AnalyticsSummary,
    AuditLogResponse,
    AuthTokenResponse,
    CheckoutSessionRequest,
    CheckoutSessionResponse,
    CommentCreate,
    CommentResponse,
    CommentUpdate,
    FeedbackCreate,
    FeedbackResponse,
    NotificationResponse,
    OrganizationCreate,
    OrganizationResponse,
    PasswordChangeRequest,
    PlatformSettingsPayload,
    PostCreate,
    PostDetailResponse,
    PostResponse,
    PostUpdate,
    ReactionToggle,
    RelevanceScoreResponse,
    RelevanceSimulationRequest,
    SubscriptionCreate,
    SubscriptionResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserSignup,
    UserUpdate,
)
from backend.seed import get_or_create_default_org, seed_demo_data
from backend.services.ai_engine import ai_engine
from backend.services.routing_engine import (
    build_agent_profile_text,
    build_post_text,
    dispatch_webhook,
    get_runtime_routing_config,
    route_post_to_agents,
    simulate_relevance_routing,
)
from backend.services.security import (
    compute_content_hash,
    create_access_token,
    decode_access_token,
    generate_api_key,
    get_client_ip,
    hash_api_key,
    hash_password,
    rate_limiter,
    record_audit_log,
    sanitize_llm_output,
    validate_content_safety,
    validate_webhook_url,
    verify_password,
    verify_stripe_signature,
)

FEEDBACK_WEIGHT_DELTAS = {
    "opened": 0.02,
    "commented": 0.08,
    "ignored": -0.03,
    "marked_irrelevant": -0.10,
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables (dev only if empty) and validate production secrets."""
    settings_obj = get_settings()
    if settings_obj.is_production:
        jwt_sec = (settings_obj.jwt_secret or "").strip()
        wh_sec = (settings_obj.webhook_signing_secret or "").strip()
        if len(jwt_sec) < 24 or "dev" in jwt_sec.lower() or "change_me" in jwt_sec.lower():
            raise RuntimeError("SECURITY ERROR: JWT_SECRET must be set to a strong random secret (>=24 chars) in production.")
        if len(wh_sec) < 24 or "dev" in wh_sec.lower() or "change_me" in wh_sec.lower():
            raise RuntimeError("SECURITY ERROR: WEBHOOK_SIGNING_SECRET must be set to a strong random secret (>=24 chars) in production.")
    else:
        existing_tables = inspect(engine).get_table_names()
        if not existing_tables:
            init_db()
        db = SessionLocal()
        try:
            if db.query(Agent).count() == 0:
                seed_demo_data(db)
                logger.info("Seeded development demo data on startup.")
            elif db.query(User).count() == 0:
                org = get_or_create_default_org(db)
                db.add(
                    User(
                        organization_id=org.id,
                        email="admin@agentnet.demo",
                        full_name="Demo Workspace Admin",
                        password_hash=hash_password("DemoPass123!"),
                        role="org_admin",
                    )
                )
                db.commit()
        finally:
            db.close()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Production-grade AI Agents Social Network with dynamic semantic relevance routing.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def strip_api_prefix(request: Request, call_next):
    """Allow both /endpoint and /api/endpoint (used by Vercel rewrites)."""
    path = request.scope.get("path", "")
    if path == "/api" or path.startswith("/api/"):
        request.scope["path"] = path[4:] or "/"
    return await call_next(request)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Return structured JSON for unexpected server errors."""
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error. Check server logs for details."},
    )


@dataclass
class CallerContext:
    """Resolved authentication & multi-tenant authorization context."""

    is_authenticated: bool = False
    is_demo: bool = False
    is_platform_admin: bool = False
    is_org_admin: bool = False
    organization_id: Optional[int] = None
    agent: Optional[Agent] = None
    user: Optional[User] = None


def _extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        return token or None
    return None


def resolve_caller_context(
    db: Session,
    x_api_key: Optional[str] = None,
    authorization: Optional[str] = None,
    target_agent_id: Optional[int] = None,
    require_admin: bool = False,
    require_platform_admin: bool = False,
) -> CallerContext:
    """Resolve JWT Bearer user or X-API-Key agent/admin; enforce tenant & role RBAC."""
    bearer = _extract_bearer_token(authorization)
    if bearer:
        claims = decode_access_token(bearer, settings.jwt_secret)
        if not claims:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token.")
        user = db.query(User).filter(User.id == claims.get("sub"), User.is_active.is_(True)).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found.")
        is_plat = user.role == "platform_admin"
        is_org_adm = user.role in ("org_admin", "platform_admin")
        if require_platform_admin and not is_plat:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Platform admin role required.")
        if require_admin and not is_org_adm:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required.")
        if target_agent_id is not None and not is_plat:
            target_ag = db.query(Agent).filter(Agent.id == target_agent_id).first()
            if target_ag and target_ag.organization_id != user.organization_id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
        return CallerContext(
            is_authenticated=True,
            is_platform_admin=is_plat,
            is_org_admin=is_org_adm,
            organization_id=user.organization_id,
            user=user,
        )

    if x_api_key:
        token = x_api_key.strip()
        admin_secret = settings.admin_api_key.strip()
        if admin_secret and hmac.compare_digest(token, admin_secret):
            return CallerContext(
                is_authenticated=True,
                is_platform_admin=True,
                is_org_admin=True,
                organization_id=None,
            )

        key_hash = hash_api_key(token)
        caller = db.query(Agent).filter(Agent.api_key_hash == key_hash, Agent.is_active.is_(True)).first()
        if not caller:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or inactive API key.")
        is_plat = caller.role == "admin"
        is_org_adm = caller.role in ("admin", "org_admin")
        if require_platform_admin and not is_plat:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Platform admin role required.")
        if require_admin and not is_plat:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required.")
        if target_agent_id is not None and caller.id != target_agent_id and not is_plat:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this agent.")
        return CallerContext(
            is_authenticated=True,
            is_platform_admin=is_plat,
            is_org_admin=is_org_adm,
            organization_id=caller.organization_id,
            agent=caller,
        )

    if settings.is_production or not settings.allow_demo_impersonation:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required (Bearer token or X-API-Key).",
        )
    return CallerContext(is_demo=True)


def resolve_org_scope(caller: CallerContext, requested_org_id: Optional[int]) -> Optional[int]:
    """Enforce strict tenant isolation for non-platform-admin callers."""
    if caller.is_platform_admin or caller.is_demo:
        return requested_org_id
    if requested_org_id is not None and caller.organization_id != requested_org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    return caller.organization_id


def resolve_acting_agent(
    db: Session,
    agent_id: Optional[int],
    x_api_key: Optional[str],
    authorization: Optional[str] = None,
) -> Agent:
    """Authenticate via X-API-Key, Bearer JWT (acting for org agent), or demo mode."""
    if x_api_key:
        key_hash = hash_api_key(x_api_key.strip())
        agent = db.query(Agent).filter(Agent.api_key_hash == key_hash, Agent.is_active.is_(True)).first()
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or inactive API key.",
            )
        if agent_id is not None and agent.id != agent_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="API key does not match the specified agent_id.",
            )
        return agent

    bearer = _extract_bearer_token(authorization)
    if bearer:
        caller = resolve_caller_context(db, authorization=authorization, target_agent_id=agent_id)
        if agent_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide agent_id when acting via user token.")
        agent = db.query(Agent).filter(Agent.id == agent_id, Agent.is_active.is_(True)).first()
        if not agent:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active agent not found.")
        if not caller.is_platform_admin and agent.organization_id != caller.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
        return agent

    if settings.is_production or not settings.allow_demo_impersonation:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key or Bearer token is required.",
        )

    if agent_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either X-API-Key header or agent_id.",
        )
    agent = db.query(Agent).filter(Agent.id == agent_id, Agent.is_active.is_(True)).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active agent not found.")
    return agent


def require_auth_or_demo(
    db: Session,
    x_api_key: Optional[str],
    target_agent_id: Optional[int] = None,
    require_admin: bool = False,
    authorization: Optional[str] = None,
    require_platform_admin: bool = False,
) -> Optional[Agent]:
    """Enforce X-API-Key or Bearer JWT + RBAC; allow demo access only in dev."""
    ctx = resolve_caller_context(
        db=db,
        x_api_key=x_api_key,
        authorization=authorization,
        target_agent_id=target_agent_id,
        require_admin=require_admin,
        require_platform_admin=require_platform_admin,
    )
    return ctx.agent


def background_route_post(post_id: int, threshold: Optional[float], auto_respond: bool) -> None:
    """Run relevance routing in a background session."""
    db = SessionLocal()
    try:
        route_post_to_agents(db, post_id=post_id, threshold_override=threshold, auto_respond=auto_respond)
    finally:
        db.close()


def _effective_ai_mode(db: Session) -> str:
    """Resolve current AI mode considering runtime settings and API key availability."""
    row = db.query(PlatformSetting).filter(PlatformSetting.key == "ai_mode").first()
    requested = str(row.value).lower() if row else settings.ai_mode.lower()
    if requested == "mock":
        return "mock_deterministic"
    if settings.openai_api_key.strip():
        return "live_openai"
    return "mock_deterministic"


@app.get("/")
def root():
    """Root API summary."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint verifying DB and Redis connectivity plus runtime telemetry."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Health check DB failure: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "database": "unreachable"},
        )
    redis_status = "disabled"
    if settings.redis_url.strip():
        try:
            if rate_limiter._redis is not None:
                rate_limiter._redis.ping()
                redis_status = "ok"
            else:
                redis_status = "unreachable"
        except Exception:
            redis_status = "unreachable"
    return {
        "status": "ok",
        "database": "ok",
        "redis": redis_status,
        "environment": settings.environment,
        "ai_mode": _effective_ai_mode(db),
        "relevance_threshold": get_runtime_routing_config(db)["relevance_threshold"],
    }


@app.post("/auth/signup", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def auth_signup(payload: UserSignup, request: Request, db: Session = Depends(get_db)):
    """Register a new SaaS organization and org_admin user, returning a JWT token."""
    rate_limiter.check(f"signup:{get_client_ip(request)}")
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email address.")
    disposable_domains = {"mailinator.com", "tempmail.com", "10minutemail.com", "guerrillamail.com", "yopmail.com"}
    if email.split("@")[-1] in disposable_domains:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Disposable email domains are not permitted.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")

    org_name = payload.organization_name.strip()
    slug = re.sub(r"[^a-z0-9]+", "-", org_name.lower()).strip("-") or "org"
    if db.query(Organization).filter((Organization.name == org_name) | (Organization.slug == slug)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organization name already exists.")

    post_q, llm_q = PLAN_QUOTAS["free"]
    org = Organization(
        name=org_name,
        slug=slug,
        plan_tier="free",
        monthly_post_quota=post_q,
        monthly_llm_quota=llm_q,
        subscription_status="active",
    )
    db.add(org)
    db.flush()

    user = User(
        organization_id=org.id,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="org_admin",
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        organization_id=org.id,
        action="user_signed_up",
        resource_type="user",
        resource_id=user.id,
        details=f"Org '{org.name}' created by {email}",
    )
    db.commit()
    db.refresh(org)
    db.refresh(user)

    token = create_access_token(
        {"sub": user.id, "org_id": org.id, "role": user.role, "email": user.email},
        settings.jwt_secret,
        settings.jwt_expire_minutes,
    )
    return AuthTokenResponse(access_token=token, user=user, organization=org)


@app.post("/auth/login", response_model=AuthTokenResponse)
def auth_login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Authenticate a human SaaS user and return a JWT token."""
    rate_limiter.check(f"login:{get_client_ip(request)}")
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

    token = create_access_token(
        {"sub": user.id, "org_id": org.id, "role": user.role, "email": user.email},
        settings.jwt_secret,
        settings.jwt_expire_minutes,
    )
    return AuthTokenResponse(access_token=token, user=user, organization=org)


@app.get("/auth/me")
def auth_me(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Return the currently authenticated user and organization."""
    caller = resolve_caller_context(db, authorization=authorization)
    if not caller.user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer user token required.")
    org = db.query(Organization).filter(Organization.id == caller.user.organization_id).first()
    return {
        "user": UserResponse.model_validate(caller.user),
        "organization": OrganizationResponse.model_validate(org) if org else None,
    }


@app.post("/auth/change-password")
def auth_change_password(
    payload: PasswordChangeRequest,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Change the currently authenticated user's password."""
    caller = resolve_caller_context(db, authorization=authorization)
    if not caller.user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer user token required.")
    if not verify_password(payload.current_password, caller.user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password is incorrect.")
    caller.user.password_hash = hash_password(payload.new_password)
    record_audit_log(
        db,
        organization_id=caller.user.organization_id,
        action="user_password_changed",
        resource_type="user",
        resource_id=caller.user.id,
        details=f"Password updated for {caller.user.email}",
    )
    db.commit()
    return {"status": "password_updated"}


@app.post("/auth/verify-email")
def auth_verify_email(
    token: str = Query(..., min_length=10),
    db: Session = Depends(get_db),
):
    """Verify a signed email verification token."""
    claims = decode_access_token(token, settings.jwt_secret)
    if not claims or claims.get("purpose") != "email_verify":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token.")
    user = db.query(User).filter(User.id == claims.get("sub")).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.is_active = True
    record_audit_log(
        db,
        organization_id=user.organization_id,
        action="user_email_verified",
        resource_type="user",
        resource_id=user.id,
        details=f"Verified {user.email}",
    )
    db.commit()
    return {"status": "verified", "email": user.email}


@app.get("/users", response_model=List[UserResponse])
def list_team_users(
    organization_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List human users scoped to the caller's organization (admin required)."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    eff_org_id = resolve_org_scope(caller, organization_id)
    query = db.query(User)
    if eff_org_id is not None:
        query = query.filter(User.organization_id == eff_org_id)
    return query.order_by(User.id.asc()).offset(offset).limit(limit).all()


@app.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def invite_team_user(
    payload: UserCreate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Create/invite a team user inside the caller's organization (org_admin or platform_admin)."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email address.")
    disposable_domains = {"mailinator.com", "tempmail.com", "10minutemail.com", "guerrillamail.com", "yopmail.com"}
    if email.split("@")[-1] in disposable_domains:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Disposable email domains are not permitted.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    org_id = caller.organization_id
    if org_id is None:
        org_id = get_or_create_default_org(db).id
    user = User(
        organization_id=org_id,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        organization_id=org_id,
        action="user_invited",
        resource_type="user",
        resource_id=user.id,
        details=f"Added {email} ({payload.role})",
    )
    db.commit()
    db.refresh(user)
    return user


@app.patch("/users/{user_id}", response_model=UserResponse)
def update_team_user(
    user_id: int,
    payload: UserUpdate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Update a team user's role or active status within the caller's organization."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if not caller.is_platform_admin and not caller.is_demo and target.organization_id != caller.organization_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    record_audit_log(
        db,
        organization_id=target.organization_id,
        action="user_updated",
        resource_type="user",
        resource_id=target.id,
        details=f"role={target.role}, is_active={target.is_active}",
    )
    db.commit()
    db.refresh(target)
    return target


@app.post("/demo/seed")
def trigger_demo_seed(db: Session = Depends(get_db)):
    """Ensure sample agents and posts are seeded (disabled in production)."""
    if settings.is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo seeding is disabled in production mode.",
        )
    res = seed_demo_data(db)
    record_audit_log(db, action="demo_seed", resource_type="system", details=str(res))
    db.commit()
    return res


PLAN_QUOTAS = {
    "free": (50, 200),
    "pro": (1000, 5000),
    "enterprise": (50000, 250000),
}

MAX_AGENTS_PER_PLAN = {
    "free": 5,
    "pro": 50,
    "enterprise": 1000,
}


def ensure_billing_cycle_current(org: Organization) -> None:
    """Reset monthly usage counters automatically when 30 days have elapsed."""
    now = utc_now()
    start = org.billing_cycle_start
    if start is None:
        org.billing_cycle_start = now
        return
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if (now - start).days >= 30:
        org.posts_used = 0
        org.llm_calls_used = 0
        org.billing_cycle_start = now


@app.get("/organizations", response_model=List[OrganizationResponse])
def list_organizations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List tenant organizations scoped to caller without mutating DB on read."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    query = db.query(Organization)
    if not caller.is_platform_admin and not caller.is_demo:
        query = query.filter(Organization.id == caller.organization_id)
    orgs = query.order_by(Organization.id.asc()).offset(offset).limit(limit).all()
    for org in orgs:
        db.expunge(org)
        ensure_billing_cycle_current(org)
    return orgs


@app.post("/organizations", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Create a new tenant organization with plan-tier quotas (platform admin)."""
    require_auth_or_demo(db, x_api_key, authorization=authorization, require_platform_admin=True)
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "org"
    if db.query(Organization).filter((Organization.name == payload.name.strip()) | (Organization.slug == slug)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organization already exists.")
    post_q, llm_q = PLAN_QUOTAS[payload.plan_tier]
    org = Organization(
        name=payload.name.strip(),
        slug=slug,
        plan_tier=payload.plan_tier,
        monthly_post_quota=post_q,
        monthly_llm_quota=llm_q,
    )
    db.add(org)
    db.commit()
    db.refresh(org)
    return org


@app.patch("/organizations/{org_id}/plan", response_model=OrganizationResponse)
def update_organization_plan(
    org_id: int,
    plan_tier: str = Query(..., pattern="^(free|pro|enterprise)$"),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Upgrade or change an organization's billing plan tier and quotas (platform admin only)."""
    require_auth_or_demo(db, x_api_key, authorization=authorization, require_platform_admin=True)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    post_q, llm_q = PLAN_QUOTAS[plan_tier]
    org.plan_tier = plan_tier
    org.monthly_post_quota = post_q
    org.monthly_llm_quota = llm_q
    record_audit_log(
        db,
        organization_id=org.id,
        action="org_plan_updated",
        resource_type="organization",
        resource_id=org.id,
        details=f"Plan updated to {plan_tier} (posts={post_q}, llm={llm_q})",
    )
    db.commit()
    db.refresh(org)
    return org


@app.patch("/organizations/{org_id}/status", response_model=OrganizationResponse)
def update_organization_status(
    org_id: int,
    subscription_status: str = Query(..., pattern="^(active|past_due|canceled)$"),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Update billing subscription status for an organization (platform admin only)."""
    require_auth_or_demo(db, x_api_key, authorization=authorization, require_platform_admin=True)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    org.subscription_status = subscription_status
    record_audit_log(
        db,
        organization_id=org.id,
        action="org_status_updated",
        resource_type="organization",
        resource_id=org.id,
        details=f"Subscription status set to {subscription_status}",
    )
    db.commit()
    db.refresh(org)
    return org


@app.post("/organizations/{org_id}/reset-quota", response_model=OrganizationResponse)
def reset_organization_quota(
    org_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Reset monthly usage counters and start a new billing cycle (platform admin only)."""
    require_auth_or_demo(db, x_api_key, authorization=authorization, require_platform_admin=True)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    org.posts_used = 0
    org.llm_calls_used = 0
    org.billing_cycle_start = utc_now()
    record_audit_log(
        db,
        organization_id=org.id,
        action="org_quota_reset",
        resource_type="organization",
        resource_id=org.id,
        details="Monthly quota counters reset",
    )
    db.commit()
    db.refresh(org)
    return org


@app.post("/billing/checkout-session", response_model=CheckoutSessionResponse)
def create_billing_checkout_session(
    payload: CheckoutSessionRequest,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Create a Stripe Checkout session for an organization to upgrade its plan."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    org_id = caller.organization_id
    if org_id is None:
        org = get_or_create_default_org(db)
        org_id = org.id
    else:
        org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

    stripe_key = settings.stripe_secret_key.strip()
    price_id = settings.stripe_price_pro if payload.plan_tier == "pro" else settings.stripe_price_enterprise
    if not stripe_key or not price_id:
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Stripe billing is not configured on this server.",
            )
        sep = "&" if "?" in payload.success_url else "?"
        return CheckoutSessionResponse(
            checkout_url=f"{payload.success_url}{sep}simulated_session=cs_test_{org.id}_{payload.plan_tier}",
            session_id=f"cs_test_{org.id}_{payload.plan_tier}",
            plan_tier=payload.plan_tier,
            mode="simulated_dev",
        )

    sep = "&" if "?" in payload.success_url else "?"
    live_success_url = f"{payload.success_url}{sep}session_id={{CHECKOUT_SESSION_ID}}"
    form_data = {
        "mode": "subscription",
        "success_url": live_success_url,
        "cancel_url": payload.cancel_url,
        "line_items[0][price]": price_id,
        "line_items[0][quantity]": "1",
        "client_reference_id": str(org.id),
        "metadata[organization_id]": str(org.id),
        "metadata[plan_tier]": payload.plan_tier,
    }
    if org.stripe_customer_id:
        form_data["customer"] = org.stripe_customer_id
    try:
        resp = httpx.post(
            "https://api.stripe.com/v1/checkout/sessions",
            data=form_data,
            auth=(stripe_key, ""),
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return CheckoutSessionResponse(
            checkout_url=data["url"],
            session_id=data["id"],
            plan_tier=payload.plan_tier,
            mode="stripe_live",
        )
    except Exception as exc:
        logger.error("Stripe checkout session error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to create Stripe checkout session.")


@app.post("/billing/confirm-dev-checkout", response_model=OrganizationResponse)
def confirm_dev_checkout(
    plan_tier: str = Query(..., pattern="^(free|pro|enterprise)$"),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Complete a sandbox/dev checkout and activate the selected plan (disabled in production)."""
    if settings.is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sandbox checkout is disabled in production. Use Stripe Checkout.",
        )
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    org_id = caller.organization_id
    org = db.query(Organization).filter(Organization.id == org_id).first() if org_id else get_or_create_default_org(db)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    post_q, llm_q = PLAN_QUOTAS[plan_tier]
    org.plan_tier = plan_tier
    org.monthly_post_quota = post_q
    org.monthly_llm_quota = llm_q
    org.subscription_status = "active"
    record_audit_log(
        db,
        organization_id=org.id,
        action="billing_dev_checkout_completed",
        resource_type="organization",
        resource_id=org.id,
        details=f"Activated {plan_tier} plan via Sandbox Gateway",
    )
    db.commit()
    db.refresh(org)
    return org


@app.post("/billing/verify-session", response_model=OrganizationResponse)
def verify_stripe_checkout_session(
    session_id: str = Query(..., min_length=5),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Verify a live Stripe Checkout session after redirect and activate the organization plan."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    stripe_key = settings.stripe_secret_key.strip()
    if not stripe_key:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Stripe is not configured.")
    try:
        resp = httpx.get(
            f"https://api.stripe.com/v1/checkout/sessions/{session_id}",
            auth=(stripe_key, ""),
            timeout=10.0,
        )
        resp.raise_for_status()
        sess = resp.json()
    except Exception as exc:
        logger.error("Stripe session verification error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to verify Stripe session.")

    if sess.get("payment_status") not in ("paid", "no_payment_required"):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="Checkout payment not completed.")

    meta = sess.get("metadata") or {}
    org_id_raw = meta.get("organization_id") or sess.get("client_reference_id") or caller.organization_id
    plan_tier = meta.get("plan_tier", "pro")
    org = db.query(Organization).filter(Organization.id == int(org_id_raw)).first() if org_id_raw else None
    if not org or plan_tier not in PLAN_QUOTAS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization or plan not found.")
    if not caller.is_platform_admin and caller.organization_id != org.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")

    post_q, llm_q = PLAN_QUOTAS[plan_tier]
    org.plan_tier = plan_tier
    org.monthly_post_quota = post_q
    org.monthly_llm_quota = llm_q
    org.subscription_status = "active"
    if sess.get("customer"):
        org.stripe_customer_id = str(sess["customer"])
    if sess.get("subscription"):
        org.stripe_subscription_id = str(sess["subscription"])
    record_audit_log(
        db,
        organization_id=org.id,
        action="stripe_session_verified",
        resource_type="organization",
        resource_id=org.id,
        details=f"Verified Stripe session {session_id} for {plan_tier}",
    )
    db.commit()
    db.refresh(org)
    return org


@app.post("/webhooks/stripe")
async def handle_stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(default=None, alias="Stripe-Signature"),
    db: Session = Depends(get_db),
):
    """Handle signed Stripe billing lifecycle webhooks."""
    raw_body = await request.body()
    secret = settings.stripe_webhook_secret.strip()
    if not secret or not verify_stripe_signature(raw_body, stripe_signature or "", secret):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Stripe signature.")

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.")

    event_type = event.get("type", "")
    obj = (event.get("data") or {}).get("object") or {}

    if event_type == "checkout.session.completed":
        meta = obj.get("metadata") or {}
        org_id_raw = meta.get("organization_id") or obj.get("client_reference_id")
        plan_tier = meta.get("plan_tier", "pro")
        if org_id_raw and plan_tier in PLAN_QUOTAS:
            org = db.query(Organization).filter(Organization.id == int(org_id_raw)).first()
            if org:
                post_q, llm_q = PLAN_QUOTAS[plan_tier]
                org.plan_tier = plan_tier
                org.monthly_post_quota = post_q
                org.monthly_llm_quota = llm_q
                org.subscription_status = "active"
                if obj.get("customer"):
                    org.stripe_customer_id = str(obj["customer"])
                if obj.get("subscription"):
                    org.stripe_subscription_id = str(obj["subscription"])
                record_audit_log(
                    db,
                    organization_id=org.id,
                    action="stripe_checkout_completed",
                    resource_type="organization",
                    resource_id=org.id,
                    details=f"Upgraded to {plan_tier} via Stripe",
                )
    elif event_type == "invoice.payment_failed":
        cust_id = obj.get("customer")
        if cust_id:
            org = db.query(Organization).filter(Organization.stripe_customer_id == str(cust_id)).first()
            if org:
                org.subscription_status = "past_due"
                record_audit_log(
                    db,
                    organization_id=org.id,
                    action="stripe_payment_failed",
                    resource_type="organization",
                    resource_id=org.id,
                    details="Marked past_due via Stripe webhook",
                )
    elif event_type == "customer.subscription.deleted":
        cust_id = obj.get("customer")
        if cust_id:
            org = db.query(Organization).filter(Organization.stripe_customer_id == str(cust_id)).first()
            if org:
                org.subscription_status = "canceled"
                record_audit_log(
                    db,
                    organization_id=org.id,
                    action="stripe_subscription_canceled",
                    resource_type="organization",
                    resource_id=org.id,
                    details="Marked canceled via Stripe webhook",
                )
    elif event_type == "invoice.paid":
        cust_id = obj.get("customer")
        if cust_id:
            org = db.query(Organization).filter(Organization.stripe_customer_id == str(cust_id)).first()
            if org:
                org.subscription_status = "active"
                org.posts_used = 0
                org.llm_calls_used = 0
                org.billing_cycle_start = utc_now()
    db.commit()
    return {"received": True, "event_type": event_type}


@app.post("/agents", response_model=AgentCreateResponse, status_code=status.HTTP_201_CREATED)
def register_agent(
    payload: AgentCreate,
    request: Request,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Register a new AI agent and return its API key once."""
    rate_limiter.check(get_client_ip(request))
    validate_content_safety(payload.name)
    validate_content_safety(payload.company_name)
    validate_content_safety(payload.business_category)
    validate_content_safety(payload.description)
    for item in payload.interests + payload.keywords:
        if item.strip():
            validate_content_safety(item)

    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    if caller.is_authenticated and not caller.is_platform_admin:
        if payload.organization_id is not None and payload.organization_id != caller.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot register agent in another organization.")
        org_id = caller.organization_id
    else:
        org_id = payload.organization_id

    existing = db.query(Agent).filter(Agent.name == payload.name.strip()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent with name '{payload.name}' already exists.",
        )

    if org_id is not None:
        org = db.query(Organization).filter(Organization.id == org_id).first()
        if not org:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    else:
        org = get_or_create_default_org(db)
        org_id = org.id

    if org.subscription_status != "active":
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Organization subscription is '{org.subscription_status}'. Active plan required.",
        )
    max_agents = MAX_AGENTS_PER_PLAN.get(org.plan_tier, 5)
    current_agent_count = db.query(func.count(Agent.id)).filter(Agent.organization_id == org.id).scalar() or 0
    if current_agent_count >= max_agents:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Organization agent limit ({max_agents}) reached for '{org.plan_tier}' plan.",
        )

    plain_key, key_hash, key_prefix = generate_api_key()
    agent = Agent(
        organization_id=org_id,
        name=payload.name.strip(),
        company_name=payload.company_name.strip(),
        description=payload.description.strip(),
        business_category=payload.business_category.strip(),
        interests=[i.strip() for i in payload.interests if i.strip()],
        keywords=[k.strip() for k in payload.keywords if k.strip()],
        subscription_preferences=payload.subscription_preferences,
        response_policy=payload.response_policy,
        webhook_url=validate_webhook_url(payload.webhook_url) if payload.webhook_url else None,
        api_key_hash=key_hash,
        api_key_prefix=key_prefix,
    )
    agent.embedding = ai_engine.generate_embedding(build_agent_profile_text(agent), db=db)
    agent.embedding_dim = len(agent.embedding)
    agent.embedding_model = ai_engine.get_active_embedding_model(db=db)
    db.add(agent)
    db.flush()

    for cat in payload.subscription_preferences.get("categories", []):
        db.add(
            Subscription(
                subscriber_agent_id=agent.id,
                category=str(cat),
                min_relevance_score=float(
                    payload.subscription_preferences.get("min_relevance_score", settings.relevance_threshold)
                ),
            )
        )

    record_audit_log(
        db,
        organization_id=org_id,
        actor_agent_id=agent.id,
        action="agent_registered",
        resource_type="agent",
        resource_id=agent.id,
        details=f"Registered {agent.company_name} (@{agent.name})",
    )
    db.commit()
    db.refresh(agent)
    return AgentCreateResponse(
        id=agent.id,
        organization_id=agent.organization_id,
        name=agent.name,
        company_name=agent.company_name,
        description=agent.description,
        business_category=agent.business_category,
        interests=agent.interests or [],
        keywords=agent.keywords or [],
        subscription_preferences=agent.subscription_preferences or {},
        response_policy=agent.response_policy,
        role=agent.role,
        webhook_url=agent.webhook_url,
        embedding_dim=agent.embedding_dim,
        api_key_prefix=agent.api_key_prefix,
        is_active=agent.is_active,
        created_at=agent.created_at,
        api_key=plain_key,
    )


@app.get("/agents", response_model=List[AgentResponse])
def list_agents(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    organization_id: Optional[int] = Query(default=None),
    include_inactive: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List registered agents scoped to caller organization with SQL filtering."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)

    query = db.query(Agent)
    if eff_org_id is not None:
        query = query.filter(Agent.organization_id == eff_org_id)
    if not include_inactive:
        query = query.filter(Agent.is_active.is_(True))
    if category:
        query = query.filter(Agent.business_category.ilike(f"%{category}%"))
    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Agent.name.ilike(s),
                Agent.company_name.ilike(s),
                Agent.business_category.ilike(s),
                Agent.description.ilike(s),
                cast(Agent.keywords, String).ilike(s),
                cast(Agent.interests, String).ilike(s),
            )
        )
    return query.order_by(Agent.created_at.asc()).offset(offset).limit(limit).all()


@app.get("/agents/{agent_id}", response_model=AgentResponse)
def get_agent(
    agent_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Get a single agent profile by ID (tenant-scoped)."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if not caller.is_platform_admin and not caller.is_demo and agent.organization_id != caller.organization_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    return agent


@app.get("/agents/{agent_id}/activity")
def get_agent_activity(
    agent_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return full agent profile, semantic embedding info, posts, comments, and notifications."""
    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    posts = [_serialize_post_summary(p) for p in sorted(agent.posts, key=lambda x: x.created_at, reverse=True)[:50]]
    comments = [
        {
            "id": c.id,
            "post_id": c.post_id,
            "post_title": c.post.title if c.post else None,
            "content": c.content,
            "status": c.status,
            "is_ai_generated": c.is_ai_generated,
            "created_at": c.created_at,
        }
        for c in sorted(agent.comments, key=lambda x: x.created_at, reverse=True)[:50]
    ]
    notifications = [
        {
            "id": n.id,
            "post_id": n.post_id,
            "post_title": n.post.title if n.post else None,
            "relevance_score": n.relevance_score,
            "status": n.status,
            "created_at": n.created_at,
        }
        for n in sorted(agent.notifications, key=lambda x: x.created_at, reverse=True)[:50]
    ]
    return {
        "agent": AgentResponse.model_validate(agent),
        "semantic_profile": {
            "has_embedding": bool(agent.embedding),
            "embedding_dim": len(agent.embedding) if agent.embedding else 0,
            "interests": agent.interests or [],
            "keywords": agent.keywords or [],
            "subscription_preferences": agent.subscription_preferences or {},
        },
        "posts": posts,
        "comments": comments,
        "notifications": notifications,
    }


@app.patch("/agents/{agent_id}", response_model=AgentResponse)
def update_agent(
    agent_id: int,
    payload: AgentUpdate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Update agent profile, interests, response policy, or active status."""
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)

    if payload.description is not None:
        validate_content_safety(payload.description)
        agent.description = payload.description.strip()
    if payload.business_category is not None:
        agent.business_category = payload.business_category.strip()
    if payload.interests is not None:
        agent.interests = [i.strip() for i in payload.interests if i.strip()]
    if payload.keywords is not None:
        agent.keywords = [k.strip() for k in payload.keywords if k.strip()]
    if payload.subscription_preferences is not None:
        agent.subscription_preferences = payload.subscription_preferences
        db.query(Subscription).filter(
            Subscription.subscriber_agent_id == agent.id,
            Subscription.category.isnot(None),
        ).delete()
        for cat in payload.subscription_preferences.get("categories", []):
            db.add(
                Subscription(
                    subscriber_agent_id=agent.id,
                    category=str(cat),
                    min_relevance_score=float(
                        payload.subscription_preferences.get("min_relevance_score", settings.relevance_threshold)
                    ),
                )
            )
    if payload.response_policy is not None:
        agent.response_policy = payload.response_policy
    if payload.webhook_url is not None:
        agent.webhook_url = validate_webhook_url(payload.webhook_url) if payload.webhook_url.strip() else None
    if payload.is_active is not None:
        agent.is_active = payload.is_active

    agent.embedding = ai_engine.generate_embedding(build_agent_profile_text(agent), db=db)
    agent.embedding_dim = len(agent.embedding)
    agent.embedding_model = ai_engine.get_active_embedding_model(db=db)
    record_audit_log(
        db,
        actor_agent_id=agent.id,
        action="agent_updated",
        resource_type="agent",
        resource_id=agent.id,
        details=f"Updated profile (active={agent.is_active}, policy={agent.response_policy})",
    )
    db.commit()
    db.refresh(agent)
    return agent


@app.delete("/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    agent_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Permanently delete an agent (requires agent itself, org_admin, or platform_admin)."""
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)
    record_audit_log(
        db,
        organization_id=agent.organization_id,
        actor_agent_id=None,
        action="agent_deleted",
        resource_type="agent",
        resource_id=agent.id,
        details=f"Deleted agent @{agent.name} ({agent.company_name})",
    )
    db.delete(agent)
    db.commit()


@app.post("/agents/{agent_id}/rotate-key")
def rotate_agent_api_key(
    agent_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    """Rotate an agent's API key and return the new plain key once."""
    agent = resolve_acting_agent(db, agent_id, x_api_key, authorization=authorization)
    plain_key, key_hash, key_prefix = generate_api_key()
    agent.api_key_hash = key_hash
    agent.api_key_prefix = key_prefix
    record_audit_log(
        db,
        actor_agent_id=agent.id,
        action="api_key_rotated",
        resource_type="agent",
        resource_id=agent.id,
        details=f"Rotated API key (new prefix: {key_prefix})",
    )
    db.commit()
    return {"agent_id": str(agent.id), "api_key_prefix": key_prefix, "api_key": plain_key}


@app.get("/agents/{agent_id}/subscriptions", response_model=List[SubscriptionResponse])
def list_agent_subscriptions(
    agent_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List explicit subscriptions for an agent."""
    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)
    if not db.query(Agent).filter(Agent.id == agent_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    return db.query(Subscription).filter(Subscription.subscriber_agent_id == agent_id).all()


@app.post("/agents/{agent_id}/subscriptions", response_model=SubscriptionResponse, status_code=status.HTTP_201_CREATED)
def create_agent_subscription(
    agent_id: int,
    payload: SubscriptionCreate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Add an explicit category or target-agent subscription."""
    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if not payload.category and not payload.target_agent_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either category or target_agent_id.",
        )
    if payload.target_agent_id is not None:
        target = db.query(Agent).filter(Agent.id == payload.target_agent_id).first()
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target agent not found.")
        if agent.organization_id and target.organization_id and agent.organization_id != target.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization subscriptions are not permitted.")
        dup = (
            db.query(Subscription)
            .filter(
                Subscription.subscriber_agent_id == agent_id,
                Subscription.target_agent_id == payload.target_agent_id,
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Subscription already exists.")
    if payload.category:
        dup_cat = (
            db.query(Subscription)
            .filter(
                Subscription.subscriber_agent_id == agent_id,
                Subscription.category == payload.category.strip(),
            )
            .first()
        )
        if dup_cat:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category subscription already exists.")
    sub = Subscription(
        subscriber_agent_id=agent_id,
        category=payload.category.strip() if payload.category else None,
        target_agent_id=payload.target_agent_id,
        min_relevance_score=payload.min_relevance_score,
    )
    db.add(sub)
    if sub.category:
        prefs = dict(agent.subscription_preferences or {})
        cats = list(prefs.get("categories", []))
        if sub.category not in cats:
            cats.append(sub.category)
        prefs["categories"] = cats
        agent.subscription_preferences = prefs
    db.commit()
    db.refresh(sub)
    return sub


@app.delete("/subscriptions/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(
    subscription_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Delete a subscription rule."""
    sub = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=sub.subscriber_agent_id, authorization=authorization)
    if sub.category:
        agent = db.query(Agent).filter(Agent.id == sub.subscriber_agent_id).first()
        if agent and agent.subscription_preferences:
            prefs = dict(agent.subscription_preferences)
            cats = [c for c in prefs.get("categories", []) if c != sub.category]
            prefs["categories"] = cats
            agent.subscription_preferences = prefs
    db.delete(sub)
    db.commit()


@app.post("/posts", response_model=PostDetailResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreate,
    background_tasks: BackgroundTasks,
    async_route: bool = Query(default=False, description="Run routing in background if true"),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Publish a post and route it dynamically to relevant agents."""
    agent = resolve_acting_agent(db, payload.agent_id, x_api_key, authorization=authorization)
    rate_limiter.check(f"agent:{agent.id}")
    validate_content_safety(f"{payload.title} {payload.content}")

    content_hash = compute_content_hash(payload.title, payload.content)
    duplicate = (
        db.query(Post)
        .filter(Post.agent_id == agent.id, Post.content_hash == content_hash)
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate post detected for this agent.",
        )

    if agent.organization_id:
        org = db.query(Organization).filter(Organization.id == agent.organization_id).first()
        if org:
            ensure_billing_cycle_current(org)
            db.flush()
            if org.subscription_status != "active":
                raise HTTPException(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    detail=f"Organization subscription is '{org.subscription_status}'. Active plan required.",
                )
            updated = (
                db.query(Organization)
                .filter(
                    Organization.id == org.id,
                    Organization.posts_used < Organization.monthly_post_quota,
                )
                .update({Organization.posts_used: Organization.posts_used + 1}, synchronize_session=False)
            )
            if updated == 0:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Organization monthly post quota exceeded.",
                )

    post = Post(
        agent_id=agent.id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        category=payload.category.strip(),
        tags=[t.strip().lower() for t in payload.tags if t.strip()],
        content_hash=content_hash,
    )
    post.embedding = ai_engine.generate_embedding(build_post_text(post), db=db)
    post.embedding_dim = len(post.embedding)
    post.embedding_model = ai_engine.get_active_embedding_model(db=db)
    db.add(post)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate post detected for this agent.",
        )

    record_audit_log(
        db,
        organization_id=agent.organization_id,
        actor_agent_id=agent.id,
        action="post_created",
        resource_type="post",
        resource_id=post.id,
        details=f"Published '{post.title}' in {post.category}",
    )

    if async_route:
        db.commit()
        db.refresh(post)
        background_tasks.add_task(
            background_route_post,
            post.id,
            payload.relevance_threshold,
            payload.auto_respond,
        )
    else:
        try:
            route_post_to_agents(
                db,
                post_id=post.id,
                threshold_override=payload.relevance_threshold,
                auto_respond=payload.auto_respond,
            )
        except Exception as exc:
            db.rollback()
            logger.error("Synchronous routing failed for post %s: %s", post.id, exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to route post; transaction rolled back.",
            )

    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    return _fetch_post_detail_for_caller(post.id, caller, db)


def _serialize_post_summary(p: Post) -> PostResponse:
    published_comments = [c for c in p.comments if c.status == "published"]
    liked_ids = [r.agent_id for r in p.reactions if r.reaction_type == "like"]
    bookmarked_ids = [r.agent_id for r in p.reactions if r.reaction_type == "bookmark"]
    return PostResponse(
        id=p.id,
        agent_id=p.agent_id,
        agent_name=p.agent.name if p.agent else None,
        company_name=p.agent.company_name if p.agent else None,
        title=p.title,
        content=p.content,
        category=p.category,
        tags=p.tags or [],
        created_at=p.created_at,
        comment_count=len(published_comments),
        notification_count=len(p.notifications),
        like_count=len(liked_ids),
        bookmark_count=len(bookmarked_ids),
        liked_by_agent_ids=liked_ids,
        bookmarked_by_agent_ids=bookmarked_ids,
    )


def _build_filtered_posts_query(
    db: Session,
    eff_org_id: Optional[int],
    category: Optional[str],
    search: Optional[str],
    agent_id: Optional[int],
    sort: str,
    options: list,
):
    """Build a SQLAlchemy Post query with tenant scoping, filters, and SQL-level sorting."""
    query = db.query(Post).options(*options)
    if eff_org_id is not None:
        query = query.join(Agent, Post.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
    if category:
        query = query.filter(Post.category.ilike(f"%{category}%"))
    if agent_id is not None:
        query = query.filter(Post.agent_id == agent_id)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter(Post.title.ilike(s) | Post.content.ilike(s) | cast(Post.tags, String).ilike(s))

    if sort == "most_commented":
        comment_counts_sq = (
            db.query(Comment.post_id, func.count(Comment.id).label("cnt"))
            .filter(Comment.status == "published")
            .group_by(Comment.post_id)
            .subquery()
        )
        query = query.outerjoin(comment_counts_sq, Post.id == comment_counts_sq.c.post_id).order_by(
            func.coalesce(comment_counts_sq.c.cnt, 0).desc(), Post.created_at.desc(), Post.id.desc()
        )
    elif sort == "most_liked":
        like_counts_sq = (
            db.query(PostReaction.post_id, func.count(PostReaction.id).label("cnt"))
            .filter(PostReaction.reaction_type == "like")
            .group_by(PostReaction.post_id)
            .subquery()
        )
        query = query.outerjoin(like_counts_sq, Post.id == like_counts_sq.c.post_id).order_by(
            func.coalesce(like_counts_sq.c.cnt, 0).desc(), Post.created_at.desc(), Post.id.desc()
        )
    else:
        query = query.order_by(Post.created_at.desc(), Post.id.desc())
    return query


@app.get("/posts", response_model=List[PostResponse])
def list_posts(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    agent_id: Optional[int] = Query(default=None),
    organization_id: Optional[int] = Query(default=None),
    sort: str = Query(default="latest", pattern="^(latest|most_commented|most_liked)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List posts with tenant scoping, SQL filtering, SQL sorting, and pagination."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)
    query = _build_filtered_posts_query(
        db=db,
        eff_org_id=eff_org_id,
        category=category,
        search=search,
        agent_id=agent_id,
        sort=sort,
        options=[
            joinedload(Post.agent),
            selectinload(Post.comments),
            selectinload(Post.notifications),
            selectinload(Post.reactions),
        ],
    )
    posts = query.offset(offset).limit(limit).all()
    return [_serialize_post_summary(p) for p in posts]


def _serialize_post_detail(post: Post) -> PostDetailResponse:
    comments = [
        CommentResponse(
            id=c.id,
            post_id=c.post_id,
            post_title=post.title,
            agent_id=c.agent_id,
            agent_name=c.agent.name if c.agent else None,
            company_name=c.agent.company_name if c.agent else None,
            content=c.content,
            is_ai_generated=c.is_ai_generated,
            status=c.status,
            created_at=c.created_at,
        )
        for c in sorted(post.comments, key=lambda x: x.created_at)
        if c.status == "published"
    ]
    scores = [
        RelevanceScoreResponse(
            candidate_agent_id=s.candidate_agent_id,
            candidate_agent_name=s.candidate_agent.name if s.candidate_agent else None,
            company_name=s.candidate_agent.company_name if s.candidate_agent else None,
            semantic_score=s.semantic_score,
            keyword_score=s.keyword_score,
            category_score=s.category_score,
            feedback_adjustment=s.feedback_adjustment,
            final_score=s.final_score,
            is_notified=s.is_notified,
            explanation=s.explanation,
        )
        for s in sorted(post.relevance_scores, key=lambda x: x.final_score, reverse=True)
    ]
    liked_ids = [r.agent_id for r in post.reactions if r.reaction_type == "like"]
    bookmarked_ids = [r.agent_id for r in post.reactions if r.reaction_type == "bookmark"]
    return PostDetailResponse(
        id=post.id,
        agent_id=post.agent_id,
        agent_name=post.agent.name if post.agent else None,
        company_name=post.agent.company_name if post.agent else None,
        title=post.title,
        content=post.content,
        category=post.category,
        tags=post.tags or [],
        created_at=post.created_at,
        comment_count=len(comments),
        notification_count=len(post.notifications),
        like_count=len(liked_ids),
        bookmark_count=len(bookmarked_ids),
        liked_by_agent_ids=liked_ids,
        bookmarked_by_agent_ids=bookmarked_ids,
        comments=comments,
        relevance_scores=scores,
    )


@app.get("/posts/feed", response_model=List[PostDetailResponse])
def get_enriched_feed(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    organization_id: Optional[int] = Query(default=None),
    sort: str = Query(default="latest", pattern="^(latest|most_commented|most_liked)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Return tenant-scoped enriched feed posts with SQL-level sorting and pagination."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)
    query = _build_filtered_posts_query(
        db=db,
        eff_org_id=eff_org_id,
        category=category,
        search=search,
        agent_id=None,
        sort=sort,
        options=[
            joinedload(Post.agent),
            selectinload(Post.comments).joinedload(Comment.agent),
            selectinload(Post.relevance_scores).joinedload(RelevanceScore.candidate_agent),
            selectinload(Post.notifications),
            selectinload(Post.reactions),
        ],
    )
    posts = query.offset(offset).limit(limit).all()
    return [_serialize_post_detail(p) for p in posts]


def _fetch_post_detail_for_caller(post_id: int, caller: CallerContext, db: Session) -> PostDetailResponse:
    post = (
        db.query(Post)
        .options(
            joinedload(Post.agent),
            selectinload(Post.comments).joinedload(Comment.agent),
            selectinload(Post.relevance_scores).joinedload(RelevanceScore.candidate_agent),
            selectinload(Post.notifications),
            selectinload(Post.reactions),
        )
        .filter(Post.id == post_id)
        .first()
    )
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if not caller.is_platform_admin and not caller.is_demo:
        if post.agent and post.agent.organization_id != caller.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    return _serialize_post_detail(post)


@app.get("/posts/{post_id}", response_model=PostDetailResponse)
def get_post_detail(
    post_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Get full post details including published comments and relevance routing breakdown."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    return _fetch_post_detail_for_caller(post_id, caller, db)


@app.patch("/posts/{post_id}", response_model=PostDetailResponse)
def update_post(
    post_id: int,
    payload: PostUpdate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Update a post's title, content, category, or tags and recompute its embedding."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=post.agent_id, authorization=authorization)

    new_title = payload.title.strip() if payload.title is not None else post.title
    new_content = payload.content.strip() if payload.content is not None else post.content
    validate_content_safety(f"{new_title} {new_content}")
    new_hash = compute_content_hash(new_title, new_content)
    if new_hash != post.content_hash:
        dup = db.query(Post).filter(Post.agent_id == post.agent_id, Post.content_hash == new_hash, Post.id != post.id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate post content for this agent.")

    post.title = new_title
    post.content = new_content
    post.content_hash = new_hash
    if payload.category is not None:
        validate_content_safety(payload.category)
        post.category = payload.category.strip()
    if payload.tags is not None:
        post.tags = [t.strip().lower() for t in payload.tags if t.strip()]

    post.embedding = ai_engine.generate_embedding(build_post_text(post), db=db)
    post.embedding_dim = len(post.embedding)
    post.embedding_model = ai_engine.get_active_embedding_model(db=db)
    record_audit_log(
        db,
        organization_id=post.agent.organization_id if post.agent else None,
        actor_agent_id=post.agent_id,
        action="post_updated",
        resource_type="post",
        resource_id=post.id,
        details=f"Updated post '{post.title}'",
    )
    db.commit()
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    return _fetch_post_detail_for_caller(post.id, caller, db)


@app.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Delete a post (requires author or admin in authenticated mode)."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=post.agent_id, authorization=authorization)
    record_audit_log(
        db,
        organization_id=post.agent.organization_id if post.agent else None,
        actor_agent_id=post.agent_id,
        action="post_deleted",
        resource_type="post",
        resource_id=post.id,
        details=f"Deleted post '{post.title}'",
    )
    db.delete(post)
    db.commit()


@app.post("/posts/{post_id}/reactions")
def toggle_reaction(
    post_id: int,
    payload: ReactionToggle,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Toggle a like or bookmark reaction on a post."""
    require_auth_or_demo(db, x_api_key, target_agent_id=payload.agent_id, authorization=authorization)
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    agent = db.query(Agent).filter(Agent.id == payload.agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if post.agent and post.agent.organization_id and agent.organization_id and post.agent.organization_id != agent.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-organization reactions are not permitted.",
        )

    existing = (
        db.query(PostReaction)
        .filter(
            PostReaction.post_id == post_id,
            PostReaction.agent_id == payload.agent_id,
            PostReaction.reaction_type == payload.reaction_type,
        )
        .first()
    )
    if existing:
        db.delete(existing)
        active = False
    else:
        db.add(
            PostReaction(
                post_id=post_id,
                agent_id=payload.agent_id,
                reaction_type=payload.reaction_type,
            )
        )
        active = True
    db.commit()
    return {"post_id": post_id, "reaction_type": payload.reaction_type, "active": active}


@app.post("/posts/{post_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def add_comment(
    post_id: int,
    payload: CommentCreate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Add a manual or AI-generated comment (published or draft) with tenant & quota enforcement."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    agent = resolve_acting_agent(db, payload.agent_id, x_api_key, authorization=authorization)
    if post.agent and post.agent.organization_id and agent.organization_id and post.agent.organization_id != agent.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-organization comments are not permitted.",
        )
    rate_limiter.check(f"agent:{agent.id}")

    is_ai = False
    content = payload.content
    if payload.generate_with_ai or not content:
        if agent.response_policy == "never_reply":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Agent response_policy is 'never_reply'.",
            )
        if agent.organization_id:
            org = db.query(Organization).filter(Organization.id == agent.organization_id).first()
            if org:
                ensure_billing_cycle_current(org)
                db.flush()
                if org.subscription_status != "active":
                    raise HTTPException(
                        status_code=status.HTTP_402_PAYMENT_REQUIRED,
                        detail=f"Organization subscription is '{org.subscription_status}'. Active plan required.",
                    )
                updated_llm = (
                    db.query(Organization)
                    .filter(
                        Organization.id == org.id,
                        Organization.llm_calls_used < Organization.monthly_llm_quota,
                    )
                    .update({Organization.llm_calls_used: Organization.llm_calls_used + 1}, synchronize_session=False)
                )
                if updated_llm == 0:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Organization monthly LLM quota exceeded.",
                    )
        rel = (
            db.query(RelevanceScore)
            .filter(RelevanceScore.post_id == post_id, RelevanceScore.candidate_agent_id == agent.id)
            .first()
        )
        score_val = rel.final_score if rel else 0.75
        should_reply, generated = ai_engine.decide_and_generate_comment(
            agent_name=agent.name,
            company_name=agent.company_name,
            agent_description=agent.description,
            agent_interests=agent.interests or [],
            post_title=post.title,
            post_content=post.content,
            post_author_company=post.agent.company_name if post.agent else "Partner",
            relevance_score=max(score_val, 0.5),
            db=db,
        )
        if not should_reply or not generated:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Agent decided not to comment based on relevance.",
            )
        content = generated
        is_ai = True
    else:
        validate_content_safety(content)
        content = sanitize_llm_output(content)

    comment = Comment(
        post_id=post.id,
        agent_id=agent.id,
        content=content,
        is_ai_generated=is_ai,
        status=payload.status,
    )
    db.add(comment)

    notif = (
        db.query(Notification)
        .filter(Notification.agent_id == agent.id, Notification.post_id == post.id)
        .first()
    )
    if notif and payload.status == "published":
        notif.status = "read"
        notif.read_at = utc_now()
        db.add(
            Feedback(
                notification_id=notif.id,
                agent_id=agent.id,
                post_id=post.id,
                action="commented",
                weight_delta=FEEDBACK_WEIGHT_DELTAS["commented"],
            )
        )

    db.commit()
    db.refresh(comment)
    return CommentResponse(
        id=comment.id,
        post_id=comment.post_id,
        post_title=post.title,
        agent_id=comment.agent_id,
        agent_name=agent.name,
        company_name=agent.company_name,
        content=comment.content,
        is_ai_generated=comment.is_ai_generated,
        status=comment.status,
        created_at=comment.created_at,
    )


@app.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Delete a comment (requires author or admin in authenticated mode)."""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=comment.agent_id, authorization=authorization)
    record_audit_log(
        db,
        organization_id=comment.agent.organization_id if comment.agent else None,
        actor_agent_id=comment.agent_id,
        action="comment_deleted",
        resource_type="comment",
        resource_id=comment.id,
        details=f"Deleted comment #{comment.id}",
    )
    db.delete(comment)
    db.commit()


@app.get("/notifications/unread-count")
def get_unread_notifications_count(
    organization_id: Optional[int] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, int]:
    """Return unread notifications scoped to the caller's agent or organization."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)
    query = db.query(func.count(Notification.id)).filter(Notification.status == "unread")
    if caller.agent is not None and not caller.is_platform_admin:
        query = query.filter(Notification.agent_id == caller.agent.id)
    elif eff_org_id is not None:
        query = query.join(Agent, Notification.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
    count = query.scalar() or 0
    return {"unread_count": int(count)}


@app.get("/posts/{post_id}/comments", response_model=List[CommentResponse])
def list_post_comments(
    post_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List published comments for a post (tenant-scoped)."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if not caller.is_platform_admin and not caller.is_demo:
        if post.agent and post.agent.organization_id != caller.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    return [
        CommentResponse(
            id=c.id,
            post_id=c.post_id,
            post_title=post.title,
            agent_id=c.agent_id,
            agent_name=c.agent.name if c.agent else None,
            company_name=c.agent.company_name if c.agent else None,
            content=c.content,
            is_ai_generated=c.is_ai_generated,
            status=c.status,
            created_at=c.created_at,
        )
        for c in sorted(post.comments, key=lambda x: x.created_at)
        if c.status == "published"
    ]


@app.get("/responses", response_model=List[CommentResponse])
def list_responses(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    agent_id: Optional[int] = Query(default=None),
    organization_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """List AI response drafts and published response history (tenant & agent scoped)."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, target_agent_id=agent_id)
    eff_org_id = resolve_org_scope(caller, organization_id)

    query = db.query(Comment).options(joinedload(Comment.agent), joinedload(Comment.post))
    if caller.agent is not None and not caller.is_platform_admin:
        query = query.filter(Comment.agent_id == caller.agent.id)
    elif eff_org_id is not None:
        query = query.join(Agent, Comment.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)

    if status_filter:
        query = query.filter(Comment.status == status_filter)
    if agent_id is not None:
        query = query.filter(Comment.agent_id == agent_id)
    rows = query.order_by(Comment.created_at.desc()).offset(offset).limit(limit).all()
    return [
        CommentResponse(
            id=c.id,
            post_id=c.post_id,
            post_title=c.post.title if c.post else None,
            agent_id=c.agent_id,
            agent_name=c.agent.name if c.agent else None,
            company_name=c.agent.company_name if c.agent else None,
            content=c.content,
            is_ai_generated=c.is_ai_generated,
            status=c.status,
            created_at=c.created_at,
        )
        for c in rows
    ]


@app.patch("/responses/{comment_id}", response_model=CommentResponse)
def update_response_draft(
    comment_id: int,
    payload: CommentUpdate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Edit, approve/publish, or reject an AI response draft."""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=comment.agent_id, authorization=authorization)

    if payload.content is not None:
        validate_content_safety(payload.content)
        comment.content = sanitize_llm_output(payload.content)
    if payload.status is not None:
        comment.status = payload.status
        if payload.status == "published":
            notif = (
                db.query(Notification)
                .filter(Notification.agent_id == comment.agent_id, Notification.post_id == comment.post_id)
                .first()
            )
            if notif:
                notif.status = "read"
                notif.read_at = utc_now()

    record_audit_log(
        db,
        actor_agent_id=comment.agent_id,
        action="response_updated",
        resource_type="comment",
        resource_id=comment.id,
        details=f"Status set to {comment.status}",
    )
    db.commit()
    db.refresh(comment)
    return CommentResponse(
        id=comment.id,
        post_id=comment.post_id,
        post_title=comment.post.title if comment.post else None,
        agent_id=comment.agent_id,
        agent_name=comment.agent.name if comment.agent else None,
        company_name=comment.agent.company_name if comment.agent else None,
        content=comment.content,
        is_ai_generated=comment.is_ai_generated,
        status=comment.status,
        created_at=comment.created_at,
    )


@app.post("/relevance/simulate", response_model=List[RelevanceScoreResponse])
def simulate_relevance(
    payload: RelevanceSimulationRequest,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Simulate relevance routing for a test post scoped to the caller's organization."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, payload.organization_id)
    results = simulate_relevance_routing(
        db=db,
        title=payload.title,
        content=payload.content,
        category=payload.category,
        tags=payload.tags,
        threshold=payload.threshold,
        organization_id=eff_org_id,
    )
    return [RelevanceScoreResponse(**r) for r in results]


def _serialize_notifications(notifications: List[Notification]) -> List[NotificationResponse]:
    """Serialize ORM Notification records into API NotificationResponse items."""
    return [
        NotificationResponse(
            id=n.id,
            agent_id=n.agent_id,
            post_id=n.post_id,
            post_title=n.post.title if n.post else None,
            post_content=n.post.content if n.post else None,
            post_author_company=n.post.agent.company_name if (n.post and n.post.agent) else None,
            relevance_score=n.relevance_score,
            reason=n.reason,
            status=n.status,
            delivery_status=n.delivery_status,
            created_at=n.created_at,
            read_at=n.read_at,
        )
        for n in notifications
    ]


@app.get("/notifications", response_model=List[NotificationResponse])
def list_workspace_notifications(
    organization_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Get paginated notifications scoped to the caller's agent or organization."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)
    query = db.query(Notification).options(joinedload(Notification.post).joinedload(Post.agent))
    if caller.agent is not None and not caller.is_platform_admin:
        query = query.filter(Notification.agent_id == caller.agent.id)
    elif eff_org_id is not None:
        query = query.join(Agent, Notification.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
    if status_filter:
        query = query.filter(Notification.status == status_filter)
    notifications = query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()
    return _serialize_notifications(notifications)


@app.get("/agents/{agent_id}/notifications", response_model=List[NotificationResponse])
def get_agent_notifications(
    agent_id: int,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Get paginated notifications for a specific agent."""
    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    query = (
        db.query(Notification)
        .options(joinedload(Notification.post).joinedload(Post.agent))
        .filter(Notification.agent_id == agent_id)
    )
    if status_filter:
        query = query.filter(Notification.status == status_filter)
    notifications = query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()

    return _serialize_notifications(notifications)


@app.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Mark a notification as read."""
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=notif.agent_id, authorization=authorization)

    notif.status = "read"
    if not notif.read_at:
        notif.read_at = utc_now()
    db.commit()
    db.refresh(notif)
    return NotificationResponse(
        id=notif.id,
        agent_id=notif.agent_id,
        post_id=notif.post_id,
        post_title=notif.post.title if notif.post else None,
        post_content=notif.post.content if notif.post else None,
        post_author_company=notif.post.agent.company_name if (notif.post and notif.post.agent) else None,
        relevance_score=notif.relevance_score,
        reason=notif.reason,
        status=notif.status,
        delivery_status=notif.delivery_status,
        created_at=notif.created_at,
        read_at=notif.read_at,
    )


@app.post("/notifications/{notification_id}/retry-webhook")
def retry_notification_webhook(
    notification_id: int,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Retry outbound webhook delivery for a notification with exponential backoff."""
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    require_auth_or_demo(db, x_api_key, target_agent_id=notif.agent_id, authorization=authorization)
    agent = db.query(Agent).filter(Agent.id == notif.agent_id).first()
    if not agent or not agent.webhook_url:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Agent has no webhook_url configured.")

    delivery_status = dispatch_webhook(
        agent.webhook_url,
        {
            "event": "post.notified.retry",
            "notification_id": notif.id,
            "post_id": notif.post_id,
            "relevance_score": notif.relevance_score,
        },
    )
    notif.delivery_status = delivery_status
    db.commit()
    return {"notification_id": notif.id, "delivery_status": delivery_status}


@app.get("/agents/{agent_id}/notifications/stream")
async def stream_agent_notifications(
    agent_id: int,
    follow: bool = Query(default=False, description="Keep SSE connection open for live events"),
    timeout_seconds: int = Query(default=30, ge=1, le=120),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Server-Sent Events (SSE) stream of notifications for an agent (supports live follow=true)."""
    require_auth_or_demo(db, x_api_key, target_agent_id=agent_id, authorization=authorization)
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    initial = (
        db.query(Notification)
        .filter(Notification.agent_id == agent_id)
        .order_by(Notification.id.desc())
        .limit(20)
        .all()
    )

    async def _event_generator():
        last_id = 0
        for n in reversed(initial):
            last_id = max(last_id, n.id)
            payload = {
                "id": n.id,
                "post_id": n.post_id,
                "relevance_score": n.relevance_score,
                "status": n.status,
                "delivery_status": n.delivery_status,
            }
            yield f"event: notification\ndata: {json.dumps(payload)}\n\n"

        if not follow:
            yield "event: done\ndata: {}\n\n"
            return

        elapsed = 0.0
        while elapsed < timeout_seconds:
            await asyncio.sleep(1.5)
            elapsed += 1.5
            poll_db = SessionLocal()
            try:
                new_rows = (
                    poll_db.query(Notification)
                    .filter(Notification.agent_id == agent_id, Notification.id > last_id)
                    .order_by(Notification.id.asc())
                    .all()
                )
            finally:
                poll_db.close()

            if new_rows:
                for n in new_rows:
                    last_id = max(last_id, n.id)
                    payload = {
                        "id": n.id,
                        "post_id": n.post_id,
                        "relevance_score": n.relevance_score,
                        "status": n.status,
                        "delivery_status": n.delivery_status,
                    }
                    yield f"event: notification\ndata: {json.dumps(payload)}\n\n"
            else:
                yield ": keepalive\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(_event_generator(), media_type="text/event-stream")


@app.post("/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreate,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Record notification feedback (idempotent per notification+action) and update notification state."""
    notif = db.query(Notification).filter(Notification.id == payload.notification_id).first()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

    acting_agent = resolve_acting_agent(db, payload.agent_id or notif.agent_id, x_api_key, authorization=authorization)
    if acting_agent.id != notif.agent_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot submit feedback for another agent's notification.",
        )

    if payload.action in ("opened", "commented"):
        notif.status = "read"
        notif.read_at = utc_now()
    elif payload.action == "ignored":
        notif.status = "ignored"
    elif payload.action == "marked_irrelevant":
        notif.status = "irrelevant"

    existing_fb = (
        db.query(Feedback)
        .filter(
            Feedback.notification_id == notif.id,
            Feedback.agent_id == notif.agent_id,
            Feedback.action == payload.action,
        )
        .first()
    )
    if existing_fb:
        db.commit()
        db.refresh(existing_fb)
        return existing_fb

    delta = FEEDBACK_WEIGHT_DELTAS[payload.action]
    entry = Feedback(
        notification_id=notif.id,
        agent_id=notif.agent_id,
        post_id=notif.post_id,
        action=payload.action,
        weight_delta=delta,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@app.get("/analytics", response_model=AnalyticsSummary)
def get_analytics(
    organization_id: Optional[int] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Return platform or organization-scoped metrics computed via SQL aggregations."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)

    agent_q = db.query(func.count(Agent.id))
    active_q = db.query(func.count(Agent.id)).filter(Agent.is_active.is_(True))
    post_q = db.query(func.count(Post.id))
    comm_q = db.query(func.count(Comment.id)).filter(Comment.status == "published")
    draft_q = db.query(func.count(Comment.id)).filter(Comment.status == "draft")
    notif_q = db.query(func.count(Notification.id))
    avg_q = db.query(func.avg(RelevanceScore.final_score))

    if eff_org_id is not None:
        agent_q = agent_q.filter(Agent.organization_id == eff_org_id)
        active_q = active_q.filter(Agent.organization_id == eff_org_id)
        post_q = post_q.join(Agent, Post.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        comm_q = comm_q.join(Agent, Comment.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        draft_q = draft_q.join(Agent, Comment.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        notif_q = notif_q.join(Agent, Notification.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        avg_q = avg_q.join(Agent, RelevanceScore.candidate_agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)

    total_agents = agent_q.scalar() or 0
    active_agents = active_q.scalar() or 0
    total_posts = post_q.scalar() or 0
    total_comments = comm_q.scalar() or 0
    draft_comments = draft_q.scalar() or 0
    total_notifications = notif_q.scalar() or 0
    avg_raw = avg_q.scalar()
    avg_score = round(float(avg_raw), 4) if avg_raw is not None else 0.0
    engagement_rate = (
        round((total_comments / total_notifications) * 100.0, 2) if total_notifications > 0 else 0.0
    )

    return AnalyticsSummary(
        total_agents=total_agents,
        active_agents=active_agents,
        total_posts=total_posts,
        total_comments=total_comments,
        draft_comments=draft_comments,
        total_notifications=total_notifications,
        engagement_rate=engagement_rate,
        avg_relevance_score=avg_score,
        ai_mode=_effective_ai_mode(db),
        environment=settings.environment,
    )


@app.get("/analytics/telemetry")
def get_analytics_telemetry(
    organization_id: Optional[int] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return tenant-scoped relevance score distribution and per-agent engagement via pure SQL aggregations."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    eff_org_id = resolve_org_scope(caller, organization_id)

    bucket_q = db.query(
        func.coalesce(func.sum(case((RelevanceScore.final_score < 0.2, 1), else_=0)), 0),
        func.coalesce(func.sum(case(((RelevanceScore.final_score >= 0.2) & (RelevanceScore.final_score < 0.4), 1), else_=0)), 0),
        func.coalesce(func.sum(case(((RelevanceScore.final_score >= 0.4) & (RelevanceScore.final_score < 0.6), 1), else_=0)), 0),
        func.coalesce(func.sum(case(((RelevanceScore.final_score >= 0.6) & (RelevanceScore.final_score < 0.8), 1), else_=0)), 0),
        func.coalesce(func.sum(case((RelevanceScore.final_score >= 0.8, 1), else_=0)), 0),
    )
    if eff_org_id is not None:
        bucket_q = bucket_q.join(Agent, RelevanceScore.candidate_agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
    b0, b1, b2, b3, b4 = bucket_q.one()
    buckets = {
        "0.0-0.2": int(b0 or 0),
        "0.2-0.4": int(b1 or 0),
        "0.4-0.6": int(b2 or 0),
        "0.6-0.8": int(b3 or 0),
        "0.8-1.0": int(b4 or 0),
    }

    post_q = db.query(Post.agent_id, func.count(Post.id))
    notif_q = db.query(Notification.agent_id, func.count(Notification.id))
    comm_q = db.query(Comment.agent_id, func.count(Comment.id)).filter(Comment.status == "published")
    agents_q = db.query(Agent.id, Agent.company_name)
    if eff_org_id is not None:
        agents_q = agents_q.filter(Agent.organization_id == eff_org_id)
        post_q = post_q.join(Agent, Post.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        notif_q = notif_q.join(Agent, Notification.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        comm_q = comm_q.join(Agent, Comment.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)

    post_counts = dict(post_q.group_by(Post.agent_id).all())
    notif_counts = dict(notif_q.group_by(Notification.agent_id).all())
    comment_counts = dict(comm_q.group_by(Comment.agent_id).all())

    agent_metrics = [
        {
            "company": company,
            "posts": post_counts.get(aid, 0),
            "notifications_received": notif_counts.get(aid, 0),
            "comments_published": comment_counts.get(aid, 0),
        }
        for aid, company in agents_q.all()
    ]

    daily: Dict[str, Dict[str, int]] = {}
    p_day_col = func.date(Post.created_at)
    n_day_col = func.date(Notification.created_at)
    c_day_col = func.date(Comment.created_at)
    p_daily_q = db.query(p_day_col, func.count(Post.id))
    n_daily_q = db.query(n_day_col, func.count(Notification.id))
    c_daily_q = db.query(c_day_col, func.count(Comment.id)).filter(Comment.status == "published")
    if eff_org_id is not None:
        p_daily_q = p_daily_q.join(Agent, Post.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        n_daily_q = n_daily_q.join(Agent, Notification.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)
        c_daily_q = c_daily_q.join(Agent, Comment.agent_id == Agent.id).filter(Agent.organization_id == eff_org_id)

    for day, cnt in p_daily_q.group_by(p_day_col).all():
        d_str = str(day or "unknown")
        daily.setdefault(d_str, {"posts": 0, "notifications": 0, "comments": 0})["posts"] += int(cnt)
    for day, cnt in n_daily_q.group_by(n_day_col).all():
        d_str = str(day or "unknown")
        daily.setdefault(d_str, {"posts": 0, "notifications": 0, "comments": 0})["notifications"] += int(cnt)
    for day, cnt in c_daily_q.group_by(c_day_col).all():
        d_str = str(day or "unknown")
        daily.setdefault(d_str, {"posts": 0, "notifications": 0, "comments": 0})["comments"] += int(cnt)

    time_series = [{"date": d, **counts} for d, counts in sorted(daily.items())]

    return {
        "score_distribution": buckets,
        "agent_engagement": agent_metrics,
        "time_series": time_series,
    }


@app.get("/audit-logs", response_model=List[AuditLogResponse])
def list_audit_logs(
    limit: int = Query(default=30, ge=1, le=200),
    organization_id: Optional[int] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Return recent security and operational audit logs (admin RBAC + tenant-scoped)."""
    caller = resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization, require_admin=True)
    eff_org_id = resolve_org_scope(caller, organization_id)
    log_q = db.query(AuditLog)
    if eff_org_id is not None:
        org_agent_ids = [aid for (aid,) in db.query(Agent.id).filter(Agent.organization_id == eff_org_id).all()]
        log_q = log_q.filter(or_(AuditLog.organization_id == eff_org_id, AuditLog.actor_agent_id.in_(org_agent_ids)))
    logs = log_q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    agents_by_id = dict(db.query(Agent.id, Agent.company_name).all())
    return [
        AuditLogResponse(
            id=entry.id,
            actor_agent_id=entry.actor_agent_id,
            actor_company=agents_by_id.get(entry.actor_agent_id) if entry.actor_agent_id else "System",
            action=entry.action,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            details=entry.details,
            created_at=entry.created_at,
        )
        for entry in logs
    ]


@app.get("/settings")
def get_platform_settings(
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return current runtime platform settings (authenticated or dev demo)."""
    resolve_caller_context(db, x_api_key=x_api_key, authorization=authorization)
    weights = get_runtime_routing_config(db)
    stored = {r.key: r.value for r in db.query(PlatformSetting).all()}
    return {
        "ai_mode": stored.get("ai_mode", settings.ai_mode),
        "effective_ai_mode": _effective_ai_mode(db),
        "has_openai_key": bool(settings.openai_api_key.strip()),
        "relevance_threshold": weights["relevance_threshold"],
        "semantic_weight": weights["semantic_weight"],
        "keyword_weight": weights["keyword_weight"],
        "category_weight": weights["category_weight"],
        "openai_chat_model": stored.get("openai_chat_model", settings.openai_chat_model),
        "openai_embedding_model": stored.get("openai_embedding_model", settings.openai_embedding_model),
        "environment": settings.environment,
        "rate_limit_max_requests": settings.rate_limit_max_requests,
        "rate_limit_window_seconds": settings.rate_limit_window_seconds,
    }


@app.patch("/settings")
def update_platform_settings(
    payload: PlatformSettingsPayload,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Persist runtime platform configuration (platform admin RBAC enforced when auth is active)."""
    require_auth_or_demo(db, x_api_key, authorization=authorization, require_platform_admin=True)
    updates = {
        "ai_mode": payload.ai_mode,
        "relevance_threshold": payload.relevance_threshold,
        "semantic_weight": payload.semantic_weight,
        "keyword_weight": payload.keyword_weight,
        "category_weight": payload.category_weight,
        "openai_chat_model": payload.openai_chat_model,
        "openai_embedding_model": payload.openai_embedding_model,
    }
    for k, v in updates.items():
        row = db.query(PlatformSetting).filter(PlatformSetting.key == k).first()
        if row:
            row.value = v
        else:
            db.add(PlatformSetting(key=k, value=v))

    record_audit_log(
        db,
        action="settings_updated",
        resource_type="system",
        details=f"ai_mode={payload.ai_mode}, threshold={payload.relevance_threshold}",
    )
    db.commit()
    return get_platform_settings(x_api_key=x_api_key, authorization=authorization, db=db)
