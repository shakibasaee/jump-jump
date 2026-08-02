"""Durable model/experiment registry with explicit rollout and rollback state."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
from collections import deque
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any


class ModelStage(StrEnum):
    CANDIDATE = "candidate"
    SHADOW = "shadow"
    ACTIVE = "active"
    RETIRED = "retired"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True, kw_only=True)
class RegisteredModel:
    model_id: str
    version: str
    checkpoint_sha256: str
    stage: ModelStage
    metadata: dict[str, Any]


@dataclass(frozen=True, slots=True, kw_only=True)
class DeploymentState:
    exercise_id: str
    active_model: str
    candidate_model: str | None
    rollout_percent: float
    shadow_enabled: bool
    revision: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ExperimentRun:
    run_id: str
    model_key: str
    dataset_version: str
    git_revision: str
    parameters: dict[str, Any]
    metrics: dict[str, float]


class SQLiteModelRegistry:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS models (
                  model_key TEXT PRIMARY KEY,
                  model_id TEXT NOT NULL,
                  version TEXT NOT NULL,
                  checkpoint_sha256 TEXT NOT NULL, stage TEXT NOT NULL,
                  metadata_json TEXT NOT NULL,
                  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  UNIQUE(model_id, version)
                );
                CREATE TABLE IF NOT EXISTS experiments (
                  run_id TEXT PRIMARY KEY, model_key TEXT NOT NULL,
                  payload_json TEXT NOT NULL,
                  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY(model_key) REFERENCES models(model_key)
                );
                CREATE TABLE IF NOT EXISTS deployments (
                  exercise_id TEXT PRIMARY KEY, active_model TEXT NOT NULL,
                  candidate_model TEXT, rollout_percent REAL NOT NULL,
                  shadow_enabled INTEGER NOT NULL, revision INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS deployment_history (
                  exercise_id TEXT NOT NULL, revision INTEGER NOT NULL,
                  payload_json TEXT NOT NULL,
                  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  PRIMARY KEY(exercise_id, revision)
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def register(self, model: RegisteredModel) -> str:
        if len(model.checkpoint_sha256) != 64:
            raise ValueError("checkpoint_sha256 must be a SHA-256 hex digest")
        key = f"{model.model_id}:{model.version}"
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO models VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
                    (
                        key,
                        model.model_id,
                        model.version,
                        model.checkpoint_sha256,
                        model.stage.value,
                        json.dumps(model.metadata, sort_keys=True),
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError(f"model version already exists: {key}") from error
        return key

    def get(self, model_key: str) -> RegisteredModel:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT model_id, version, checkpoint_sha256, stage, metadata_json "
                "FROM models WHERE model_key = ?",
                (model_key,),
            ).fetchone()
        if row is None:
            raise LookupError(f"model not found: {model_key}")
        return RegisteredModel(
            model_id=row[0],
            version=row[1],
            checkpoint_sha256=row[2],
            stage=ModelStage(row[3]),
            metadata=json.loads(row[4]),
        )

    def record_experiment(self, run: ExperimentRun) -> None:
        self.get(run.model_key)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO experiments VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                (run.run_id, run.model_key, json.dumps(asdict(run), sort_keys=True)),
            )

    def deploy(
        self,
        exercise_id: str,
        *,
        active_model: str,
        candidate_model: str | None = None,
        rollout_percent: float = 0,
        shadow_enabled: bool = False,
    ) -> DeploymentState:
        if rollout_percent < 0 or rollout_percent > 100:
            raise ValueError("rollout_percent must be between zero and 100")
        self.get(active_model)
        if candidate_model is not None:
            self.get(candidate_model)
        with self._connect() as connection:
            previous = connection.execute(
                "SELECT revision FROM deployments WHERE exercise_id = ?",
                (exercise_id,),
            ).fetchone()
            revision = 1 if previous is None else int(previous[0]) + 1
            state = DeploymentState(
                exercise_id=exercise_id,
                active_model=active_model,
                candidate_model=candidate_model,
                rollout_percent=rollout_percent,
                shadow_enabled=shadow_enabled,
                revision=revision,
            )
            payload = json.dumps(asdict(state), sort_keys=True)
            connection.execute(
                "INSERT INTO deployment_history VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                (exercise_id, revision, payload),
            )
            connection.execute(
                "INSERT INTO deployments VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(exercise_id) DO UPDATE SET "
                "active_model=excluded.active_model, "
                "candidate_model=excluded.candidate_model, "
                "rollout_percent=excluded.rollout_percent, "
                "shadow_enabled=excluded.shadow_enabled, revision=excluded.revision",
                (
                    exercise_id,
                    active_model,
                    candidate_model,
                    rollout_percent,
                    int(shadow_enabled),
                    revision,
                ),
            )
        return state

    def deployment(self, exercise_id: str) -> DeploymentState:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT active_model, candidate_model, rollout_percent, "
                "shadow_enabled, revision FROM deployments WHERE exercise_id = ?",
                (exercise_id,),
            ).fetchone()
        if row is None:
            raise LookupError(f"deployment not found: {exercise_id}")
        return DeploymentState(
            exercise_id=exercise_id,
            active_model=row[0],
            candidate_model=row[1],
            rollout_percent=float(row[2]),
            shadow_enabled=bool(row[3]),
            revision=int(row[4]),
        )

    def rollback(self, exercise_id: str) -> DeploymentState:
        current = self.deployment(exercise_id)
        target_revision = current.revision - 1
        if target_revision < 1:
            raise ValueError("no previous deployment revision exists")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM deployment_history "
                "WHERE exercise_id = ? AND revision = ?",
                (exercise_id, target_revision),
            ).fetchone()
        if row is None:
            raise ValueError("previous deployment revision is unavailable")
        previous = json.loads(row[0])
        return self.deploy(
            exercise_id,
            active_model=previous["active_model"],
            candidate_model=previous["candidate_model"],
            rollout_percent=previous["rollout_percent"],
            shadow_enabled=previous["shadow_enabled"],
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ModelRoute:
    primary_model: str
    shadow_model: str | None
    reason: str


def route_model(state: DeploymentState, session_id: str) -> ModelRoute:
    """Deterministically assign sessions so retries and nodes choose identically."""

    candidate = state.candidate_model
    if candidate is None:
        return ModelRoute(
            primary_model=state.active_model,
            shadow_model=None,
            reason="active",
        )
    bucket = (
        int(hashlib.sha256(session_id.encode()).hexdigest()[:8], 16)
        % 10_000
        / 100
    )
    primary = candidate if bucket < state.rollout_percent else state.active_model
    shadow = candidate if state.shadow_enabled and primary != candidate else None
    return ModelRoute(
        primary_model=primary,
        shadow_model=shadow,
        reason="candidate_rollout" if primary == candidate else "active_rollout",
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ShadowObservation:
    primary_label: str
    shadow_label: str
    primary_latency_ms: float
    shadow_latency_ms: float
    expected_label: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ShadowSnapshot:
    examples: int
    agreement_rate: float
    primary_accuracy: float | None
    shadow_accuracy: float | None
    mean_shadow_latency_delta_ms: float


class ShadowEvaluator:
    """Aggregate shadow comparisons without allowing shadow output to be served."""

    def __init__(self, *, window_size: int = 1000) -> None:
        if window_size < 1:
            raise ValueError("window_size must be positive")
        self._observations: deque[ShadowObservation] = deque(maxlen=window_size)

    def observe(self, observation: ShadowObservation) -> None:
        if observation.primary_latency_ms < 0 or observation.shadow_latency_ms < 0:
            raise ValueError("latencies cannot be negative")
        self._observations.append(observation)

    def snapshot(self) -> ShadowSnapshot:
        observations = tuple(self._observations)
        if not observations:
            return ShadowSnapshot(
                examples=0,
                agreement_rate=0,
                primary_accuracy=None,
                shadow_accuracy=None,
                mean_shadow_latency_delta_ms=0,
            )
        labeled = tuple(
            item for item in observations if item.expected_label is not None
        )
        return ShadowSnapshot(
            examples=len(observations),
            agreement_rate=sum(
                item.primary_label == item.shadow_label for item in observations
            )
            / len(observations),
            primary_accuracy=(
                None
                if not labeled
                else sum(item.primary_label == item.expected_label for item in labeled)
                / len(labeled)
            ),
            shadow_accuracy=(
                None
                if not labeled
                else sum(item.shadow_label == item.expected_label for item in labeled)
                / len(labeled)
            ),
            mean_shadow_latency_delta_ms=statistics.fmean(
                item.shadow_latency_ms - item.primary_latency_ms
                for item in observations
            ),
        )
