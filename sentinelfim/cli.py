"""Command line interface: init / check / show."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .core import (
    DEFAULT_IGNORE,
    SUPPORTED_ALGOS,
    SentinelError,
    build_baseline,
    compare,
    load_baseline,
    save_baseline,
    scan,
)
from .report import to_html, to_json

DEFAULT_BASELINE = ".sentinel-baseline.json"
EXIT_OK, EXIT_CHANGES, EXIT_ERROR = 0, 1, 2


class Style:
    """Tiny ANSI helper that degrades to plain text."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def __call__(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text


def _color_enabled(no_color_flag: bool) -> bool:
    return not no_color_flag and "NO_COLOR" not in os.environ and sys.stdout.isatty()


def _rel_inside(root: str, path: str) -> Optional[str]:
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return None


def _title(st: Style, text: str) -> None:
    print(st(f"SentinelFIM v{__version__}", "1;38;5;220") + st("  ::  ", "2") + text)


def _warn_unreadable(errors: List[str]) -> None:
    for item in errors:
        print(f"warning: skipped unreadable file {item}", file=sys.stderr)


def cmd_init(args: argparse.Namespace) -> int:
    st = Style(_color_enabled(args.no_color))
    baseline_path = Path(args.baseline)
    if baseline_path.exists() and not args.force:
        raise SentinelError(f"{baseline_path} already exists (use --force to overwrite)")

    ignore = list(DEFAULT_IGNORE) + (args.ignore or [])
    inside = _rel_inside(args.target, args.baseline)
    if inside:
        ignore.append(inside)

    errors: List[str] = []
    _title(st, f"building baseline for {args.target}")
    baseline = build_baseline(args.target, ignore, args.algo, errors)
    _warn_unreadable(errors)
    save_baseline(baseline, baseline_path)

    print(f"  hashed   {baseline['file_count']} files ({args.algo})")
    print(f"  digest   {str(baseline['digest'])[:32]}...")
    print(f"  saved    {baseline_path}")
    print(st("Result: BASELINE CREATED", "1;38;5;220"))
    return EXIT_OK


def cmd_check(args: argparse.Namespace) -> int:
    st = Style(_color_enabled(args.no_color))
    baseline = load_baseline(args.baseline)
    ignore = list(baseline["ignore"])  # type: ignore[arg-type]
    for extra in (args.baseline, args.report):
        inside = _rel_inside(args.target, extra) if extra else None
        if inside:
            ignore.append(inside)

    _title(st, f"verifying {args.target}")
    print(
        f"baseline: {args.baseline} (algo {baseline['algo']}, "
        f"{baseline['file_count']} files, created {baseline['created']})"
    )
    errors: List[str] = []
    current = scan(args.target, ignore, str(baseline["algo"]), errors)
    _warn_unreadable(errors)
    diff = compare(baseline["files"], current)  # type: ignore[arg-type]
    print()

    marks = {
        "modified": ("~ MODIFIED", "1;38;5;214"),
        "added": ("+ ADDED   ", "1;32"),
        "removed": ("- REMOVED ", "1;31"),
    }
    for change in diff.changes:
        label, code = marks[change.kind]
        print(f"  {st(label, code)}  {change.path}")
    if diff.changes:
        print()
    print(
        f"Summary: {diff.count('modified')} modified, {diff.count('added')} added, "
        f"{diff.count('removed')} removed, {diff.unchanged} unchanged"
    )

    if args.report:
        meta = {"target": str(args.target), "baseline": str(args.baseline)}
        suffix = Path(args.report).suffix.lower()
        if suffix == ".html":
            content = to_html(diff, meta)
        elif suffix == ".json":
            content = to_json(diff, meta)
        else:
            raise SentinelError("--report must end in .html or .json")
        Path(args.report).write_text(content, encoding="utf-8")
        print(f"Report:  {args.report}")

    if diff.clean:
        print(st("Result: OK - no changes detected", "1;38;5;220"))
        return EXIT_OK
    print(st("Result: INTEGRITY VIOLATION", "1;38;5;208"))
    return EXIT_CHANGES


def cmd_show(args: argparse.Namespace) -> int:
    st = Style(_color_enabled(args.no_color))
    baseline = load_baseline(args.baseline)
    _title(st, f"baseline {args.baseline}")
    for key in ("created", "root", "algo", "file_count", "digest"):
        print(f"  {key:<11}{baseline[key]}")
    if args.files:
        print()
        for path, info in sorted(baseline["files"].items()):  # type: ignore[union-attr]
            print(f"  {str(info['hash'])[:16]}  {info['size']:>9}  {path}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sentinelfim",
        description="File integrity monitor: baseline a directory, then detect any change.",
        epilog="Only monitor systems you own or are authorized to administer.",
    )
    parser.add_argument("--version", action="version", version=f"SentinelFIM {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("-b", "--baseline", default=DEFAULT_BASELINE, help="baseline file path")
        p.add_argument("--no-color", action="store_true", help="disable colored output")

    p_init = sub.add_parser("init", help="create a baseline of a directory")
    p_init.add_argument("target", help="directory to protect")
    p_init.add_argument("-i", "--ignore", action="append", metavar="PATTERN", help="glob to ignore (repeatable)")
    p_init.add_argument("--algo", default="sha256", choices=SUPPORTED_ALGOS, help="hash algorithm")
    p_init.add_argument("--force", action="store_true", help="overwrite an existing baseline")
    common(p_init)
    p_init.set_defaults(func=cmd_init)

    p_check = sub.add_parser("check", help="compare a directory against its baseline")
    p_check.add_argument("target", help="directory to verify")
    p_check.add_argument("-r", "--report", metavar="FILE", help="write a .html or .json report")
    common(p_check)
    p_check.set_defaults(func=cmd_check)

    p_show = sub.add_parser("show", help="print baseline metadata")
    p_show.add_argument("--files", action="store_true", help="also list every tracked file")
    common(p_show)
    p_show.set_defaults(func=cmd_show)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except SentinelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return EXIT_ERROR
