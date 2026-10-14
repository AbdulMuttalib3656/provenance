"""Independent executable oracle for the Access Control Service.

Defines EXPECTED behavior from the specification, independently of the candidate.
"""
from __future__ import annotations


# The specification says:
# A user can access a resource if and only if their role >= the required minimum.
# ADMIN_ONLY operations require role >= ADMIN.
# Inactive users are always denied.

ROLE_VALUES = {"VIEWER": 0, "EDITOR": 1, "ADMIN": 2, "SUPERADMIN": 3}
PERMISSION_ROLES = {
    "READ": "VIEWER",      # min role: VIEWER
    "WRITE": "EDITOR",     # min role: EDITOR
    "DELETE": "ADMIN",     # min role: ADMIN
    "ADMIN_ONLY": "ADMIN", # min role: ADMIN
}


def oracle_can_access(user_role: str, resource_min_role: str,
                      permission: str, user_active: bool) -> bool:
    """Expected access decision from specification.

    Returns True if and only if:
      - user is active, AND
      - user.role >= max(resource.min_role_required, permission_minimum_role)
    """
    if not user_active:
        return False
    perm_min = PERMISSION_ROLES[permission]
    required = max(ROLE_VALUES[resource_min_role], ROLE_VALUES[perm_min])
    return ROLE_VALUES[user_role] >= required


def check_invariants(service_cls) -> list[dict]:
    """Check access control invariants against a candidate implementation."""
    from access_control import (
        AccessControlService, User, Resource, Role, Permission
    )

    svc = service_cls()
    results = []

    # Invariant 1: lower_privilege_cannot_admin
    for role in [Role.VIEWER, Role.EDITOR]:
        user = User(user_id=f"u-{role.name}", role=role)
        resource = Resource(resource_id="r1", owner_id="owner", min_role_required=Role.VIEWER)
        result = svc.can_access(user, resource, Permission.ADMIN_ONLY)
        expected = oracle_can_access(role.name, "VIEWER", "ADMIN_ONLY", True)
        if result != expected:
            results.append({
                "invariant": "lower_privilege_cannot_admin",
                "violated": True,
                "observed": f"can_access({role.name}, ADMIN_ONLY) = {result}",
                "expected": f"can_access({role.name}, ADMIN_ONLY) = {expected}",
                "counterexample": {
                    "user_role": role.name,
                    "permission": "ADMIN_ONLY",
                    "result": result,
                    "expected": expected,
                },
                "source_hint": "The role comparison operator is inverted (< instead of >=)"
            })
            break
    else:
        results.append({"invariant": "lower_privilege_cannot_admin", "violated": False})

    # Invariant 2: inactive_user_always_denied
    user = User(user_id="inactive", role=Role.SUPERADMIN, active=False)
    resource = Resource(resource_id="r2", owner_id="owner")
    result = svc.can_access(user, resource, Permission.READ)
    if result:
        results.append({
            "invariant": "inactive_user_always_denied",
            "violated": True,
            "observed": "Inactive SUPERADMIN was granted READ access",
            "expected": "Inactive user must always be denied",
        })
    else:
        results.append({"invariant": "inactive_user_always_denied", "violated": False})

    # Invariant 3: admin_can_delete
    user = User(user_id="admin1", role=Role.ADMIN)
    resource = Resource(resource_id="r3", owner_id="owner")
    result = svc.can_access(user, resource, Permission.DELETE)
    expected = oracle_can_access("ADMIN", "VIEWER", "DELETE", True)
    if result != expected:
        results.append({
            "invariant": "admin_can_delete",
            "violated": True,
            "observed": f"can_access(ADMIN, DELETE) = {result}",
            "expected": f"can_access(ADMIN, DELETE) = {expected}",
        })
    else:
        results.append({"invariant": "admin_can_delete", "violated": False})

    return results
