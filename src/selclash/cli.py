"""Command line entry point for selclash."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict

from . import __version__
from .abi import AbiError, Function, functions, load_abi

EXIT_OK = 0
EXIT_COLLISION = 1
EXIT_ERROR = 2


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="selclash",
        description="Find 4-byte selector collisions in Solidity ABIs, including proxy against implementation.",
    )
    parser.add_argument("files", nargs="+", metavar="ABI", help="ABI JSON files: a bare ABI array or a solc/Foundry artifact")
    parser.add_argument("--against", metavar="ABI", help="second ABI to compare against the positional ones")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--fail-on-collision",
        action="store_true",
        help="exit with status 1 when any collision is found, for use in CI",
    )
    parser.add_argument("--version", action="version", version=f"selclash {__version__}")
    return parser.parse_args(argv)


def _collect(paths: list[str]) -> tuple[list[Function], list[dict]]:
    collected: list[Function] = []
    per_file: list[dict] = []
    for path in paths:
        entries = load_abi(path)
        found = functions(entries, source=path)
        collected.extend(found)
        per_file.append(
            {
                "path": path,
                "functions": len(found),
                "distinct_selectors": len({item.selector for item in found}),
            }
        )
    return collected, per_file


def _collisions(found: list[Function]) -> list[dict]:
    by_selector: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for item in found:
        by_selector[item.selector][item.signature].add(item.source)

    report: list[dict] = []
    for sel, signatures in sorted(by_selector.items()):
        if len(signatures) < 2:
            continue
        report.append(
            {
                "selector": sel,
                "signatures": [
                    {"signature": sig, "sources": sorted(sources)} for sig, sources in sorted(signatures.items())
                ],
            }
        )
    return report


def _render_text(per_file: list[dict], collisions: list[dict], total: int, distinct: int) -> str:
    lines = [f"selclash {__version__}", f"{len(per_file)} ABI file(s), {total} functions, {distinct} distinct selectors.", ""]
    for item in per_file:
        lines.append(f"{item['path']}: {item['functions']} functions, {item['distinct_selectors']} distinct selectors")
    lines.append("")

    if not collisions:
        lines.append("No selector collisions.")
        return "\n".join(lines)

    lines.append(f"{len(collisions)} selector collision(s):")
    for collision in collisions:
        lines.append("")
        lines.append(f"  {collision['selector']}")
        for entry in collision["signatures"]:
            sources = ", ".join(entry["sources"])
            lines.append(f"    {entry['signature']}  ({sources})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    paths = list(args.files)
    if args.against:
        paths.append(args.against)

    try:
        found, per_file = _collect(paths)
    except AbiError as exc:
        print(f"selclash: {exc}", file=sys.stderr)
        return EXIT_ERROR

    collisions = _collisions(found)
    distinct = len({item.selector for item in found})

    if args.json:
        print(
            json.dumps(
                {
                    "version": __version__,
                    "files": per_file,
                    "functions": len(found),
                    "distinct_selectors": distinct,
                    "collisions": collisions,
                    "collision_count": len(collisions),
                },
                indent=2,
            )
        )
    else:
        print(_render_text(per_file, collisions, len(found), distinct))

    if collisions and args.fail_on_collision:
        return EXIT_COLLISION
    return EXIT_OK
