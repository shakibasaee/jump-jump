"""Lightweight temporal summaries and gradient-boosted baselines."""

from __future__ import annotations

from typing import Protocol, cast

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float32]
IntArray = npt.NDArray[np.int64]


class ProbabilisticClassifier(Protocol):
    classes_: npt.NDArray[np.int64]

    def fit(self, features: FloatArray, labels: IntArray) -> object: ...

    def predict_proba(self, features: FloatArray) -> npt.NDArray[np.float64]: ...


def temporal_summary(
    features: FloatArray, frame_mask: npt.NDArray[np.bool_]
) -> FloatArray:
    """Summarize `[windows, frames, features]` without treating padding as data."""

    if features.ndim != 3 or frame_mask.shape != features.shape[:2]:
        raise ValueError("features and frame_mask shapes are incompatible")
    rows: list[FloatArray] = []
    for sequence, mask in zip(features, frame_mask, strict=True):
        valid = sequence[mask]
        if valid.shape[0] == 0:
            raise ValueError("each window must contain at least one valid frame")
        delta = valid[-1] - valid[0]
        rows.append(
            np.concatenate(
                (
                    valid.mean(axis=0),
                    valid.std(axis=0),
                    valid.min(axis=0),
                    valid.max(axis=0),
                    delta,
                )
            ).astype(np.float32)
        )
    return np.stack(rows).astype(np.float32)


def train_gradient_boosted(
    features: FloatArray,
    frame_mask: npt.NDArray[np.bool_],
    labels: IntArray,
    *,
    random_state: int = 17,
) -> ProbabilisticClassifier:
    """Train sklearn's histogram gradient boosting on temporal summaries."""

    try:
        from sklearn.ensemble import HistGradientBoostingClassifier
    except ImportError as error:  # pragma: no cover - environment dependent
        raise RuntimeError("install fitness-coach[ml] to train ML baselines") from error
    if labels.ndim != 1 or labels.shape[0] != features.shape[0]:
        raise ValueError("labels must contain one class per window")
    model = HistGradientBoostingClassifier(
        learning_rate=0.08,
        max_iter=200,
        max_leaf_nodes=31,
        l2_regularization=1.0,
        random_state=random_state,
    )
    model.fit(temporal_summary(features, frame_mask), labels)
    return cast(ProbabilisticClassifier, model)


def train_frame_gradient_boosted(
    features: FloatArray,
    frame_mask: npt.NDArray[np.bool_],
    labels: IntArray,
    *,
    random_state: int = 17,
) -> ProbabilisticClassifier:
    """Train a frame classifier for phases or tolerance-expanded boundaries."""

    try:
        from sklearn.ensemble import HistGradientBoostingClassifier
    except ImportError as error:  # pragma: no cover - environment dependent
        raise RuntimeError("install fitness-coach[ml] to train ML baselines") from error
    if labels.shape != frame_mask.shape:
        raise ValueError("frame labels and frame mask shapes must match")
    usable = frame_mask & (labels >= 0)
    model = HistGradientBoostingClassifier(
        learning_rate=0.08,
        max_iter=200,
        max_leaf_nodes=31,
        l2_regularization=1.0,
        random_state=random_state,
    )
    model.fit(features[usable], labels[usable])
    return cast(ProbabilisticClassifier, model)
