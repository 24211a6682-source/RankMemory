"""Internal queries. Use a fresh transaction and tenant context per operation."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from state.models import Activity, Member, Profile, Website, Workspace


class Repository:
    def __init__(self, session: Session, actor: UUID, workspace: UUID):
        self.db, self.actor, self.workspace = session, actor, workspace

    def authorize(self, roles: set[str]) -> str:
        user = self.db.get(Profile, self.actor)
        space = self.db.scalar(select(Workspace).where(
            Workspace.id == self.workspace, Workspace.active))
        if not user or not user.active or not space:
            raise PermissionError("Access denied")
        role = "owner" if self.actor == space.owner_id else self.db.scalar(
            select(Member.role).filter_by(workspace_id=self.workspace, user_id=self.actor))
        if not role or role not in roles:
            raise PermissionError("Access denied")
        return role

    def site(self, site_id: UUID) -> Website:
        site = self.db.scalar(select(Website).filter_by(
            workspace_id=self.workspace, id=site_id, active=True))
        if not site:
            raise PermissionError("Access denied")
        return site

    def log(self, event: str, resource: UUID) -> None:
        self.db.add(Activity(workspace_id=self.workspace, actor_id=self.actor,
                             event=event, resource_id=resource))
