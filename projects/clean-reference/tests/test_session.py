"""Unit tests for Clean Reference Service."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from session_service import SessionService, Session, SessionStatus


def test_session_lifecycle():
    svc = SessionService()
    s = Session(session_id="s1", user_id="u1")
    assert s.status == SessionStatus.ACTIVE
    assert svc.use(s, "view_dashboard") is True
    assert svc.expire(s) is True
    assert s.status == SessionStatus.EXPIRED
    assert svc.refresh(s) is True
    assert s.status == SessionStatus.ACTIVE
    assert svc.revoke(s) is True
    assert s.status == SessionStatus.REVOKED
    assert svc.use(s, "view_dashboard") is False
    assert svc.refresh(s) is False
