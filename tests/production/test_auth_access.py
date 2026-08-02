"""Authentication, role authorization, throttling, and object ownership tests."""

from pathlib import Path

import pytest

from fitness_coach.production.access import (
    InMemorySessionAccessStore,
    SQLiteSessionAccessStore,
)
from fitness_coach.production.auth import (
    ApiKeyAuthenticator,
    AuthenticationError,
    AuthenticationRateLimiter,
    AuthorizationError,
    Permission,
    Principal,
    Role,
)


def principal(subject: str, role: Role = Role.ATHLETE) -> Principal:
    return Principal(
        subject_id=subject,
        tenant_id="tenant-a",
        credential_id=f"key-{subject}",
        roles=frozenset({role}),
    )


def test_authenticator_hashes_keys_and_roles_deny_by_default() -> None:
    token = "athlete." + "a" * 40
    authenticator = ApiKeyAuthenticator.from_plaintext(
        {"athlete": (token, "user-1", "tenant-a", frozenset({Role.ATHLETE}))}
    )

    identity = authenticator.authenticate(f"Bearer {token}")
    identity.require(Permission.SESSION_WRITE)
    with pytest.raises(AuthorizationError, match="missing permission"):
        identity.require(Permission.OPERATIONS_READ)
    for invalid in (None, "Basic value", "Bearer athlete.wrong"):
        with pytest.raises(AuthenticationError):
            authenticator.authenticate(invalid)


def test_disabled_authentication_is_local_admin() -> None:
    identity = ApiKeyAuthenticator.disabled().authenticate(None)
    identity.require(Permission.MODEL_WRITE)
    assert Role.ADMIN in identity.roles


def test_failed_authentication_rate_limit_expires() -> None:
    limiter = AuthenticationRateLimiter(attempts=2, window_seconds=10)
    assert limiter.allow("client", now=0)
    limiter.failed("client", now=0)
    limiter.failed("client", now=1)
    assert not limiter.allow("client", now=2)
    assert limiter.allow("client", now=11)


@pytest.mark.parametrize("sqlite", [False, True])
def test_session_access_is_tenant_and_subject_scoped(
    tmp_path: Path, sqlite: bool
) -> None:
    store = (
        SQLiteSessionAccessStore(tmp_path / "access.sqlite3")
        if sqlite
        else InMemorySessionAccessStore()
    )
    owner = principal("owner")
    stranger = principal("stranger")
    admin = principal("admin", Role.ADMIN)
    store.register("session-1", owner)

    assert store.can_access("session-1", owner)
    assert not store.can_access("session-1", stranger)
    assert store.can_access("session-1", admin)
    store.grant("session-1", "tenant-a", "stranger")
    assert store.can_access("session-1", stranger)
    store.authorize("session-1", stranger)
    with pytest.raises(ValueError, match="already registered"):
        store.register("session-1", owner)
    store.delete("session-1")
    assert not store.can_access("session-1", owner)
