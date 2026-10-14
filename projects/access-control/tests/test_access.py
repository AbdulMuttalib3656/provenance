"""Unit tests for Access Control Service."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from access_control import AccessControlService, User, Resource, Role, Permission


def test_user_creation():
    user = User(user_id="u1", role=Role.ADMIN)
    assert user.role == Role.ADMIN
    assert user.active is True


def test_resource_creation():
    res = Resource(resource_id="r1", owner_id="u1", min_role_required=Role.VIEWER)
    assert res.resource_id == "r1"
    assert res.owner_id == "u1"
