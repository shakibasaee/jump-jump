"""API-key authentication, deny-by-default role authorization, and throttling."""

from __future__ import annotations

import hashlib
import hmac
from collections import defaultdict, deque
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from threading import Lock
from time import monotonic


class Permission(StrEnum):
    EXERCISE_READ = "exercise:read"
    SESSION_READ = "session:read"
    SESSION_WRITE = "session:write"
    MODEL_READ = "model:read"
    MODEL_WRITE = "model:write"
    OPERATIONS_READ = "operations:read"
    OPERATIONS_WRITE = "operations:write"


class Role(StrEnum):
    ATHLETE = "athlete"
    COACH = "coach"
    OPERATOR = "operator"
    ADMIN = "admin"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ATHLETE: frozenset(
        {Permission.EXERCISE_READ, Permission.SESSION_READ, Permission.SESSION_WRITE}
    ),
    Role.COACH: frozenset(
        {Permission.EXERCISE_READ, Permission.SESSION_READ, Permission.SESSION_WRITE}
    ),
    Role.OPERATOR: frozenset(
        {
            Permission.EXERCISE_READ,
            Permission.MODEL_READ,
            Permission.OPERATIONS_READ,
            Permission.OPERATIONS_WRITE,
        }
    ),
    Role.ADMIN: frozenset(Permission),
}


class AuthenticationError(PermissionError):
    pass


class AuthorizationError(PermissionError):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class Principal:
    subject_id: str
    roles: frozenset[Role]
    tenant_id: str
    credential_id: str

    @property
    def permissions(self) -> frozenset[Permission]:
        return frozenset(
            permission
            for role in self.roles
            for permission in ROLE_PERMISSIONS[role]
        )

    def require(self, permission: Permission) -> None:
        if permission not in self.permissions:
            raise AuthorizationError(f"missing permission: {permission.value}")


@dataclass(frozen=True, slots=True, kw_only=True)
class ApiCredential:
    credential_id: str
    token_sha256: str
    subject_id: str
    tenant_id: str
    roles: frozenset[Role]
    enabled: bool = True


class ApiKeyAuthenticator:
    """Verify high-entropy bearer keys by identifier and constant-time hash match."""

    def __init__(
        self, credentials: Mapping[str, ApiCredential], *, enabled: bool = True
    ) -> None:
        self._credentials = dict(credentials)
        self.enabled = enabled

    @classmethod
    def disabled(cls) -> ApiKeyAuthenticator:
        return cls({}, enabled=False)

    @classmethod
    def from_plaintext(
        cls,
        records: Mapping[str, tuple[str, str, str, frozenset[Role]]],
    ) -> ApiKeyAuthenticator:
        """Build from deployment secrets; plaintext values are never retained."""

        return cls(
            {
                credential_id: ApiCredential(
                    credential_id=credential_id,
                    token_sha256=_digest(token),
                    subject_id=subject_id,
                    tenant_id=tenant_id,
                    roles=roles,
                )
                for credential_id, (
                    token,
                    subject_id,
                    tenant_id,
                    roles,
                ) in records.items()
            }
        )

    def authenticate(self, authorization: str | None) -> Principal:
        if not self.enabled:
            return Principal(
                subject_id="local-development",
                tenant_id="local",
                credential_id="disabled-auth",
                roles=frozenset({Role.ADMIN}),
            )
        if authorization is None or not authorization.startswith("Bearer "):
            raise AuthenticationError("a bearer credential is required")
        token = authorization.removeprefix("Bearer ").strip()
        credential_id, separator, secret = token.partition(".")
        credential = self._credentials.get(credential_id)
        candidate = _digest(token)
        expected = "0" * 64 if credential is None else credential.token_sha256
        if (
            not separator
            or not secret
            or credential is None
            or not credential.enabled
            or not hmac.compare_digest(candidate, expected)
        ):
            raise AuthenticationError("invalid bearer credential")
        return Principal(
            subject_id=credential.subject_id,
            tenant_id=credential.tenant_id,
            credential_id=credential.credential_id,
            roles=credential.roles,
        )


class AuthenticationRateLimiter:
    """Bound failed attempts by caller key without retaining tokens or payloads."""

    def __init__(self, *, attempts: int = 10, window_seconds: float = 60) -> None:
        if attempts < 1 or window_seconds <= 0:
            raise ValueError("rate-limit values must be positive")
        self._attempts = attempts
        self._window = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, caller_key: str, *, now: float | None = None) -> bool:
        timestamp = monotonic() if now is None else now
        with self._lock:
            failures = self._failures[caller_key]
            while failures and failures[0] <= timestamp - self._window:
                failures.popleft()
            return len(failures) < self._attempts

    def failed(self, caller_key: str, *, now: float | None = None) -> None:
        timestamp = monotonic() if now is None else now
        with self._lock:
            self._failures[caller_key].append(timestamp)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
