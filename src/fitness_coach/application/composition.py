"""Single composition root for concrete production dependencies."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from importlib.metadata import EntryPoint
from pathlib import Path

from fitness_coach.application.service import FitnessCoachService
from fitness_coach.catalog import ExerciseContentRegistry, load_content_directory
from fitness_coach.config import Settings, StorageBackend
from fitness_coach.exercises import (
    ExerciseRegistry,
    ExerciseSpec,
    load_entrypoint_plugins,
    load_exercise_directory,
)
from fitness_coach.exercises.push_up.plugin import register_push_up
from fitness_coach.exercises.squat.plugin import register_squat
from fitness_coach.exercises.vertical_jump.plugin import register_vertical_jump
from fitness_coach.production.access import (
    InMemorySessionAccessStore,
    SessionAccessStore,
    SQLiteSessionAccessStore,
)
from fitness_coach.production.auth import ApiKeyAuthenticator, Role
from fitness_coach.production.leases import (
    NullSessionLeaseStore,
    SessionLeaseStore,
    SQLiteSessionLeaseStore,
)
from fitness_coach.production.model_registry import SQLiteModelRegistry
from fitness_coach.production.pose_store import (
    NullPoseSampleStore,
    PoseSampleStore,
    SQLitePoseSampleStore,
)
from fitness_coach.sessions import (
    InMemorySessionStore,
    SessionPolicy,
    SessionStore,
    SQLiteSessionStore,
)

ExerciseRegistrar = Callable[[ExerciseRegistry, ExerciseSpec], None]
BUILTIN_REGISTRARS: Mapping[str, ExerciseRegistrar] = {
    "push_up": register_push_up,
    "squat": register_squat,
    "vertical_jump": register_vertical_jump,
}


class CompositionError(RuntimeError):
    """Raised when installed code and exercise configuration disagree."""


@dataclass(frozen=True, slots=True)
class ApplicationContainer:
    """Concrete dependencies built once at the application boundary."""

    settings: Settings
    registry: ExerciseRegistry
    content: ExerciseContentRegistry
    store: SessionStore
    pose_store: PoseSampleStore
    lease_store: SessionLeaseStore
    access_store: SessionAccessStore
    authenticator: ApiKeyAuthenticator
    model_registry: SQLiteModelRegistry | None
    service: FitnessCoachService
    loaded_entrypoints: tuple[str, ...] = ()


def build_exercise_registry(
    config_directory: Path,
    *,
    registrars: Mapping[str, ExerciseRegistrar] = BUILTIN_REGISTRARS,
    load_plugins: bool = True,
    discovered_plugins: Iterable[EntryPoint] | None = None,
) -> tuple[ExerciseRegistry, tuple[str, ...]]:
    """Load definitions and register built-in plus installed exercise plugins."""

    registry = ExerciseRegistry()
    for spec in load_exercise_directory(config_directory):
        try:
            registrar = registrars[spec.exercise_id]
        except KeyError as error:
            raise CompositionError(
                f"no analyzer registrar for configured exercise: {spec.exercise_id}"
            ) from error
        registrar(registry, spec)
    loaded = (
        load_entrypoint_plugins(registry, discovered=discovered_plugins)
        if load_plugins
        else ()
    )
    return registry, loaded


def build_application(
    settings: Settings | None = None,
    *,
    config_directory: Path | None = None,
    content_directory: Path | None = None,
    store: SessionStore | None = None,
    load_plugins: bool = True,
    discovered_plugins: Iterable[EntryPoint] | None = None,
) -> ApplicationContainer:
    """Build the complete framework-neutral application dependency graph."""

    resolved_settings = settings or Settings()
    registry, loaded = build_exercise_registry(
        config_directory or resolved_settings.exercise_config_directory,
        load_plugins=load_plugins,
        discovered_plugins=discovered_plugins,
    )
    content = ExerciseContentRegistry(
        load_content_directory(
            content_directory or resolved_settings.exercise_content_directory
        )
    )
    definition_ids = frozenset(registry.definitions)
    content_ids = frozenset(item.exercise_id for item in content.all())
    if definition_ids != content_ids:
        raise CompositionError(
            "exercise analyzer and presentation content identifiers must match"
        )
    if store is not None:
        resolved_store = store
    elif resolved_settings.storage_backend is StorageBackend.SQLITE:
        resolved_store = SQLiteSessionStore(resolved_settings.session_database_path)
    else:
        resolved_store = InMemorySessionStore()
    if resolved_settings.storage_backend is StorageBackend.SQLITE:
        pose_store: PoseSampleStore = SQLitePoseSampleStore(
            resolved_settings.pose_database_path
        )
        lease_store: SessionLeaseStore = SQLiteSessionLeaseStore(
            resolved_settings.control_database_path
        )
        access_store: SessionAccessStore = SQLiteSessionAccessStore(
            resolved_settings.control_database_path
        )
        model_registry = SQLiteModelRegistry(resolved_settings.control_database_path)
    else:
        pose_store = NullPoseSampleStore()
        lease_store = NullSessionLeaseStore()
        access_store = InMemorySessionAccessStore()
        model_registry = None
    authenticator = _build_authenticator(resolved_settings)
    service = FitnessCoachService(
        registry,
        resolved_store,
        session_policy=SessionPolicy(
            rest_after_ms=resolved_settings.session_rest_after_ms
        ),
        pose_store=pose_store,
        lease_store=lease_store,
        node_id=resolved_settings.node_id,
        lease_ttl_seconds=resolved_settings.session_lease_ttl_seconds,
    )
    return ApplicationContainer(
        settings=resolved_settings,
        registry=registry,
        content=content,
        store=resolved_store,
        pose_store=pose_store,
        lease_store=lease_store,
        access_store=access_store,
        authenticator=authenticator,
        model_registry=model_registry,
        service=service,
        loaded_entrypoints=loaded,
    )


def _build_authenticator(settings: Settings) -> ApiKeyAuthenticator:
    if not settings.auth_enabled:
        return ApiKeyAuthenticator.disabled()
    records: dict[str, tuple[str, str, str, frozenset[Role]]] = {}
    for item in settings.auth_credentials:
        try:
            credential_id = str(item["credential_id"])
            token = str(item["token"])
            subject_id = str(item["subject_id"])
            tenant_id = str(item["tenant_id"])
            roles = frozenset(Role(str(role)) for role in item["roles"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("invalid authentication credential record") from error
        if not all((credential_id, subject_id, tenant_id, roles)):
            raise ValueError("credential identity and roles cannot be empty")
        if not token.startswith(f"{credential_id}.") or len(token) < 32:
            raise ValueError("credential token must be identified and high entropy")
        records[credential_id] = (token, subject_id, tenant_id, roles)
    return ApiKeyAuthenticator.from_plaintext(records)
