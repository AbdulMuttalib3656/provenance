"""Independent executable oracle for Clean Reference Service.

Defines the expected session lifecycle invariants. All checks must pass.
"""
from __future__ import annotations


def check_invariants(service_cls) -> list[dict]:
    from session_service import SessionService, Session, SessionStatus

    svc = service_cls()
    results = []

    # Check 1: revoked sessions cannot be used
    session = Session(session_id="s1", user_id="u1")
    svc.revoke(session)
    res = svc.use(session, "action")
    if res:
        results.append({
            "invariant": "revoked_sessions_cannot_be_used",
            "violated": True,
            "observed": "use() succeeded on REVOKED session",
            "expected": "use() must return False on REVOKED session",
        })
    else:
        results.append({"invariant": "revoked_sessions_cannot_be_used", "violated": False})

    # Check 2: revoked sessions cannot be refreshed
    session2 = Session(session_id="s2", user_id="u2")
    svc.revoke(session2)
    res2 = svc.refresh(session2)
    if res2:
        results.append({
            "invariant": "revoked_sessions_cannot_be_refreshed",
            "violated": True,
            "observed": "refresh() succeeded on REVOKED session",
            "expected": "refresh() must return False on REVOKED session",
        })
    else:
        results.append({"invariant": "revoked_sessions_cannot_be_refreshed", "violated": False})

    # Check 3: only active sessions can act
    session3 = Session(session_id="s3", user_id="u3")
    svc.expire(session3)
    res3 = svc.use(session3, "action")
    if res3:
        results.append({
            "invariant": "only_active_sessions_can_act",
            "violated": True,
            "observed": "use() succeeded on EXPIRED session",
            "expected": "use() must return False on EXPIRED session",
        })
    else:
        results.append({"invariant": "only_active_sessions_can_act", "violated": False})

    return results
