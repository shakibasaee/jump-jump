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
    phase_classes: int = 4
    form_error_classes: int = 3
    hidden_size: int = 128


class CausalConv1d(nn.Module):
    """Left-pad a temporal convolution so it never observes future frames."""

    def __init__(
        self, in_channels: int, out_channels: int, kernel_size: int, dilation: int
    ) -> None:
        super().__init__()
        self.left_padding = dilation * (kernel_size - 1)
        self.convolution = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size,
            padding=0,
            dilation=dilation,
        )

    def forward(self, inputs: Tensor) -> Tensor:
        padded = nn.functional.pad(inputs, (self.left_padding, 0))
        return self.convolution(padded)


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
                CausalConv1d(dimensions.feature_count, hidden, 5, dilation=1),
                nn.ReLU(),
                CausalConv1d(hidden, hidden, 5, dilation=2),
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
        self.trial_validity_head = nn.Linear(hidden, 2)
        self.form_head = nn.Linear(hidden, dimensions.form_error_classes)

    def forward(self, features: Tensor, frame_mask: Tensor) -> dict[str, Tensor]:
        encoded = self._encode(features, frame_mask)
        weights = frame_mask.unsqueeze(-1).to(encoded.dtype)
        pooled = (encoded * weights).sum(dim=1) / weights.sum(dim=1).clamp_min(1)
        return {
            "trial_validity": self.trial_validity_head(pooled),
            "phase": self.phase_head(encoded),
            "rep_boundary": self.boundary_head(encoded),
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
    trial_validity: Tensor,
    trial_validity_mask: Tensor,
    phase: Tensor,
    phase_mask: Tensor,
    rep_boundary: Tensor,
    rep_boundary_mask: Tensor,
    form_error: Tensor,
    form_error_mask: Tensor,
    frame_mask: Tensor,
) -> Tensor:
    """Combine four independently masked tasks while excluding uncertain labels."""

    return sum(
        task_losses(
            outputs,
            trial_validity=trial_validity,
            trial_validity_mask=trial_validity_mask,
            phase=phase,
            phase_mask=phase_mask,
            rep_boundary=rep_boundary,
            rep_boundary_mask=rep_boundary_mask,
            form_error=form_error,
            form_error_mask=form_error_mask,
            frame_mask=frame_mask,
        ).values()
    )


def task_losses(
    outputs: dict[str, Tensor],
    *,
    trial_validity: Tensor,
    trial_validity_mask: Tensor,
    phase: Tensor,
    phase_mask: Tensor,
    rep_boundary: Tensor,
    rep_boundary_mask: Tensor,
    form_error: Tensor,
    form_error_mask: Tensor,
    frame_mask: Tensor,
) -> dict[str, Tensor]:
    """Return one loss per target so tasks can be trained or weighted separately."""

    valid_phase = frame_mask & phase_mask
    valid_boundary = frame_mask & rep_boundary_mask
    return {
        "trial_validity": _masked_cross_entropy(
            outputs["trial_validity"], trial_validity, trial_validity_mask
        ),
        "phase_classification": _masked_cross_entropy(
            outputs["phase"], phase, valid_phase
        ),
        "rep_boundary_detection": _masked_binary_cross_entropy(
            outputs["rep_boundary"], rep_boundary, valid_boundary.unsqueeze(-1)
        ),
        "form_error": _masked_binary_cross_entropy(
            outputs["form_error"], form_error, form_error_mask
        ),
    }


def _masked_cross_entropy(logits: Tensor, targets: Tensor, mask: Tensor) -> Tensor:
    selected = mask.bool()
    if not bool(selected.any()):
        return logits.sum() * 0
    return nn.functional.cross_entropy(logits[selected], targets[selected])


def _masked_binary_cross_entropy(
    logits: Tensor, targets: Tensor, mask: Tensor
) -> Tensor:
    selected = mask.bool().expand_as(logits)
    if not bool(selected.any()):
        return logits.sum() * 0
    return nn.functional.binary_cross_entropy_with_logits(
        logits[selected], targets[selected]
    )
