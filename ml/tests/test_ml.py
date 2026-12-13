import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from urbanscan_ml import cli
from urbanscan_ml.dataset import (
    make_dataset,
    make_pair,
    read_pgm,
    split_dataset,
    write_mask_pgm,
    write_pgm,
)
from urbanscan_ml.imaging import preview_rows, write_png
from urbanscan_ml.metrics import Metrics, confusion, iou
from urbanscan_ml.nn import Conv, bce_with_logits, dice_loss_with_logits, sigmoid
from urbanscan_ml.siamese_unet import SiameseUNet
from urbanscan_ml.train import TrainConfig, small_config, train


class DatasetTests(unittest.TestCase):
    def test_pair_shapes_and_labels(self):
        pair = make_pair(3, size=32)
        self.assertEqual(len(pair.pre), 32)
        self.assertEqual(len(pair.pre[0]), 32)
        self.assertEqual(len(pair.post), 32)
        self.assertEqual(len(pair.label), 32)
        for y in range(32):
            for x in range(32):
                self.assertIsInstance(pair.label[y][x], int)
        changed = sum(sum(row) for row in pair.label)
        if pair.kind == "none":
            self.assertEqual(changed, 0)
            self.assertIsNone(pair.changed)
        else:
            self.assertGreater(changed, 0)
            self.assertIn(pair.kind, ("new", "demolished"))

    def test_generator_is_deterministic(self):
        first = make_pair(17, size=32)
        second = make_pair(17, size=32)
        self.assertEqual(first.pre, second.pre)
        self.assertEqual(first.post, second.post)
        self.assertEqual(first.label, second.label)
        self.assertEqual(first.kind, second.kind)

    def test_new_building_is_brighter_inside_footprint(self):
        pair = make_pair(1, size=32)
        if pair.kind != "new" or pair.changed is None:
            self.skipTest("seed does not produce a new building")
        x0, y0, x1, y1 = pair.changed
        before = sum(pair.pre[y][x] for y in range(y0, y1) for x in range(x0, x1))
        after = sum(pair.post[y][x] for y in range(y0, y1) for x in range(x0, x1))
        self.assertGreater(after, before)

    def test_split_keeps_all_pairs(self):
        pairs = make_dataset(8, size=16, seed=2)
        train_pairs, validation_pairs = split_dataset(pairs)
        self.assertEqual(len(train_pairs) + len(validation_pairs), len(pairs))
        self.assertGreaterEqual(len(validation_pairs), 1)


class LossTests(unittest.TestCase):
    def test_bce_matches_manual_value(self):
        logits = [[[0.0]]]
        loss, grad = bce_with_logits(logits, [[1]])
        self.assertAlmostEqual(loss, 0.693147, places=5)
        self.assertAlmostEqual(grad[0][0][0], -0.5, places=6)

    def test_pos_weight_scales_positive_gradient(self):
        _, plain = bce_with_logits([[[0.0]]], [[1]])
        _, weighted = bce_with_logits([[[0.0]]], [[1]], pos_weight=4.0)
        self.assertAlmostEqual(weighted[0][0][0], plain[0][0][0] * 4.0, places=9)

    def test_dice_is_low_for_perfect_mask(self):
        logits = [[[8.0], [-8.0]], [[-8.0], [8.0]]]
        loss, _ = dice_loss_with_logits(logits, [[1, 0], [0, 1]], eps=1e-3)
        self.assertLess(loss, 0.05)
        logits = [[[-8.0], [8.0]], [[8.0], [-8.0]]]
        loss, _ = dice_loss_with_logits(logits, [[1, 0], [0, 1]], eps=1e-3)
        self.assertGreater(loss, 0.9)


class ModelTests(unittest.TestCase):
    def test_forward_shape_and_parameter_count(self):
        model = SiameseUNet(base=2, seed=1)
        pair = make_pair(0, size=16)
        logits = model.forward(pair.pre, pair.post)
        self.assertEqual(len(logits), 16)
        self.assertEqual(len(logits[0]), 16)
        self.assertEqual(len(logits[0][0]), 1)
        total = sum(layer.parameter_count for layer in model.layers().values())
        self.assertEqual(model.parameter_count(), total)
        # The siamese encoder is stored once, so it is optimised once.
        self.assertEqual(len(model.layers()), 8)

    def test_rejects_bad_input_size(self):
        model = SiameseUNet(base=1)
        image = [[0.5] * 10 for _ in range(10)]
        with self.assertRaises(ValueError):
            model.forward(image, image)

    def test_identical_images_produce_zero_difference_features(self):
        model = SiameseUNet(base=2, seed=2)
        pair = make_pair(4, size=16)
        _, cache = model.forward(pair.pre, pair.pre, keep_cache=True)
        for feature in cache["d"]:
            for row in feature:
                for pixel in row:
                    for value in pixel:
                        self.assertEqual(value, 0.0)

    def test_backward_matches_finite_differences(self):
        model = SiameseUNet(base=1, seed=3)
        pair = make_pair(2, size=8)
        target = pair.label
        logits, cache = model.forward(pair.pre, pair.post, keep_cache=True)
        _, dlogits = bce_with_logits(logits, target)
        model.zero_grad()
        model.backward(dlogits, cache)

        def loss() -> float:
            value, _ = bce_with_logits(model.forward(pair.pre, pair.post), target)
            return value

        eps = 1e-5
        for name in ("enc2", "fuse1", "head"):
            layer = getattr(model, name)
            original = layer.weight[0][0][0][0]
            layer.weight[0][0][0][0] = original + eps
            up = loss()
            layer.weight[0][0][0][0] = original - eps
            down = loss()
            layer.weight[0][0][0][0] = original
            numeric = (up - down) / (2 * eps)
            self.assertAlmostEqual(
                layer.grad_weight[0][0][0][0], numeric, places=6, msg=name
            )

    def test_save_load_roundtrip(self):
        model = SiameseUNet(base=2, seed=4)
        pair = make_pair(6, size=16)
        reference = model.predict_proba(pair.pre, pair.post)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.json"
            model.save(path)
            restored = SiameseUNet.load(path)
        result = restored.predict_proba(pair.pre, pair.post)
        for y in range(len(reference)):
            for x in range(len(reference[0])):
                self.assertAlmostEqual(reference[y][x], result[y][x], places=12)


class MetricsTests(unittest.TestCase):
    def test_perfect_prediction(self):
        mask = [[0, 1], [1, 0]]
        metrics = confusion(mask, mask)
        self.assertEqual(metrics.iou, 1.0)
        self.assertEqual(metrics.f1, 1.0)
        self.assertEqual(metrics.pixel_accuracy, 1.0)

    def test_known_confusion(self):
        prediction = [[1, 1, 0, 0]]
        label = [[1, 0, 1, 0]]
        metrics = confusion(prediction, label)
        self.assertEqual((metrics.tp, metrics.fp, metrics.fn, metrics.tn), (1, 1, 1, 1))
        self.assertAlmostEqual(metrics.precision, 0.5)
        self.assertAlmostEqual(metrics.recall, 0.5)
        self.assertAlmostEqual(metrics.iou, 1.0 / 3.0)
        self.assertAlmostEqual(metrics.f1, 0.5)
        self.assertAlmostEqual(metrics.pixel_accuracy, 0.5)

    def test_empty_prediction_and_label(self):
        metrics = Metrics()
        self.assertEqual(metrics.iou, 1.0)
        self.assertEqual(metrics.precision, 1.0)
        self.assertEqual(metrics.recall, 1.0)
        self.assertEqual(iou([[0, 0]], [[0, 0]]), 1.0)


class TrainingTests(unittest.TestCase):
    def test_training_reduces_loss(self):
        result = train(small_config())
        self.assertGreater(len(result.history), 1)
        self.assertLess(result.history[-1], result.history[0])
        self.assertGreaterEqual(result.validation.total, 1)

    def test_config_block_is_consistent(self):
        config = TrainConfig(size=24)
        self.assertEqual(config.size % config.block, 0)


class IoTests(unittest.TestCase):
    def test_pgm_roundtrip(self):
        pair = make_pair(8, size=16)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "image.pgm"
            write_pgm(path, pair.post)
            restored = read_pgm(path)
            mask_path = Path(tmp) / "mask.pgm"
            write_mask_pgm(mask_path, pair.label)
            for y in range(16):
                for x in range(16):
                    # PGM stores 8 bits per pixel.
                    self.assertLessEqual(abs(restored[y][x] - pair.post[y][x]), 1.0 / 255.0)
            self.assertTrue(mask_path.exists())

    def test_read_pgm_handles_crlf_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crlf.pgm"
            path.write_bytes(b"P5\r\n2 1\r\n255\r\n" + bytes([10, 7]))
            image = read_pgm(path)
        self.assertEqual(len(image), 1)
        self.assertEqual(len(image[0]), 2)
        self.assertAlmostEqual(image[0][0], 10.0 / 255.0, places=6)
        self.assertAlmostEqual(image[0][1], 7.0 / 255.0, places=6)

    def test_png_writer_produces_valid_signature(self):
        pair = make_pair(9, size=16)
        mask = [[0] * 16 for _ in range(16)]
        rows = preview_rows(pair.pre, pair.post, mask, factor=2)
        self.assertEqual(len(rows), 32)
        self.assertEqual(len(rows[0]), (16 * 3 + 2 * 2) * 2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.png"
            write_png(path, rows)
            data = path.read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(data.endswith(b"IEND\xaeB`\x82"))

    def test_synth_cli_writes_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                code = cli.main(["synth", "--out", tmp, "--samples", "2", "--size", "16"])
            self.assertEqual(code, 0)
            manifest = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["pairs"]), 2)
            self.assertTrue((Path(tmp) / "000_pre.pgm").exists())
            self.assertTrue((Path(tmp) / "000_label.pgm").exists())
            self.assertTrue((Path(tmp) / "preview.png").exists())

    def test_detect_cli_writes_mask_and_metrics(self):
        pair = make_pair(10, size=16)
        model = SiameseUNet(base=2, seed=1)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_pgm(tmp / "pre.pgm", pair.pre)
            write_pgm(tmp / "post.pgm", pair.post)
            write_mask_pgm(tmp / "label.pgm", pair.label)
            model.save(tmp / "model.json")
            with contextlib.redirect_stdout(io.StringIO()):
                code = cli.main(
                    [
                        "detect",
                        "--pre", str(tmp / "pre.pgm"),
                        "--post", str(tmp / "post.pgm"),
                        "--label", str(tmp / "label.pgm"),
                        "--model", str(tmp / "model.json"),
                        "--out-dir", str(tmp / "out"),
                    ]
                )
            self.assertEqual(code, 0)
            self.assertTrue((tmp / "out" / "change_mask.png").exists())
            payload = json.loads((tmp / "out" / "metrics.json").read_text(encoding="utf-8"))
            self.assertIn("iou", payload)
            self.assertIn("threshold", payload)


if __name__ == "__main__":
    unittest.main()
