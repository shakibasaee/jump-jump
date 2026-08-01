"""Probability calibration and selective-prediction metrics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]


def softmax(logits: FloatArray, temperature: float = 1.0) -> FloatArray:
    if temperature <= 0:
        raise ValueError("temperature must be positive")
    shifted = logits / temperature
    shifted -= np.max(shifted, axis=1, keepdims=True)
    exponentials = np.exp(shifted)
    return cast(
        FloatArray,
        exponentials / np.sum(exponentials, axis=1, keepdims=True),
    )


@dataclass(frozen=True, slots=True)
class TemperatureScaler:
    temperature: float = 1.0

    @classmethod
    def fit(cls, logits: FloatArray, labels: IntArray) -> TemperatureScaler:
        _validate(logits, labels)
        candidates = np.geomspace(0.05, 20.0, num=400)
        losses = [
            _negative_log_likelihood(softmax(logits, value), labels)
            for value in candidates
        ]
        return cls(float(candidates[int(np.argmin(losses))]))

    def probabilities(self, logits: FloatArray) -> FloatArray:
        if logits.ndim != 2:
            raise ValueError("logits must have shape [examples, classes]")
        return softmax(logits, self.temperature)


def expected_calibration_error(
    probabilities: FloatArray, labels: IntArray, *, bins: int = 15
) -> float:
    _validate(probabilities, labels)
    if bins < 2:
        raise ValueError("bins must be at least two")
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    result = 0.0
    boundaries = np.linspace(0.0, 1.0, bins + 1)
    for index in range(bins):
        include = (confidence > boundaries[index]) & (
            confidence <= boundaries[index + 1]
        )
        if index == 0:
            include |= confidence == 0
        if np.any(include):
            result += float(np.mean(include)) * abs(
                float(np.mean(correct[include])) - float(np.mean(confidence[include]))
            )
    return result


def multiclass_brier_score(probabilities: FloatArray, labels: IntArray) -> float:
    _validate(probabilities, labels)
    targets = np.zeros_like(probabilities)
    targets[np.arange(labels.size), labels] = 1
    return float(np.mean(np.sum((probabilities - targets) ** 2, axis=1)))


def _negative_log_likelihood(probabilities: FloatArray, labels: IntArray) -> float:
    selected = probabilities[np.arange(labels.size), labels]
    return float(-np.mean(np.log(np.clip(selected, 1e-12, 1.0))))


def _validate(values: FloatArray, labels: IntArray) -> None:
    if values.ndim != 2 or labels.ndim != 1 or values.shape[0] != labels.shape[0]:
        raise ValueError("values and labels must have compatible example dimensions")
    if values.shape[0] == 0 or np.any(labels < 0) or np.any(labels >= values.shape[1]):
        raise ValueError("labels must identify a class for every example")
