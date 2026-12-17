"""Internal queue primitives. Caller owns transaction and supplies trusted UTC time."""
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from state.models import Outbox
from state.service import utc


def claim(db: Session, workspace: UUID, now: datetime) -> Outbox | None:
    row = db.scalar(select(Outbox).where(
        Outbox.workspace_id == workspace, Outbox.status.in_(("pending", "leased", "retry")),
        Outbox.available_at <= now).order_by(Outbox.available_at, Outbox.id)
        .limit(1).with_for_update(skip_locked=True))
    if row:
        row.status = "leased"
        row.attempts += 1
        row.lease = uuid4()
        row.available_at = now + timedelta(minutes=5)
        db.flush()
    return row


def finish(db: Session, workspace: UUID, key: UUID, lease: UUID, now: datetime,
           error: str | None = None) -> None:
    if error not in {None, "timeout", "network", "rate_limit", "invalid", "provider"}:
        raise ValueError("Use a sanitized error category")
    row = db.scalar(select(Outbox).filter_by(workspace_id=workspace, id=key, status="leased",
                                             lease=lease).with_for_update())
    if not row or utc(row.available_at) <= now:
        raise PermissionError("Expired or stale lease")
    row.lease = None
    row.error_code = error
    if error is None:
        row.status = "sent"
    elif row.attempts >= 5 or error == "invalid":
        row.status = "dead"
    else:
        row.status = "retry"
        row.available_at = now + timedelta(seconds=2 ** row.attempts)
    db.flush()
