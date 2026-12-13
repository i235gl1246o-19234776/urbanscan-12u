"""Analysis CLI: generate the calculation report and run acceptance checks."""
from __future__ import annotations

import argparse
from pathlib import Path

from .report import build_reports, checks, fmt, run_report


def _report(args: argparse.Namespace) -> int:
    reports, results = run_report(Path(args.root))
    print("Urbanscan-12U analysis")
    print(f"  GSD:        {fmt(reports['optics']['gsd_m'], 2)} m")
    print(f"  swath:      {fmt(reports['optics']['swath_km'], 1)} km")
    print(f"  link margin:{fmt(reports['link']['margin_db'], 1)} dB")
    print(f"  mass:       {fmt(reports['mass']['total_kg'], 2)} kg")
    print(f"  budget:     {reports['budget']['total_rub']:,} RUB".replace(",", " "))
    print(f"  report:     {Path(args.root) / 'docs' / 'calculations.md'}")
    failed = [name for name, ok, _ in results if not ok]
    if failed:
        print(f"  checks:     {len(failed)} FAIL")
        for name in failed:
            print(f"    - {name}")
        return 1
    print("  checks:     all PASS")
    return 0


def _check(args: argparse.Namespace) -> int:
    reports = build_reports()
    results = checks(reports)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="urbanscan-analysis", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    report = sub.add_parser("report", help="write docs/calculations.md and build/analysis.json")
    report.add_argument("--root", default=".")
    report.set_defaults(func=_report)

    check = sub.add_parser("check", help="run acceptance checks")
    check.set_defaults(func=_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
