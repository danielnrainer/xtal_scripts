"""
shelxl_start_model_batch.py

Batch-apply a solved SHELXL model (.res/.ins) to many target .ins files.

Typical use case:
- You solved/refined one dataset to a good model.
- You have other data collections processed in CrysAlisPRO, each with its own .ins/.hkl.
- You want to reuse the solved model as starting coordinates for each collection.

What this script does:
- Reads a reference SHELXL file (usually a refined .res).
- Extracts the block after the final UNIT line up to HKLF/END.
- For each target .ins, keeps its own content through UNIT and keeps its own HKLF/END tail.
- Replaces the target middle section with the reference model block.

This preserves dataset-specific CELL/ZERR/etc and reflection linkage while injecting
the solved model and refinement block.

Example:
    python shelxl_start_model_batch.py ref_model.res ./processed_data --pattern "*.ins"

Dry run:
    python shelxl_start_model_batch.py ref_model.res ./processed_data --dry-run

Write to sibling files instead of in-place overwrite:
    python shelxl_start_model_batch.py ref_model.res ./processed_data --suffix "_start"
"""

from __future__ import annotations

import argparse
import fnmatch
import glob
import shutil
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple


def _read_lines(path: Path) -> List[str]:
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        return fh.readlines()


def _write_lines(path: Path, lines: Sequence[str]) -> None:
    text = "".join(lines)
    if text and not text.endswith("\n"):
        text += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _first_token_upper(line: str) -> str:
    stripped = line.strip()
    if not stripped:
        return ""
    return stripped.split()[0].upper()


def _find_last_unit_index(lines: Sequence[str]) -> int:
    idx = -1
    for i, line in enumerate(lines):
        if _first_token_upper(line) == "UNIT":
            idx = i
    return idx


def _find_first_hklf_or_end_index(lines: Sequence[str], start_idx: int) -> int:
    for i in range(start_idx, len(lines)):
        token = _first_token_upper(lines[i])
        if token in {"HKLF", "END"}:
            return i
    return -1


def extract_reference_model_block(reference_lines: Sequence[str]) -> List[str]:
    unit_idx = _find_last_unit_index(reference_lines)
    if unit_idx < 0:
        raise ValueError("Reference file has no UNIT line.")

    end_idx = _find_first_hklf_or_end_index(reference_lines, unit_idx + 1)
    if end_idx < 0:
        raise ValueError("Reference file has no HKLF/END line after UNIT.")

    block = list(reference_lines[unit_idx + 1 : end_idx])
    if not block:
        raise ValueError("Reference model block is empty (nothing between UNIT and HKLF/END).")
    return block


def split_target_ins(target_lines: Sequence[str]) -> Tuple[List[str], List[str]]:
    unit_idx = _find_last_unit_index(target_lines)
    if unit_idx < 0:
        raise ValueError("Target file has no UNIT line.")

    hklf_idx = _find_first_hklf_or_end_index(target_lines, unit_idx + 1)
    if hklf_idx < 0:
        raise ValueError("Target file has no HKLF/END line after UNIT.")

    header = list(target_lines[: unit_idx + 1])
    tail = list(target_lines[hklf_idx:])
    return header, tail


def merge_ins_lines(header: Sequence[str], model_block: Sequence[str], tail: Sequence[str]) -> List[str]:
    merged: List[str] = []
    merged.extend(header)

    # Keep spacing readable between UNIT header and injected model block.
    if merged and merged[-1].strip() != "":
        merged.append("\n")

    merged.extend(model_block)

    if merged and merged[-1].strip() != "":
        merged.append("\n")

    merged.extend(tail)
    return merged


def resolve_target_files(
    raw_targets: Iterable[str],
    pattern: str,
    reference_path: Path,
    excludes: Sequence[str],
) -> List[Path]:
    found: set[Path] = set()

    for raw in raw_targets:
        p = Path(raw)
        has_wildcard = any(ch in raw for ch in "*?[]")

        if has_wildcard:
            for match in glob.glob(raw, recursive=True):
                mp = Path(match)
                if mp.is_file() and mp.suffix.lower() == ".ins":
                    found.add(mp.resolve())
            continue

        if p.is_dir():
            for match in p.rglob(pattern):
                if match.is_file() and match.suffix.lower() == ".ins":
                    found.add(match.resolve())
        elif p.is_file() and p.suffix.lower() == ".ins":
            found.add(p.resolve())

    result = []
    ref_resolved = reference_path.resolve()
    for fp in sorted(found):
        if fp == ref_resolved:
            continue

        relish = str(fp).replace("\\", "/")
        base = fp.name
        if any(fnmatch.fnmatch(base, ex) or fnmatch.fnmatch(relish, ex) for ex in excludes):
            continue
        result.append(fp)

    return result


def destination_for(target: Path, suffix: str | None) -> Path:
    if not suffix:
        return target
    return target.with_name(f"{target.stem}{suffix}{target.suffix}")


def process_targets(
    reference_file: Path,
    target_files: Sequence[Path],
    suffix: str | None,
    backup_ext: str,
    dry_run: bool,
) -> Tuple[int, int]:
    reference_lines = _read_lines(reference_file)
    model_block = extract_reference_model_block(reference_lines)

    ok = 0
    failed = 0

    print(f"Reference: {reference_file}")
    print(f"Targets: {len(target_files)}")
    print("-" * 72)

    for target in target_files:
        try:
            target_lines = _read_lines(target)
            header, tail = split_target_ins(target_lines)
            merged = merge_ins_lines(header, model_block, tail)
            dest = destination_for(target, suffix)

            if dry_run:
                print(f"[DRY] Would write: {dest}")
            else:
                if dest == target:
                    backup = target.with_name(target.name + backup_ext)
                    shutil.copy2(target, backup)
                _write_lines(dest, merged)
                print(f"[OK ] Wrote: {dest}")
            ok += 1
        except Exception as exc:
            print(f"[ERR] {target}: {exc}")
            failed += 1

    print("-" * 72)
    print(f"Completed. Success: {ok}, Failed: {failed}")
    return ok, failed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Batch-insert a solved SHELXL model into multiple target .ins files while "
            "keeping each target's own header (through UNIT) and HKLF/END tail."
        )
    )
    parser.add_argument(
        "reference",
        help="Reference .res/.ins file containing the solved model",
    )
    parser.add_argument(
        "targets",
        nargs="+",
        help="Target .ins files, directories, or globs (recursive dirs supported)",
    )
    parser.add_argument(
        "--pattern",
        default="*.ins",
        help="Filename pattern for .ins discovery inside directories (default: *.ins)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Exclude by basename or path glob; can be repeated",
    )
    parser.add_argument(
        "--suffix",
        default=None,
        help=(
            "Write output to sibling file with suffix (example: --suffix _start). "
            "If omitted, modifies target .ins in-place."
        ),
    )
    parser.add_argument(
        "--backup-ext",
        default=".bak",
        help="Backup extension used for in-place writes (default: .bak)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview files that would be written without changing anything",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    reference = Path(args.reference)
    if not reference.is_file():
        print(f"Error: reference file not found: {reference}")
        return 2

    targets = resolve_target_files(
        raw_targets=args.targets,
        pattern=args.pattern,
        reference_path=reference,
        excludes=args.exclude,
    )
    if not targets:
        print("No target .ins files found.")
        return 1

    _, failed = process_targets(
        reference_file=reference,
        target_files=targets,
        suffix=args.suffix,
        backup_ext=args.backup_ext,
        dry_run=args.dry_run,
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
