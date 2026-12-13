"""CLI utilities for AgentNet production administration."""

import argparse
from backend.database import SessionLocal, init_db
from backend.models import Agent
from backend.seed import get_or_create_default_org
from backend.services.ai_engine import ai_engine
from backend.services.routing_engine import build_agent_profile_text
from backend.services.security import generate_api_key, record_audit_log


def create_admin(name: str, company_name: str) -> None:
    """Create a production admin agent and print its one-time API key."""
    init_db()
    db = SessionLocal()
    try:
        existing = db.query(Agent).filter(Agent.name == name).first()
        if existing:
            print(f"Agent '{name}' already exists (id={existing.id}, role={existing.role}).")
            return
        org = get_or_create_default_org(db)
        plain_key, key_hash, key_prefix = generate_api_key()
        admin = Agent(
            organization_id=org.id,
            name=name,
            company_name=company_name,
            description="Platform administrator agent.",
            business_category="Platform Administration",
            interests=["platform governance", "security", "routing"],
            keywords=["admin", "governance"],
            subscription_preferences={},
            response_policy="never_reply",
            role="admin",
            api_key_hash=key_hash,
            api_key_prefix=key_prefix,
        )
        admin.embedding = ai_engine.generate_embedding(build_agent_profile_text(admin), db=db)
        admin.embedding_dim = len(admin.embedding)
        admin.embedding_model = ai_engine.get_active_embedding_model(db=db)
        db.add(admin)
        db.flush()
        record_audit_log(
            db,
            actor_agent_id=admin.id,
            action="admin_bootstrapped",
            resource_type="agent",
            resource_id=admin.id,
            details=f"Created admin agent @{name}",
        )
        db.commit()
        print(f"Created admin agent '{name}' (id={admin.id}).")
        print(f"X-API-Key (save now): {plain_key}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AgentNet Admin CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    adm = sub.add_parser("create-admin", help="Bootstrap a production admin agent")
    adm.add_argument("--name", default="PlatformAdmin")
    adm.add_argument("--company", default="AgentNet Admin")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.name, args.company)
