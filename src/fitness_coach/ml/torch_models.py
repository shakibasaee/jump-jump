"""Optional PyTorch temporal baselines with shared multi-task heads."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import torch
from torch import Tensor, nn


class NeuralArchitecture(StrEnum):
    TCN = "tcn"
    GRU = "gru"
    LSTM = "lstm"
    CAUSAL_TRANSFORMER = "causal_transformer"


@dataclass(frozen=True, slots=True)
class MultiTaskDimensions:
    feature_count: int
    exercise_classes: int = 3
    phase_classes: int = 15
    form_error_classes: int = 3
    hidden_size: int = 128


class TemporalMultiTaskModel(nn.Module):
    """Shared temporal encoder for all four core tasks and narrow form errors."""

    def __init__(
        self, architecture: NeuralArchitecture, dimensions: MultiTaskDimensions
    ):
        super().__init__()
        self.architecture = architecture
        self.dimensions = dimensions
        hidden = dimensions.hidden_size
        if architecture is NeuralArchitecture.TCN:
            self.encoder: nn.Module = nn.Sequential(
                nn.Conv1d(dimensions.feature_count, hidden, 5, padding=4, dilation=1),
                nn.ReLU(),
                nn.Conv1d(hidden, hidden, 5, padding=8, dilation=2),
                nn.ReLU(),
            )
        elif architecture in (NeuralArchitecture.GRU, NeuralArchitecture.LSTM):
            recurrent = nn.GRU if architecture is NeuralArchitecture.GRU else nn.LSTM
            self.encoder = recurrent(
                dimensions.feature_count,
                hidden,
                batch_first=True,
                num_layers=2,
                dropout=0.1,
            )
        else:
            layer = nn.TransformerEncoderLayer(
                d_model=hidden, nhead=4, dim_feedforward=hidden * 4, batch_first=True
            )
            self.input_projection = nn.Linear(dimensions.feature_count, hidden)
            self.encoder = nn.TransformerEncoder(layer, num_layers=3)
        self.phase_head = nn.Linear(hidden, dimensions.phase_classes)
        self.boundary_head = nn.Linear(hidden, 2)
        self.exercise_head = nn.Linear(hidden, dimensions.exercise_classes)
        self.invalid_head = nn.Linear(hidden, 2)
        self.form_head = nn.Linear(hidden, dimensions.form_error_classes)

    def forward(self, features: Tensor, frame_mask: Tensor) -> dict[str, Tensor]:
        encoded = self._encode(features, frame_mask)
        weights = frame_mask.unsqueeze(-1).to(encoded.dtype)
        pooled = (encoded * weights).sum(dim=1) / weights.sum(dim=1).clamp_min(1)
        return {
            "exercise": self.exercise_head(pooled),
            "phase": self.phase_head(encoded),
            "boundary": self.boundary_head(encoded),
            "invalid": self.invalid_head(pooled),
            "form_error": self.form_head(pooled),
        }

    def _encode(self, features: Tensor, frame_mask: Tensor) -> Tensor:
        if self.architecture is NeuralArchitecture.TCN:
            encoded = self.encoder(features.transpose(1, 2)).transpose(1, 2)
            return encoded[:, : features.shape[1]]
        if self.architecture in (NeuralArchitecture.GRU, NeuralArchitecture.LSTM):
            output, _state = self.encoder(features)  # type: ignore[misc]
            return output
        projected = self.input_projection(features)
        length = features.shape[1]
        causal_mask = torch.triu(
            torch.ones(length, length, device=features.device, dtype=torch.bool),
            diagonal=1,
        )
        return self.encoder(  # type: ignore[no-any-return]
            projected, mask=causal_mask, src_key_padding_mask=~frame_mask
        )


def multitask_loss(
    outputs: dict[str, Tensor],
    *,
    exercise: Tensor,
    phase: Tensor,
    boundary: Tensor,
    invalid: Tensor,
    form_error: Tensor,
    frame_mask: Tensor,
) -> Tensor:
    """Combine the five supervised heads while excluding padded frames."""

    phase_logits = outputs["phase"][frame_mask]
    phase_targets = phase[frame_mask]
    boundary_logits = outputs["boundary"][frame_mask]
    boundary_targets = boundary[frame_mask]
    return (
        nn.functional.cross_entropy(outputs["exercise"], exercise)
        + nn.functional.cross_entropy(phase_logits, phase_targets)
        + nn.functional.binary_cross_entropy_with_logits(
            boundary_logits, boundary_targets
        )
        + nn.functional.cross_entropy(outputs["invalid"], invalid)
        + nn.functional.binary_cross_entropy_with_logits(
            outputs["form_error"], form_error
        )
    )
