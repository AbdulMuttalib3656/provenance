"""Clean Reference Service — CORRECT implementation.

This is the clean reference project. PROVENANCE should detect ZERO violations
within the configured verification scope.

This demonstrates that PROVENANCE correctly accepts correct implementations
and does not produce false alarms.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


class SessionStatus(Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


@dataclass
class Session:
    session_id: str
    user_id: str
    status: SessionStatus = SessionStatus.ACTIVE
    actions: list[str] = field(default_factory=list)


class SessionService:
    """Session lifecycle management — correctly implemented.

    Specification:
      - A session starts ACTIVE
      - An ACTIVE session can be used or expired
      - An EXPIRED session can be refreshed back to ACTIVE
      - A REVOKED session cannot be refreshed or used
      - Only ACTIVE sessions can perform actions
    """

    def use(self, session: Session, action: str) -> bool:
        """Perform an action in an ACTIVE session."""
        if session.status != SessionStatus.ACTIVE:
            return False
        session.actions.append(action)
        return True

    def expire(self, session: Session) -> bool:
        """Expire an ACTIVE session."""
        if session.status != SessionStatus.ACTIVE:
            return False
        session.status = SessionStatus.EXPIRED
        return True

    def refresh(self, session: Session) -> bool:
        """Refresh an EXPIRED session back to ACTIVE.

        Cannot refresh REVOKED sessions (correctly enforced).
        """
        if session.status != SessionStatus.EXPIRED:
            return False
        session.status = SessionStatus.ACTIVE
        return True

    def revoke(self, session: Session) -> bool:
        """Permanently revoke a session. Cannot be undone."""
        if session.status == SessionStatus.REVOKED:
            return False
        session.status = SessionStatus.REVOKED
        return True

    def is_valid(self, session: Session) -> bool:
        """Check if a session is valid for use."""
        return session.status == SessionStatus.ACTIVE
