"""Quality metrics for change masks."""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class Metrics:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    @property
    def total(self) -> int:
        return self.tp + self.fp + self.fn + self.tn

    @property
    def changed_pixels(self) -> int:
        return self.tp + self.fn

    @property
    def precision(self) -> float:
        denominator = self.tp + self.fp
        return self.tp / denominator if denominator else 1.0

    @property
    def recall(self) -> float:
        denominator = self.tp + self.fn
        return self.tp / denominator if denominator else 1.0

    @property
    def iou(self) -> float:
        denominator = self.tp + self.fp + self.fn
        return self.tp / denominator if denominator else 1.0

    @property
    def f1(self) -> float:
        precision = self.precision
        recall = self.recall
        return 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    @property
    def pixel_accuracy(self) -> float:
        return (self.tp + self.tn) / self.total if self.total else 1.0

    def __iadd__(self, other: "Metrics") -> "Metrics":
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn
        self.tn += other.tn
        return self

    def as_dict(self) -> dict[str, float | int]:
        payload = asdict(self)
        payload.update(
            precision=self.precision,
            recall=self.recall,
            iou=self.iou,
            f1=self.f1,
            pixel_accuracy=self.pixel_accuracy,
            changed_pixels=self.changed_pixels,
            total_pixels=self.total,
        )
        return payload


def confusion(prediction: list[list[int]], label: list[list[int]]) -> Metrics:
    if len(prediction) != len(label) or len(prediction[0]) != len(label[0]):
        raise ValueError("prediction and label must have the same shape")
    result = Metrics()
    for y, row in enumerate(prediction):
        target_row = label[y]
        for x, value in enumerate(row):
            target = target_row[x]
            if value and target:
                result.tp += 1
            elif value and not target:
                result.fp += 1
            elif not value and target:
                result.fn += 1
            else:
                result.tn += 1
    return result


def evaluate(model, pairs, threshold: float = 0.5) -> Metrics:
    total = Metrics()
    for pair in pairs:
        prediction = model.predict_mask(pair.pre, pair.post, threshold)
        total += confusion(prediction, pair.label)
    return total


def iou(prediction: list[list[int]], label: list[list[int]]) -> float:
    return confusion(prediction, label).iou
