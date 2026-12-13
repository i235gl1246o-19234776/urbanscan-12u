"""Training loop for the Siamese U-Net on synthetic bitemporal pairs."""
from __future__ import annotations

import random
from dataclasses import dataclass, replace
from pathlib import Path

from .dataset import ChangePair, make_dataset, split_dataset
from .metrics import Metrics, evaluate
from .siamese_unet import SiameseUNet


@dataclass(frozen=True)
class TrainConfig:
    size: int = 32
    base: int = 4
    samples: int = 32
    steps: int = 80
    batch: int = 2
    learning_rate: float = 0.02
    beta1: float = 0.9
    beta2: float = 0.999
    decay: float = 0.998
    seed: int = 7
    threshold: float = 0.5
    validation_fraction: float = 0.25
    log_every: int = 10
    pos_weight: float | None = None  # None: derive from the training masks (capped)
    dice_weight: float = 0.5

    @property
    def block(self) -> int:
        return max(4, self.size // 4)


@dataclass
class TrainResult:
    model: SiameseUNet
    history: list[float]
    validation: Metrics
    train_pairs: list[ChangePair]
    validation_pairs: list[ChangePair]
    config: TrainConfig

    def summary(self) -> dict[str, float | int]:
        return {
            "steps": self.config.steps,
            "parameters": self.model.parameter_count(),
            "initial_loss": self.history[0] if self.history else 0.0,
            "final_loss": self.history[-1] if self.history else 0.0,
            "iou": self.validation.iou,
            "f1": self.validation.f1,
            "precision": self.validation.precision,
            "recall": self.validation.recall,
            "pixel_accuracy": self.validation.pixel_accuracy,
        }


def train(
    config: TrainConfig | None = None,
    pairs: list[ChangePair] | None = None,
    on_step=None,
) -> TrainResult:
    config = config or TrainConfig()
    if pairs is None:
        pairs = make_dataset(
            config.samples,
            size=config.size,
            seed=config.seed,
            block=config.block,
        )
    train_pairs, validation_pairs = split_dataset(pairs, config.validation_fraction)
    model = SiameseUNet(base=config.base, seed=config.seed)
    rng = random.Random(config.seed)
    history: list[float] = []
    learning_rate = config.learning_rate
    pos_weight = config.pos_weight
    if pos_weight is None:
        positives = sum(sum(row) for pair in train_pairs for row in pair.label)
        pixels = sum(len(pair.label) * len(pair.label[0]) for pair in train_pairs)
        neg = pixels - positives
        pos_weight = min(30.0, max(1.0, neg / max(1, positives)))

    for step in range(1, config.steps + 1):
        indices = [rng.randrange(len(train_pairs)) for _ in range(config.batch)]
        total = 0.0
        model.zero_grad()
        for index in indices:
            pair = train_pairs[index]
            total += model.loss_and_gradients(
                pair.pre,
                pair.post,
                pair.label,
                scale=1.0 / config.batch,
                pos_weight=pos_weight,
                dice_weight=config.dice_weight,
            )
        model.step(learning_rate, config.beta1, config.beta2)
        learning_rate *= config.decay
        history.append(total / config.batch)
        if on_step is not None:
            on_step(step, history[-1], learning_rate)

    validation = evaluate(model, validation_pairs, config.threshold)
    return TrainResult(model, history, validation, train_pairs, validation_pairs, config)


def small_config(**overrides) -> TrainConfig:
    """Fast configuration used by the unit tests."""
    base = TrainConfig(
        size=16,
        base=3,
        samples=12,
        steps=10,
        batch=2,
        learning_rate=0.01,
        seed=5,
        log_every=5,
    )
    return replace(base, **overrides) if overrides else base


def save_model(model: SiameseUNet, path: Path) -> None:
    model.save(path)
