"""Access Control Service — FAULTY implementation.

Semantic fault: A user with VIEWER role can perform ADMIN-only operations
because the role elevation check is inverted (< instead of >=).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum


class Role(IntEnum):
    VIEWER = 0
    EDITOR = 1
    ADMIN = 2
    SUPERADMIN = 3


class Permission(IntEnum):
    READ = 0
    WRITE = 1
    DELETE = 2
    ADMIN_ONLY = 3


@dataclass
class User:
    user_id: str
    role: Role
    active: bool = True
    audit_log: list[str] = field(default_factory=list)


@dataclass
class Resource:
    resource_id: str
    owner_id: str
    min_role_required: Role = Role.VIEWER


class AccessControlService:
    """Role-based access control.

    Specification:
      - A user can perform an action if their role >= the required role
      - ADMIN_ONLY operations require ADMIN or higher
      - Inactive users are always denied
      - All decisions are logged
    """

    def can_access(self, user: User, resource: Resource, permission: Permission) -> bool:
        """Check if user can access resource with given permission.

        BUG: The role comparison is inverted.
        Should be: user.role >= required_role
        Is:        user.role <  required_role  (FAULT)
        """
        if not user.active:
            user.audit_log.append(f"DENIED inactive {permission.name} on {resource.resource_id}")
            return False
        required_role = max(resource.min_role_required, self._permission_role(permission))
        # FAULT: < instead of >=
        if user.role < required_role:
            user.audit_log.append(f"GRANTED {permission.name} on {resource.resource_id}")
            return True
        user.audit_log.append(f"DENIED {permission.name} on {resource.resource_id}")
        return False

    def _permission_role(self, permission: Permission) -> Role:
        """Minimum role required for a given permission type."""
        return {
            Permission.READ: Role.VIEWER,
            Permission.WRITE: Role.EDITOR,
            Permission.DELETE: Role.ADMIN,
            Permission.ADMIN_ONLY: Role.ADMIN,
        }[permission]

    def elevate_role(self, requestor: User, target: User, new_role: Role) -> bool:
        """Elevate target user role. Requires requestor to be SUPERADMIN."""
        if requestor.role < Role.SUPERADMIN:
            return False
        target.role = new_role
        requestor.audit_log.append(f"ELEVATED {target.user_id} to {new_role.name}")
        return True
