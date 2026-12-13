"""Siamese U-Net for building change detection between bitemporal images.

The encoder is a shared-weight "siamese" branch: the same convolutional
weights process the pre-event and post-event patches. Feature maps of the two
branches are compared with an absolute difference, and the decoder fuses the
difference features with encoder skip connections to produce a per-pixel
change probability.

Only the standard library is used, so the model can be trained and evaluated
inside the project test suite. The layout mirrors a PyTorch implementation and
weights are stored as JSON, which keeps the module portable.
"""
from __future__ import annotations

from pathlib import Path

from .nn import (
    Conv,
    Tensor,
    abs_diff,
    abs_diff_backward,
    add,
    bce_with_logits,
    concat_channels,
    dice_loss_with_logits,
    image_to_tensor,
    load_json,
    relu,
    relu_backward,
    save_json,
    sigmoid_tensor,
    split_channels,
    upsample2,
    upsample2_backward,
)

LAYER_NAMES = ("enc1", "enc2", "enc3", "up2", "fuse2", "up1", "fuse1", "head")


class SiameseUNet:
    """Shared-encoder U-Net with difference features and skip fusion."""

    def __init__(self, base: int = 4, seed: int = 0) -> None:
        from random import Random

        if base < 1:
            raise ValueError("base must be a positive channel count")
        rng = Random(seed)
        self.base = base
        self.channels = (base, base * 2, base * 3)
        c1, c2, c3 = self.channels
        self.enc1 = Conv(1, c1, 3, 1, rng)
        self.enc2 = Conv(c1, c2, 3, 2, rng)
        self.enc3 = Conv(c2, c3, 3, 2, rng)
        self.up2 = Conv(c3, c2, 3, 1, rng)
        self.fuse2 = Conv(c2 * 2, c2, 3, 1, rng)
        self.up1 = Conv(c2, c1, 3, 1, rng)
        self.fuse1 = Conv(c1 * 2, c1, 3, 1, rng)
        self.head = Conv(c1, 1, 1, 1, rng)

    # -- parameters -----------------------------------------------------
    def layers(self) -> dict[str, Conv]:
        return {name: getattr(self, name) for name in LAYER_NAMES}

    def parameter_count(self) -> int:
        return sum(layer.parameter_count for layer in self.layers().values())

    def zero_grad(self) -> None:
        for layer in self.layers().values():
            layer.zero_grad()

    def step(
        self, learning_rate: float, beta1: float = 0.9, beta2: float = 0.999
    ) -> None:
        for layer in self.layers().values():
            layer.step(learning_rate, beta1, beta2)

    # -- forward / backward --------------------------------------------
    def _encode(self, image: list[list[float]], prefix: str, cache: dict) -> list[Tensor]:
        z1, c1 = self.enc1.forward(image_to_tensor(image))
        a1 = relu(z1)
        z2, c2 = self.enc2.forward(a1)
        a2 = relu(z2)
        z3, c3 = self.enc3.forward(a2)
        a3 = relu(z3)
        cache[prefix] = [a1, a2, a3]
        cache[prefix + "_c1"] = c1
        cache[prefix + "_c2"] = c2
        cache[prefix + "_c3"] = c3
        return [a1, a2, a3]

    def forward(
        self,
        pre: list[list[float]],
        post: list[list[float]],
        keep_cache: bool = False,
    ) -> Tensor | tuple[Tensor, dict]:
        if len(pre) % 4 != 0 or len(pre[0]) % 4 != 0:
            raise ValueError("input height and width must be multiples of 4")
        if len(pre) != len(post) or len(pre[0]) != len(post[0]):
            raise ValueError("pre and post images must have the same shape")
        cache: dict = {}
        a = self._encode(pre, "a", cache)
        b = self._encode(post, "b", cache)
        c1, c2, c3 = self.channels

        d1 = abs_diff(a[0], b[0])
        d2 = abs_diff(a[1], b[1])
        d3 = abs_diff(a[2], b[2])
        cache["d"] = [d1, d2, d3]

        z, cf = self.up2.forward(upsample2(d3))
        p2 = relu(z)
        cache["up2"] = cf
        cache["p2"] = p2

        z, cf = self.fuse2.forward(concat_channels(p2, d2))
        f2 = relu(z)
        cache["fuse2"] = cf
        cache["f2"] = f2

        z, cf = self.up1.forward(upsample2(f2))
        p1 = relu(z)
        cache["up1"] = cf
        cache["p1"] = p1

        z, cf = self.fuse1.forward(concat_channels(p1, d1))
        f1 = relu(z)
        cache["fuse1"] = cf
        cache["f1"] = f1
        cache["sizes"] = (c1, c2)

        logits, cf = self.head.forward(f1)
        cache["head"] = cf
        if keep_cache:
            return logits, cache
        return logits

    def backward(self, dlogits: Tensor, cache: dict) -> None:
        """Accumulate gradients in the layers.

        Gradients are added to whatever is already stored, so call
        :meth:`zero_grad` once per optimization step before running a batch.
        """
        c1, c2 = cache["sizes"]

        df1 = relu_backward(self.head.backward(dlogits, cache["head"]), cache["f1"])
        dconcat = self.fuse1.backward(df1, cache["fuse1"])
        dp1, dd1 = split_channels(dconcat, [c1, c1])

        du2 = self.up1.backward(relu_backward(dp1, cache["p1"]), cache["up1"])
        df2 = upsample2_backward(du2)
        dconcat = self.fuse2.backward(relu_backward(df2, cache["f2"]), cache["fuse2"])
        dp2, dd2 = split_channels(dconcat, [c2, c2])

        du3 = self.up2.backward(relu_backward(dp2, cache["p2"]), cache["up2"])
        dd3 = upsample2_backward(du3)

        a = cache["a"]
        b = cache["b"]
        da1, db1 = abs_diff_backward(dd1, a[0], b[0])
        da2, db2 = abs_diff_backward(dd2, a[1], b[1])
        da3, db3 = abs_diff_backward(dd3, a[2], b[2])

        self._encode_backward([da1, da2, da3], a, cache, "a")
        self._encode_backward([db1, db2, db3], b, cache, "b")

    def _encode_backward(
        self, grads: list[Tensor], activations: list[Tensor], cache: dict, prefix: str
    ) -> None:
        g2 = add(
            self.enc3.backward(relu_backward(grads[2], activations[2]), cache[prefix + "_c3"]),
            grads[1],
        )
        g1 = add(
            self.enc2.backward(relu_backward(g2, activations[1]), cache[prefix + "_c2"]),
            grads[0],
        )
        # Input gradient is not needed: the image is the start of the graph.
        self.enc1.backward(relu_backward(g1, activations[0]), cache[prefix + "_c1"])

    # -- inference ------------------------------------------------------
    def predict_proba(
        self, pre: list[list[float]], post: list[list[float]]
    ) -> list[list[float]]:
        logits = self.forward(pre, post)  # type: ignore[arg-type]
        return [[pixel[0] for pixel in row] for row in sigmoid_tensor(logits)]  # type: ignore[arg-type]

    def predict_mask(
        self, pre: list[list[float]], post: list[list[float]], threshold: float = 0.5
    ) -> list[list[int]]:
        return [
            [1 if value >= threshold else 0 for value in row]
            for row in self.predict_proba(pre, post)
        ]

    def loss_and_gradients(
        self,
        pre: list[list[float]],
        post: list[list[float]],
        label: list[list[int]],
        scale: float = 1.0,
        pos_weight: float = 1.0,
        dice_weight: float = 0.5,
    ) -> float:
        logits, cache = self.forward(pre, post, keep_cache=True)  # type: ignore[misc]
        loss, dlogits = bce_with_logits(logits, label, pos_weight)  # type: ignore[arg-type]
        if dice_weight:
            dice, dice_grad = dice_loss_with_logits(logits, label)  # type: ignore[arg-type]
            loss += dice_weight * dice
            dlogits = add(dlogits, dice_grad)
        if scale != 1.0:
            dlogits = [
                [[value * scale for value in pixel] for pixel in row] for row in dlogits
            ]
        self.backward(dlogits, cache)
        return loss

    # -- persistence ----------------------------------------------------
    def to_state(self) -> dict[str, object]:
        return {
            "format": "urbanscan-siamese-unet",
            "version": 1,
            "config": {"base": self.base},
            "layers": {name: layer.state() for name, layer in self.layers().items()},
        }

    @classmethod
    def from_state(cls, state: dict[str, object]) -> "SiameseUNet":
        if state.get("format") != "urbanscan-siamese-unet":
            raise ValueError("not a Siamese U-Net state file")
        config = state["config"]  # type: ignore[index]
        model = cls(base=int(config["base"]))  # type: ignore[index]
        layers = state["layers"]  # type: ignore[index]
        for name, layer in model.layers().items():
            layer.load_state(layers[name])  # type: ignore[index]
        return model

    def save(self, path: Path) -> None:
        save_json(path, self.to_state())

    @classmethod
    def load(cls, path: Path) -> "SiameseUNet":
        return cls.from_state(load_json(path))
