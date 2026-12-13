"""Command line interface for the change-detection ML module."""
from __future__ import annotations

import argparse
from pathlib import Path

from .dataset import make_dataset, make_pair, read_pgm, write_mask_pgm, write_pgm
from .imaging import save_preview, write_png
from .metrics import confusion, evaluate
from .nn import save_json
from .siamese_unet import SiameseUNet
from .train import TrainConfig, save_model, train


def _progress(step: int, loss: float, learning_rate: float, every: int) -> None:
    if step == 1 or step % every == 0:
        print(f"  step {step:4d}  loss {loss:.4f}  lr {learning_rate:.4f}")


def _synth(args: argparse.Namespace) -> int:
    out = Path(args.out)
    pairs = make_dataset(args.samples, size=args.size, seed=args.seed)
    manifest = []
    for index, pair in enumerate(pairs):
        stem = f"{index:03d}"
        write_pgm(out / f"{stem}_pre.pgm", pair.pre)
        write_pgm(out / f"{stem}_post.pgm", pair.post)
        write_mask_pgm(out / f"{stem}_label.pgm", pair.label)
        manifest.append(
            {
                "id": stem,
                "kind": pair.kind,
                "changed": list(pair.changed) if pair.changed else None,
            }
        )
    save_json(
        out / "manifest.json",
        {"size": args.size, "seed": args.seed, "pairs": manifest},
    )
    save_preview(out / "preview.png", pairs[0].pre, pairs[0].post, pairs[0].label)
    print(f"Generated {len(pairs)} bitemporal pairs ({args.size}x{args.size}) in {out}")
    print(f"  preview: {out / 'preview.png'}")
    return 0


def _train(args: argparse.Namespace) -> int:
    config = TrainConfig(
        size=args.size,
        base=args.base,
        samples=args.samples,
        steps=args.steps,
        batch=args.batch,
        learning_rate=args.lr,
        seed=args.seed,
        threshold=args.threshold,
        log_every=args.log_every,
    )
    result = train(
        config,
        on_step=lambda step, loss, lr: _progress(step, loss, lr, config.log_every),
    )
    out = Path(args.out)
    save_model(result.model, out)
    save_json(out.with_suffix(".metrics.json"), result.summary())
    summary = result.summary()
    print("Siamese U-Net training")
    print(f"  parameters: {summary['parameters']}")
    print(f"  loss:       {summary['initial_loss']:.4f} -> {summary['final_loss']:.4f}")
    print(f"  val IoU:    {result.validation.iou:.3f}")
    print(f"  val F1:     {result.validation.f1:.3f}")
    print(f"  val P/R:    {result.validation.precision:.3f} / {result.validation.recall:.3f}")
    print(f"  model:      {out}")
    return 0


def _detect(args: argparse.Namespace) -> int:
    model = SiameseUNet.load(Path(args.model))
    pre = read_pgm(Path(args.pre))
    post = read_pgm(Path(args.post))
    probability = model.predict_proba(pre, post)
    mask = [[1 if value >= args.threshold else 0 for value in row] for row in probability]
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_mask_pgm(out / "change_mask.pgm", mask)
    write_png(
        out / "change_mask.png",
        [[(255, 255, 255) if value else (0, 0, 0) for value in row] for row in mask],
    )
    save_preview(out / "preview.png", pre, post, mask)
    payload: dict[str, object] = {
        "threshold": args.threshold,
        "pre": str(args.pre),
        "post": str(args.post),
        "model": str(args.model),
        "changed_pixels": sum(sum(row) for row in mask),
        "total_pixels": len(mask) * len(mask[0]),
    }
    if args.label:
        label = [[1 if value >= 0.5 else 0 for value in row] for row in read_pgm(Path(args.label))]
        metrics = confusion(mask, label)
        payload.update(metrics.as_dict())
        print(f"IoU {metrics.iou:.3f}  F1 {metrics.f1:.3f}  "
              f"precision {metrics.precision:.3f}  recall {metrics.recall:.3f}")
    save_json(out / "metrics.json", payload)
    print(f"Change mask: {out / 'change_mask.png'}  preview: {out / 'preview.png'}")
    return 0


def _demo(args: argparse.Namespace) -> int:
    config = TrainConfig(
        size=args.size,
        base=args.base,
        samples=args.samples,
        steps=args.steps,
        seed=args.seed,
        threshold=args.threshold,
        log_every=args.log_every,
    )
    result = train(
        config,
        on_step=lambda step, loss, lr: _progress(step, loss, lr, config.log_every),
    )
    out = Path(args.out_dir)
    save_model(result.model, out / "model.json")
    # A fresh scene, larger than the training patches: the network is fully
    # convolutional, so this also checks that it generalizes across image size.
    scene = make_pair(args.seed + 1000, size=args.scene_size)
    write_pgm(out / "scene_pre.pgm", scene.pre)
    write_pgm(out / "scene_post.pgm", scene.post)
    write_mask_pgm(out / "scene_label.pgm", scene.label)
    mask = result.model.predict_mask(scene.pre, scene.post, args.threshold)
    metrics = confusion(mask, scene.label)
    write_mask_pgm(out / "change_mask.pgm", mask)
    write_png(
        out / "change_mask.png",
        [[(255, 255, 255) if value else (0, 0, 0) for value in row] for row in mask],
    )
    save_preview(out / "preview.png", scene.pre, scene.post, mask)
    if args.preview:
        save_preview(Path(args.preview), scene.pre, scene.post, mask)
    save_json(
        out / "demo.json",
        {
            "training": result.summary(),
            "scene": {
                "kind": scene.kind,
                "size": args.scene_size,
                "changed": list(scene.changed) if scene.changed else None,
            },
            "scene_metrics": metrics.as_dict(),
        },
    )
    print("Change detection demo")
    print(f"  parameters: {result.model.parameter_count()}")
    print(f"  train loss: {result.history[0]:.4f} -> {result.history[-1]:.4f}")
    print(f"  val IoU:    {result.validation.iou:.3f}")
    print(f"  val F1:     {result.validation.f1:.3f}")
    print(f"  scene IoU:  {metrics.iou:.3f}  ({scene.kind}, {args.scene_size}x{args.scene_size})")
    print(f"  preview:    {out / 'preview.png'}")
    if metrics.iou < args.min_iou:
        print(f"  FAIL: scene IoU {metrics.iou:.3f} < target {args.min_iou:.3f}")
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="urbanscan-ml", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    synth = sub.add_parser("synth", help="generate synthetic bitemporal pairs")
    synth.add_argument("--out", default="build/ml/synth")
    synth.add_argument("--samples", type=int, default=8)
    synth.add_argument("--size", type=int, default=64)
    synth.add_argument("--seed", type=int, default=7)
    synth.set_defaults(func=_synth)

    train_cmd = sub.add_parser("train", help="train the Siamese U-Net on synthetic data")
    train_cmd.add_argument("--out", default="build/ml/model.json")
    train_cmd.add_argument("--size", type=int, default=32)
    train_cmd.add_argument("--base", type=int, default=4)
    train_cmd.add_argument("--samples", type=int, default=32)
    train_cmd.add_argument("--steps", type=int, default=80)
    train_cmd.add_argument("--batch", type=int, default=2)
    train_cmd.add_argument("--lr", type=float, default=0.06)
    train_cmd.add_argument("--threshold", type=float, default=0.5)
    train_cmd.add_argument("--seed", type=int, default=7)
    train_cmd.add_argument("--log-every", type=int, default=10)
    train_cmd.set_defaults(func=_train)

    detect = sub.add_parser("detect", help="detect changes between two PGM images")
    detect.add_argument("--pre", required=True)
    detect.add_argument("--post", required=True)
    detect.add_argument("--model", default="build/ml/model.json")
    detect.add_argument("--label", help="optional ground-truth mask for metrics")
    detect.add_argument("--out-dir", default="build/ml/detect")
    detect.add_argument("--threshold", type=float, default=0.5)
    detect.set_defaults(func=_detect)

    demo = sub.add_parser("demo", help="train and run change detection on a fresh scene")
    demo.add_argument("--out-dir", default="build/ml/demo")
    demo.add_argument("--preview", help="extra preview PNG path")
    demo.add_argument("--size", type=int, default=32)
    demo.add_argument("--base", type=int, default=4)
    demo.add_argument("--samples", type=int, default=32)
    demo.add_argument("--steps", type=int, default=80)
    demo.add_argument("--scene-size", type=int, default=64)
    demo.add_argument("--min-iou", type=float, default=0.6)
    demo.add_argument("--threshold", type=float, default=0.5)
    demo.add_argument("--seed", type=int, default=7)
    demo.add_argument("--log-every", type=int, default=10)
    demo.set_defaults(func=_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
