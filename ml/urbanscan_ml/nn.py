"""Tiny 2-D convolutional primitives on plain Python lists.

Tensors are nested lists ``x[y][x][channel]``. Everything is stdlib-only so the
ML module runs in the same environment as the rest of the project: no NumPy,
no PyTorch, no GPU.

The code is deliberately small but not a toy: convolutions are real
cross-correlations with padding and stride, and every layer implements an exact
backward pass, so the network can be trained by gradient descent. Numerical
gradient checks live in ``ml/tests/test_ml.py``.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

Tensor = list[list[list[float]]]


def zeros(height: int, width: int, channels: int) -> Tensor:
    return [[[0.0] * channels for _ in range(width)] for _ in range(height)]


def zeros4(a: int, b: int, c: int, d: int) -> list[list[list[list[float]]]]:
    return [[[[0.0] * d for _ in range(c)] for _ in range(b)] for _ in range(a)]


def image_to_tensor(image: list[list[float]]) -> Tensor:
    """Grayscale ``[h][w]`` image in 0..1 -> ``[h][w][1]`` tensor."""
    return [[[float(value)] for value in row] for row in image]


def tensor_to_image(tensor: Tensor) -> list[list[float]]:
    return [[pixel[0] for pixel in row] for row in tensor]


def _pad(x: Tensor, pad: int) -> Tensor:
    if pad == 0:
        return x
    height = len(x)
    width = len(x[0])
    channels = len(x[0][0])
    out = zeros(height + 2 * pad, width + 2 * pad, channels)
    for y in range(height):
        for xx in range(width):
            out[y + pad][xx + pad] = list(x[y][xx])
    return out


def _crop(x: Tensor, pad: int) -> Tensor:
    if pad == 0:
        return x
    height = len(x)
    width = len(x[0])
    return [
        [list(x[y + pad][xx + pad]) for xx in range(pad, width - pad)]
        for y in range(pad, height - pad)
    ]


class Conv:
    """2-D convolution with square kernel, zero padding and optional stride."""

    def __init__(
        self,
        in_channels: int,
        out_channels: int,
        kernel: int = 3,
        stride: int = 1,
        rng: random.Random | None = None,
    ) -> None:
        if kernel % 2 == 0:
            raise ValueError("kernel size must be odd")
        self.in_channels = in_channels
        self.out_channels = out_channels
        self.kernel = kernel
        self.stride = stride
        self.pad = kernel // 2
        rng = rng or random.Random(0)
        # He initialization: keeps activations from exploding for ReLU stacks.
        scale = math.sqrt(2.0 / (in_channels * kernel * kernel))
        self.weight = [
            [[[rng.uniform(-scale, scale) for _ in range(kernel)] for _ in range(kernel)]
             for _ in range(in_channels)]
            for _ in range(out_channels)
        ]
        self.bias = [0.0] * out_channels
        self.grad_weight = zeros4(out_channels, in_channels, kernel, kernel)
        self.grad_bias = [0.0] * out_channels
        # Adam optimizer state.
        self.m_weight = zeros4(out_channels, in_channels, kernel, kernel)
        self.v_weight = zeros4(out_channels, in_channels, kernel, kernel)
        self.m_bias = [0.0] * out_channels
        self.v_bias = [0.0] * out_channels
        self.step_count = 0

    @property
    def parameter_count(self) -> int:
        return self.out_channels * self.in_channels * self.kernel * self.kernel + self.out_channels

    def forward(self, x: Tensor) -> tuple[Tensor, tuple[Tensor, int, int]]:
        height = len(x)
        width = len(x[0])
        padded = _pad(x, self.pad)
        out_h = (height + 2 * self.pad - self.kernel) // self.stride + 1
        out_w = (width + 2 * self.pad - self.kernel) // self.stride + 1
        out = zeros(out_h, out_w, self.out_channels)
        k = self.kernel
        for oy in range(out_h):
            base_y = oy * self.stride
            for ox in range(out_w):
                base_x = ox * self.stride
                acc = list(self.bias)
                for i in range(self.in_channels):
                    for ky in range(k):
                        row = padded[base_y + ky]
                        for kx in range(k):
                            value = row[base_x + kx][i]
                            if value == 0.0:
                                continue
                            weights = self.weight
                            for o in range(self.out_channels):
                                acc[o] += weights[o][i][ky][kx] * value
                out[oy][ox] = acc
        return out, (padded, out_h, out_w)

    def backward(self, dy: Tensor, cache: tuple[Tensor, int, int]) -> Tensor:
        padded, out_h, out_w = cache
        k = self.kernel
        pad = self.pad
        dx_padded = zeros(
            len(padded),
            len(padded[0]),
            self.in_channels,
        )
        for oy in range(out_h):
            base_y = oy * self.stride
            for ox in range(out_w):
                base_x = ox * self.stride
                gradient = dy[oy][ox]
                for o in range(self.out_channels):
                    g = gradient[o]
                    if g == 0.0:
                        continue
                    self.grad_bias[o] += g
                    for i in range(self.in_channels):
                        for ky in range(k):
                            row = padded[base_y + ky]
                            for kx in range(k):
                                self.grad_weight[o][i][ky][kx] += g * row[base_x + kx][i]
                                dx_padded[base_y + ky][base_x + kx][i] += g * self.weight[o][i][ky][kx]
        return _crop(dx_padded, pad)

    def step(
        self,
        learning_rate: float,
        beta1: float = 0.9,
        beta2: float = 0.999,
        eps: float = 1e-8,
    ) -> None:
        """One Adam update. Adam is used because the network is tiny and the
        masks are imbalanced: plain SGD needs far more steps to leave the
        all-background solution."""
        self.step_count += 1
        t = self.step_count
        correction1 = 1.0 - beta1**t
        correction2 = 1.0 - beta2**t
        for o in range(self.out_channels):
            for i in range(self.in_channels):
                for ky in range(self.kernel):
                    for kx in range(self.kernel):
                        grad = self.grad_weight[o][i][ky][kx]
                        m = beta1 * self.m_weight[o][i][ky][kx] + (1.0 - beta1) * grad
                        v = beta2 * self.v_weight[o][i][ky][kx] + (1.0 - beta2) * grad * grad
                        self.m_weight[o][i][ky][kx] = m
                        self.v_weight[o][i][ky][kx] = v
                        m_hat = m / correction1
                        v_hat = v / correction2
                        self.weight[o][i][ky][kx] -= learning_rate * m_hat / (math.sqrt(v_hat) + eps)
            grad = self.grad_bias[o]
            m = beta1 * self.m_bias[o] + (1.0 - beta1) * grad
            v = beta2 * self.v_bias[o] + (1.0 - beta2) * grad * grad
            self.m_bias[o] = m
            self.v_bias[o] = v
            self.bias[o] -= learning_rate * (m / correction1) / (math.sqrt(v / correction2) + eps)

    def zero_grad(self) -> None:
        for o in range(self.out_channels):
            self.grad_bias[o] = 0.0
            for i in range(self.in_channels):
                for ky in range(self.kernel):
                    for kx in range(self.kernel):
                        self.grad_weight[o][i][ky][kx] = 0.0

    def state(self) -> dict[str, object]:
        return {"weight": self.weight, "bias": self.bias}

    def load_state(self, state: dict[str, object]) -> None:
        weight = state["weight"]
        bias = state["bias"]
        if (
            len(weight) != self.out_channels
            or len(weight[0]) != self.in_channels
            or len(weight[0][0]) != self.kernel
            or len(bias) != self.out_channels
        ):
            raise ValueError("state shape does not match layer configuration")
        self.weight = weight  # type: ignore[assignment]
        self.bias = list(bias)  # type: ignore[arg-type]


def relu(x: Tensor) -> Tensor:
    return [[[value if value > 0.0 else 0.0 for value in pixel] for pixel in row] for row in x]


def relu_backward(dy: Tensor, y: Tensor) -> Tensor:
    return [
        [[dy[y_index][x_index][c] if y[y_index][x_index][c] > 0.0 else 0.0
          for c in range(len(y[0][0]))]
         for x_index in range(len(y[0]))]
        for y_index in range(len(y))
    ]


def upsample2(x: Tensor) -> Tensor:
    height = len(x)
    width = len(x[0])
    channels = len(x[0][0])
    out = zeros(height * 2, width * 2, channels)
    for y in range(height):
        for xx in range(width):
            pixel = x[y][xx]
            out[2 * y][2 * xx] = list(pixel)
            out[2 * y][2 * xx + 1] = list(pixel)
            out[2 * y + 1][2 * xx] = list(pixel)
            out[2 * y + 1][2 * xx + 1] = list(pixel)
    return out


def upsample2_backward(dy: Tensor) -> Tensor:
    out_h = len(dy) // 2
    out_w = len(dy[0]) // 2
    channels = len(dy[0][0])
    dx = zeros(out_h, out_w, channels)
    for y in range(out_h):
        for xx in range(out_w):
            for c in range(channels):
                dx[y][xx][c] = (
                    dy[2 * y][2 * xx][c]
                    + dy[2 * y][2 * xx + 1][c]
                    + dy[2 * y + 1][2 * xx][c]
                    + dy[2 * y + 1][2 * xx + 1][c]
                )
    return dx


def concat_channels(*tensors: Tensor) -> Tensor:
    height = len(tensors[0])
    width = len(tensors[0][0])
    channels = sum(len(t[0][0]) for t in tensors)
    out = zeros(height, width, channels)
    for y in range(height):
        for xx in range(width):
            pixel: list[float] = []
            for tensor in tensors:
                pixel.extend(tensor[y][xx])
            out[y][xx] = pixel
    return out


def split_channels(dy: Tensor, sizes: list[int]) -> list[Tensor]:
    height = len(dy)
    width = len(dy[0])
    parts = [zeros(height, width, size) for size in sizes]
    for y in range(height):
        for xx in range(width):
            offset = 0
            for part, size in zip(parts, sizes):
                part[y][xx] = list(dy[y][xx][offset:offset + size])
                offset += size
    return parts


def add(a: Tensor, b: Tensor) -> Tensor:
    return [
        [[a[y][x][c] + b[y][x][c] for c in range(len(a[0][0]))]
         for x in range(len(a[0]))]
        for y in range(len(a))
    ]


def abs_diff(a: Tensor, b: Tensor) -> Tensor:
    height = len(a)
    width = len(a[0])
    channels = len(a[0][0])
    out = zeros(height, width, channels)
    for y in range(height):
        for xx in range(width):
            out[y][xx] = [abs(a[y][xx][c] - b[y][xx][c]) for c in range(channels)]
    return out


def abs_diff_backward(dy: Tensor, a: Tensor, b: Tensor) -> tuple[Tensor, Tensor]:
    height = len(a)
    width = len(a[0])
    channels = len(a[0][0])
    da = zeros(height, width, channels)
    db = zeros(height, width, channels)
    for y in range(height):
        for xx in range(width):
            for c in range(channels):
                delta = a[y][xx][c] - b[y][xx][c]
                sign = 1.0 if delta > 0.0 else (-1.0 if delta < 0.0 else 0.0)
                da[y][xx][c] = dy[y][xx][c] * sign
                db[y][xx][c] = -da[y][xx][c]
    return da, db


def sigmoid(value: float) -> float:
    if value >= 0.0:
        return 1.0 / (1.0 + math.exp(-value))
    exponent = math.exp(value)
    return exponent / (1.0 + exponent)


def sigmoid_tensor(logits: Tensor) -> Tensor:
    return [[[sigmoid(value) for value in pixel] for pixel in row] for row in logits]


def bce_with_logits(
    logits: Tensor, target: list[list[int]], pos_weight: float = 1.0
) -> tuple[float, Tensor]:
    """Binary cross-entropy over a single-channel logit map.

    ``pos_weight`` scales the positive term, the standard way to compensate for
    change masks that are mostly background. Returns the mean loss and its
    gradient with respect to the logits.
    """
    height = len(logits)
    width = len(logits[0])
    total = 0.0
    grad = zeros(height, width, 1)
    for y in range(height):
        for xx in range(width):
            logit = logits[y][xx][0]
            label = float(target[y][xx])
            weight = pos_weight if label else 1.0
            # Stable form: max(z,0) - z*y + log(1 + exp(-|z|))
            total += weight * (max(logit, 0.0) - logit * label + math.log1p(math.exp(-abs(logit))))
            grad[y][xx][0] = weight * (sigmoid(logit) - label) / (height * width)
    return total / (height * width), grad


def dice_loss_with_logits(
    logits: Tensor, target: list[list[int]], eps: float = 1.0
) -> tuple[float, Tensor]:
    """Soft Dice loss: directly optimizes mask overlap, robust to imbalance.

    ``eps`` smooths the ratio and keeps the gradient finite for empty masks.
    """
    height = len(logits)
    width = len(logits[0])
    probabilities = [
        [[sigmoid(value) for value in pixel] for pixel in row] for row in logits
    ]
    intersection = 0.0
    predicted = 0.0
    actual = 0.0
    for y in range(height):
        for x in range(width):
            p = probabilities[y][x][0]
            t = 1.0 if target[y][x] else 0.0
            intersection += p * t
            predicted += p
            actual += t
    denominator = predicted + actual + eps
    dice = (2.0 * intersection + eps) / denominator
    grad = zeros(height, width, 1)
    for y in range(height):
        for x in range(width):
            p = probabilities[y][x][0]
            t = 1.0 if target[y][x] else 0.0
            dloss_dp = -(2.0 * t / denominator - (2.0 * intersection + eps) / (denominator * denominator))
            grad[y][x][0] = dloss_dp * p * (1.0 - p)
    return 1.0 - dice, grad


def save_json(path: Path, payload: dict[str, object]) -> None:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def load_json(path: Path) -> dict[str, object]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))
