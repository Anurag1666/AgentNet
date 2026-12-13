"""Dynamic AI-powered relevance routing engine."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import threading
import time
from typing import Dict, List, Optional, Tuple
import httpx
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import SessionLocal
from backend.logging_config import logger
from backend.models import (
    Agent,
    Comment,
    Feedback,
    Notification,
    Organization,
    PlatformSetting,
    Post,
    RelevanceScore,
    Subscription,
)
from backend.services.ai_engine import ai_engine, cosine_similarity, tokenize
from backend.services.security import sign_webhook_payload, validate_webhook_url


def get_runtime_routing_config(db: Session) -> Dict[str, float]:
    """Load runtime threshold and weights from PlatformSetting or defaults."""
    settings = get_settings()
    defaults: Dict[str, float] = {
        "relevance_threshold": settings.relevance_threshold,
        "semantic_weight": 0.50,
        "keyword_weight": 0.30,
        "category_weight": 0.20,
    }
    rows = db.query(PlatformSetting).all()
    for row in rows:
        if row.key in defaults and isinstance(row.value, (int, float)):
            defaults[row.key] = float(row.value)
    return defaults


def build_agent_profile_text(agent: Agent) -> str:
    """Create a rich text representation of an agent for semantic embedding."""
    interests = ", ".join(agent.interests or [])
    keywords = ", ".join(agent.keywords or [])
    return (
        f"Company: {agent.company_name}. Category: {agent.business_category}. "
        f"Description: {agent.description}. Interests: {interests}. Keywords: {keywords}."
    )


def build_post_text(post: Post) -> str:
    """Create a rich text representation of a post for semantic embedding."""
    tags = ", ".join(post.tags or [])
    return f"Title: {post.title}. Category: {post.category}. Tags: {tags}. Content: {post.content}"


def compute_keyword_score(
    title: str, content: str, category: str, tags: List[str], agent: Agent
) -> Tuple[float, List[str]]:
    """Compute normalized overlap between post tokens/tags and agent keywords/interests."""
    post_tokens = set(tokenize(f"{title} {content} {category} {' '.join(tags or [])}"))
    agent_terms = [t.lower().strip() for t in (agent.keywords or []) + (agent.interests or []) if t.strip()]
    if not agent_terms or not post_tokens:
        return 0.0, []

    matched_terms: List[str] = []
    for term in agent_terms:
        term_tokens = tokenize(term)
        if not term_tokens:
            continue
        if all(tok in post_tokens for tok in term_tokens):
            matched_terms.append(term)

    denom = max(1, min(len(agent_terms), 6))
    score = min(1.0, len(matched_terms) / denom)
    return round(score, 4), matched_terms


def compute_category_and_subscription_score(
    subs: List[Subscription],
    post_category: str,
    post_author_id: Optional[int],
    agent: Agent,
) -> Tuple[float, str, Optional[float]]:
    """Score category alignment and explicit subscriptions, returning (score, reason, sub_min_score)."""
    post_cat = post_category.lower().strip()
    agent_cat = agent.business_category.lower().strip()
    prefs = agent.subscription_preferences or {}
    preferred_cats = [str(c).lower().strip() for c in prefs.get("categories", [])]

    for sub in subs:
        if post_author_id and sub.target_agent_id and sub.target_agent_id == post_author_id:
            return 1.0, "Direct agent subscription", sub.min_relevance_score
        if sub.category and sub.category.lower().strip() == post_cat:
            return 0.9, f"Subscribed to category '{post_category}'", sub.min_relevance_score

    if post_cat == agent_cat:
        return 1.0, f"Exact category match ({post_category})", None

    if post_cat in preferred_cats:
        return 0.85, f"Preferred category ({post_category})", None

    post_cat_tokens = set(tokenize(post_cat))
    agent_cat_tokens = set(tokenize(agent_cat)) | {
        tok for cat in preferred_cats for tok in tokenize(cat)
    }
    if post_cat_tokens & agent_cat_tokens:
        return 0.65, "Related category alignment", None

    return 0.0, "No direct category match", None


def _compute_feedback_map(db: Session, agent_ids: Optional[List[int]] = None) -> Dict[int, float]:
    """Compute bounded [-0.15, +0.15] feedback adjustment per agent via SQL GROUP BY."""
    if agent_ids is not None and not agent_ids:
        return {}
    query = db.query(Feedback.agent_id, func.avg(Feedback.weight_delta))
    if agent_ids is not None:
        query = query.filter(Feedback.agent_id.in_(agent_ids))
    rows = query.group_by(Feedback.agent_id).all()
    adjustments: Dict[int, float] = {}
    for agent_id, avg_delta in rows:
        if avg_delta is not None:
            adjustments[agent_id] = round(max(-0.15, min(0.15, float(avg_delta))), 4)
    return adjustments


def _safe_semantic_similarity(
    db: Session,
    post_embedding: List[float],
    post_text: str,
    candidate: Agent,
) -> float:
    """Compute cosine similarity while guarding against embedding dimension mismatches."""
    if not candidate.embedding:
        candidate.embedding = ai_engine.generate_embedding(build_agent_profile_text(candidate), db=db)
        candidate.embedding_dim = len(candidate.embedding)
        candidate.embedding_model = ai_engine.get_active_embedding_model(db=db)

    if len(post_embedding) == len(candidate.embedding):
        return round(cosine_similarity(post_embedding, candidate.embedding), 4)

    # Dimension mismatch (e.g. mode/model changed): re-embed candidate in current active mode
    logger.warning(
        "Embedding dimension mismatch (post=%d, agent_%s=%d); re-embedding candidate.",
        len(post_embedding),
        candidate.id,
        len(candidate.embedding),
    )
    re_embedded = ai_engine.generate_embedding(build_agent_profile_text(candidate), db=db)
    candidate.embedding = re_embedded
    candidate.embedding_dim = len(re_embedded)
    candidate.embedding_model = ai_engine.get_active_embedding_model(db=db)

    if len(post_embedding) == len(re_embedded):
        return round(cosine_similarity(post_embedding, re_embedded), 4)

    # Ultimate deterministic fallback so semantic_score never silently zeroes out
    local_post = ai_engine.generate_local_embedding(post_text)
    local_cand = ai_engine.generate_local_embedding(build_agent_profile_text(candidate))
    return round(cosine_similarity(local_post, local_cand), 4)


def evaluate_candidate_agent(
    db: Session,
    post_embedding: List[float],
    post_text: str,
    title: str,
    content: str,
    category: str,
    tags: List[str],
    post_author_id: Optional[int],
    candidate: Agent,
    candidate_subs: List[Subscription],
    feedback_adj: float,
    threshold: float,
    weights: Dict[str, float],
) -> Dict[str, object]:
    """Score a single candidate agent for relevance and return detailed breakdown."""
    semantic_score = _safe_semantic_similarity(db, post_embedding, post_text, candidate)
    keyword_score, matched_terms = compute_keyword_score(title, content, category, tags, candidate)
    category_score, cat_reason, sub_min = compute_category_and_subscription_score(
        candidate_subs, category, post_author_id, candidate
    )

    w_sem = weights.get("semantic_weight", 0.50)
    w_kw = weights.get("keyword_weight", 0.30)
    w_cat = weights.get("category_weight", 0.20)
    w_total = max(0.01, w_sem + w_kw + w_cat)

    weighted_base = ((w_sem * semantic_score) + (w_kw * keyword_score) + (w_cat * category_score)) / w_total
    final_score = round(max(0.0, min(1.0, weighted_base + feedback_adj)), 4)

    agent_min = float((candidate.subscription_preferences or {}).get("min_relevance_score", threshold))
    effective_threshold = max(threshold, agent_min, sub_min if sub_min is not None else 0.0)
    is_notified = final_score >= effective_threshold

    reasons = [
        f"semantic={semantic_score:.2f}",
        f"keyword={keyword_score:.2f}" + (f" (matched: {', '.join(matched_terms[:4])})" if matched_terms else ""),
        f"category={category_score:.2f} ({cat_reason})",
    ]
    if feedback_adj != 0.0:
        reasons.append(f"feedback_adj={feedback_adj:+.2f}")

    explanation = (
        f"{'NOTIFIED' if is_notified else 'SKIPPED'} (score={final_score:.2f} vs threshold={effective_threshold:.2f}) | "
        + "; ".join(reasons)
    )

    return {
        "candidate_agent_id": candidate.id,
        "candidate_agent_name": candidate.name,
        "company_name": candidate.company_name,
        "semantic_score": semantic_score,
        "keyword_score": keyword_score,
        "category_score": category_score,
        "feedback_adjustment": feedback_adj,
        "final_score": final_score,
        "is_notified": is_notified,
        "explanation": explanation,
    }


def simulate_relevance_routing(
    db: Session,
    title: str,
    content: str,
    category: str,
    tags: List[str],
    threshold: Optional[float] = None,
    organization_id: Optional[int] = None,
) -> List[Dict[str, object]]:
    """Simulate relevance routing for a hypothetical post without modifying the DB."""
    weights = get_runtime_routing_config(db)
    eff_threshold = threshold if threshold is not None else weights["relevance_threshold"]
    post_text = f"Title: {title}. Category: {category}. Tags: {', '.join(tags)}. Content: {content}"
    post_embedding = ai_engine.generate_embedding(post_text, db=db)

    cand_q = db.query(Agent).filter(Agent.is_active.is_(True))
    if organization_id is not None:
        cand_q = cand_q.filter(Agent.organization_id == organization_id)
    candidates = cand_q.all()
    cand_ids = [c.id for c in candidates]
    feedback_map = _compute_feedback_map(db, agent_ids=cand_ids)
    subs_by_agent: Dict[int, List[Subscription]] = defaultdict(list)
    if cand_ids:
        for sub in db.query(Subscription).filter(Subscription.subscriber_agent_id.in_(cand_ids)).all():
            subs_by_agent[sub.subscriber_agent_id].append(sub)

    results = [
        evaluate_candidate_agent(
            db=db,
            post_embedding=post_embedding,
            post_text=post_text,
            title=title,
            content=content,
            category=category,
            tags=tags,
            post_author_id=None,
            candidate=c,
            candidate_subs=subs_by_agent.get(c.id, []),
            feedback_adj=feedback_map.get(c.id, 0.0),
            threshold=eff_threshold,
            weights=weights,
        )
        for c in candidates
    ]
    return sorted(results, key=lambda r: float(r["final_score"]), reverse=True)


def dispatch_webhook(webhook_url: str, payload: Dict[str, object], max_retries: int = 2) -> str:
    """Deliver HMAC-signed notification payload to a validated external webhook URL."""
    secret = get_settings().webhook_signing_secret
    raw_body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-AgentNet-Signature": sign_webhook_payload(raw_body, secret),
    }
    backoffs = [0.2, 0.5]
    for attempt in range(max_retries + 1):
        try:
            # Re-validate DNS on every attempt to mitigate DNS-rebinding TOCTOU
            safe_url = validate_webhook_url(webhook_url)
        except Exception as exc:
            logger.warning("Blocked unsafe webhook URL %s: %s", webhook_url, exc)
            return "webhook_blocked"
        try:
            resp = httpx.post(safe_url, content=raw_body, headers=headers, timeout=3.0, follow_redirects=False)
            if resp.status_code < 400:
                return "webhook_sent"
        except Exception as exc:
            try:
                logger.warning("Webhook attempt %d failed for %s: %s", attempt + 1, safe_url, exc)
            except ValueError:
                pass
        if attempt < max_retries:
            time.sleep(backoffs[min(attempt, len(backoffs) - 1)])
    return "webhook_failed"


def _deliver_webhooks_background(items: List[Tuple[int, str, Dict[str, object]]]) -> None:
    """Deliver outbound webhooks asynchronously in background threads and update Notification status."""
    if not items:
        return

    def _send_one(item: Tuple[int, str, Dict[str, object]]) -> Tuple[int, str]:
        notif_id, url, payload = item
        status_res = dispatch_webhook(url, payload)
        return notif_id, status_res

    results: List[Tuple[int, str]] = []
    with ThreadPoolExecutor(max_workers=min(4, len(items))) as pool:
        for res in pool.map(_send_one, items):
            results.append(res)

    db = SessionLocal()
    try:
        for notif_id, status_res in results:
            notif = db.query(Notification).filter(Notification.id == notif_id).first()
            if notif:
                notif.delivery_status = status_res
        db.commit()
    except Exception as exc:
        logger.warning("Failed to update async webhook delivery status: %s", exc)
        db.rollback()
    finally:
        db.close()


def route_post_to_agents(
    db: Session,
    post_id: int,
    threshold_override: Optional[float] = None,
    auto_respond: bool = True,
) -> List[RelevanceScore]:
    """Evaluate all active candidate agents for a post, notify relevant ones, and apply response policy."""
    weights = get_runtime_routing_config(db)
    threshold = threshold_override if threshold_override is not None else weights["relevance_threshold"]

    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        return []

    author_agent = db.query(Agent).filter(Agent.id == post.agent_id).first()
    author_company = author_agent.company_name if author_agent else "Unknown"
    post_text = build_post_text(post)

    if not post.embedding:
        post.embedding = ai_engine.generate_embedding(post_text, db=db)
        post.embedding_dim = len(post.embedding)
        post.embedding_model = ai_engine.get_active_embedding_model(db=db)
        db.commit()

    cand_query = db.query(Agent).filter(Agent.is_active.is_(True), Agent.id != post.agent_id)
    if author_agent and author_agent.organization_id is not None:
        cand_query = cand_query.filter(Agent.organization_id == author_agent.organization_id)
    candidates = cand_query.all()
    cand_ids = [c.id for c in candidates]
    feedback_map = _compute_feedback_map(db, agent_ids=cand_ids)
    subs_by_agent: Dict[int, List[Subscription]] = defaultdict(list)
    if cand_ids:
        for sub in db.query(Subscription).filter(Subscription.subscriber_agent_id.in_(cand_ids)).all():
            subs_by_agent[sub.subscriber_agent_id].append(sub)

    results: List[RelevanceScore] = []
    pending_replies: List[Tuple[Agent, Notification, float, str]] = []
    pending_webhooks: List[Tuple[Notification, str, Dict[str, object]]] = []

    for candidate in candidates:
        eval_res = evaluate_candidate_agent(
            db=db,
            post_embedding=post.embedding,
            post_text=post_text,
            title=post.title,
            content=post.content,
            category=post.category,
            tags=post.tags or [],
            post_author_id=post.agent_id,
            candidate=candidate,
            candidate_subs=subs_by_agent.get(candidate.id, []),
            feedback_adj=feedback_map.get(candidate.id, 0.0),
            threshold=threshold,
            weights=weights,
        )

        existing_score = (
            db.query(RelevanceScore)
            .filter(
                RelevanceScore.post_id == post.id,
                RelevanceScore.candidate_agent_id == candidate.id,
            )
            .first()
        )
        if existing_score:
            existing_score.semantic_score = eval_res["semantic_score"]
            existing_score.keyword_score = eval_res["keyword_score"]
            existing_score.category_score = eval_res["category_score"]
            existing_score.feedback_adjustment = eval_res["feedback_adjustment"]
            existing_score.final_score = eval_res["final_score"]
            existing_score.is_notified = eval_res["is_notified"]
            existing_score.explanation = eval_res["explanation"]
            score_row = existing_score
        else:
            score_row = RelevanceScore(
                post_id=post.id,
                candidate_agent_id=candidate.id,
                semantic_score=eval_res["semantic_score"],
                keyword_score=eval_res["keyword_score"],
                category_score=eval_res["category_score"],
                feedback_adjustment=eval_res["feedback_adjustment"],
                final_score=eval_res["final_score"],
                is_notified=eval_res["is_notified"],
                explanation=eval_res["explanation"],
            )
            db.add(score_row)
        results.append(score_row)

        if eval_res["is_notified"]:
            existing_notif = (
                db.query(Notification)
                .filter(
                    Notification.agent_id == candidate.id,
                    Notification.post_id == post.id,
                )
                .first()
            )
            if not existing_notif:
                delivery_status = "pending" if candidate.webhook_url else "stored"
                notif = Notification(
                    agent_id=candidate.id,
                    post_id=post.id,
                    relevance_score=eval_res["final_score"],
                    reason=eval_res["explanation"],
                    status="unread",
                    delivery_status=delivery_status,
                )
                try:
                    db.add(notif)
                    db.flush()
                except IntegrityError:
                    db.rollback()
                    continue

                if candidate.webhook_url:
                    pending_webhooks.append(
                        (
                            notif,
                            candidate.webhook_url,
                            {
                                "event": "post.notified",
                                "post_id": post.id,
                                "title": post.title,
                                "author_company": author_company,
                                "relevance_score": eval_res["final_score"],
                            },
                        )
                    )

                policy = getattr(candidate, "response_policy", "auto_reply")
                if auto_respond and policy != "never_reply":
                    existing_comment = (
                        db.query(Comment)
                        .filter(Comment.post_id == post.id, Comment.agent_id == candidate.id)
                        .first()
                    )
                    if not existing_comment:
                        pending_replies.append((candidate, notif, float(eval_res["final_score"]), policy))

    if pending_replies and author_agent and author_agent.organization_id:
        org = db.query(Organization).filter(Organization.id == author_agent.organization_id).first()
        if org:
            if org.subscription_status != "active":
                pending_replies = []
            else:
                remaining_llm = max(0, org.monthly_llm_quota - org.llm_calls_used)
                if remaining_llm < len(pending_replies):
                    logger.warning(
                        "Org %s LLM quota nearly/fully exhausted (%d/%d); capping auto-replies to %d.",
                        org.id,
                        org.llm_calls_used,
                        org.monthly_llm_quota,
                        remaining_llm,
                    )
                pending_replies = pending_replies[:remaining_llm]

    llm_calls_count = len(pending_replies)
    if llm_calls_count > 0 and author_agent and author_agent.organization_id:
        db.query(Organization).filter(Organization.id == author_agent.organization_id).update(
            {Organization.llm_calls_used: Organization.llm_calls_used + llm_calls_count},
            synchronize_session=False,
        )

    if pending_replies:
        # Resolve DB runtime config once on the main thread before parallel LLM calls
        ai_engine._resolve_runtime(db)

        def _gen_reply(item: Tuple[Agent, Notification, float, str]):
            cand, notif_obj, rel_score, pol = item
            should_rep, rep_txt = ai_engine.decide_and_generate_comment(
                agent_name=cand.name,
                company_name=cand.company_name,
                agent_description=cand.description,
                agent_interests=cand.interests or [],
                post_title=post.title,
                post_content=post.content,
                post_author_company=author_company,
                relevance_score=rel_score,
                db=None,
            )
            return cand, notif_obj, pol, should_rep, rep_txt

        with ThreadPoolExecutor(max_workers=min(4, len(pending_replies))) as pool:
            for cand, notif_obj, pol, should_rep, rep_txt in pool.map(_gen_reply, pending_replies):
                if should_rep and rep_txt:
                    comment_status = "draft" if pol == "require_approval" else "published"
                    db.add(
                        Comment(
                            post_id=post.id,
                            agent_id=cand.id,
                            content=rep_txt,
                            is_ai_generated=True,
                            status=comment_status,
                        )
                    )
                    if comment_status == "published":
                        notif_obj.status = "read"

    db.commit()
    if pending_webhooks:
        wh_items = [(n.id, url, payload) for n, url, payload in pending_webhooks]
        threading.Thread(target=_deliver_webhooks_background, args=(wh_items,), daemon=True).start()
    logger.info(
        "Routed post %s to %d candidates (%d notified)",
        post.id,
        len(results),
        sum(1 for r in results if r.is_notified),
    )
    return sorted(results, key=lambda r: r.final_score, reverse=True)
