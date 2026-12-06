"""Core hashing, baseline and comparison logic for SentinelFIM."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

BASELINE_VERSION = 1
CHUNK_SIZE = 1024 * 1024  # 1 MiB: big files are streamed, never loaded whole
SUPPORTED_ALGOS = ("sha256", "sha512", "sha3_256", "blake2b")
DEFAULT_IGNORE = (".git", "__pycache__", "*.pyc", ".DS_Store")
KIND_ORDER = {"modified": 0, "added": 1, "removed": 2}


class SentinelError(Exception):
    """Raised for any expected, user-facing failure."""


@dataclass
class Change:
    path: str
    kind: str  # "added" | "removed" | "modified"
    old_hash: Optional[str] = None
    new_hash: Optional[str] = None

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "path": self.path,
            "kind": self.kind,
            "old_hash": self.old_hash,
            "new_hash": self.new_hash,
        }


@dataclass
class Diff:
    changes: List[Change] = field(default_factory=list)
    unchanged: int = 0

    @property
    def clean(self) -> bool:
        return not self.changes

    def count(self, kind: str) -> int:
        return sum(1 for c in self.changes if c.kind == kind)


def hash_file(path: os.PathLike, algo: str = "sha256") -> str:
    """Stream a file through the chosen hash and return the hex digest."""
    if algo not in SUPPORTED_ALGOS:
        raise SentinelError(
            f"unsupported algorithm '{algo}' (choose from: {', '.join(SUPPORTED_ALGOS)})"
        )
    digest = hashlib.new(algo)
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ignored(rel: str, patterns: Iterable[str]) -> bool:
    parts = rel.split("/")
    for pattern in patterns:
        if fnmatch.fnmatch(rel, pattern) or any(fnmatch.fnmatch(p, pattern) for p in parts):
            return True
    return False


def scan(
    root: os.PathLike,
    ignore: Iterable[str] = DEFAULT_IGNORE,
    algo: str = "sha256",
    errors: Optional[List[str]] = None,
) -> Dict[str, Dict[str, object]]:
    """Walk *root* and return {relative_posix_path: {"hash": ..., "size": ...}}.

    Symlinks are never followed. Unreadable files are reported through *errors*
    (if given) instead of aborting the whole scan.
    """
    root_path = Path(root)
    if not root_path.is_dir():
        raise SentinelError(f"not a directory: {root}")
    ignore = list(ignore)
    files: Dict[str, Dict[str, object]] = {}

    for dirpath, dirnames, filenames in os.walk(root_path, followlinks=False):
        rel_dir = Path(dirpath).relative_to(root_path).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        dirnames[:] = sorted(
            d
            for d in dirnames
            if not _ignored(f"{rel_dir}/{d}".lstrip("/"), ignore)
            and not os.path.islink(os.path.join(dirpath, d))
        )
        for name in sorted(filenames):
            rel = f"{rel_dir}/{name}".lstrip("/")
            full = os.path.join(dirpath, name)
            if _ignored(rel, ignore) or os.path.islink(full):
                continue
            try:
                size = os.stat(full).st_size
                files[rel] = {"hash": hash_file(full, algo), "size": size}
            except OSError as exc:
                if errors is not None:
                    errors.append(f"{rel}: {exc.strerror or exc}")
    return files


def _digest(files: Dict[str, Dict[str, object]]) -> str:
    payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def build_baseline(
    root: os.PathLike,
    ignore: Iterable[str] = DEFAULT_IGNORE,
    algo: str = "sha256",
    errors: Optional[List[str]] = None,
) -> Dict[str, object]:
    ignore = list(ignore)
    files = scan(root, ignore, algo, errors)
    return {
        "tool": "SentinelFIM",
        "version": BASELINE_VERSION,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": str(Path(root).resolve()),
        "algo": algo,
        "ignore": ignore,
        "file_count": len(files),
        "digest": _digest(files),
        "files": files,
    }


def save_baseline(baseline: Dict[str, object], path: os.PathLike) -> None:
    """Write atomically so a crash never leaves a half-written baseline."""
    target = Path(path)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def load_baseline(path: os.PathLike) -> Dict[str, object]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SentinelError(f"baseline not found: {path} (run 'init' first)") from None
    except (OSError, ValueError) as exc:
        raise SentinelError(f"cannot read baseline {path}: {exc}") from exc

    required = ("version", "algo", "files", "digest", "ignore")
    if not isinstance(data, dict) or any(key not in data for key in required):
        raise SentinelError("baseline file is malformed")
    if data["version"] != BASELINE_VERSION:
        raise SentinelError(f"unsupported baseline version: {data['version']}")
    if _digest(data["files"]) != data["digest"]:
        raise SentinelError(
            "baseline digest mismatch - the baseline was modified or corrupted. "
            "Do not trust it; restore a clean copy or re-run 'init' on a known-good system."
        )
    return data


def compare(old: Dict[str, Dict[str, object]], new: Dict[str, Dict[str, object]]) -> Diff:
    diff = Diff()
    for path in set(old) | set(new):
        before, after = old.get(path), new.get(path)
        if before is None:
            diff.changes.append(Change(path, "added", None, str(after["hash"])))
        elif after is None:
            diff.changes.append(Change(path, "removed", str(before["hash"]), None))
        elif before["hash"] != after["hash"]:
            diff.changes.append(Change(path, "modified", str(before["hash"]), str(after["hash"])))
        else:
            diff.unchanged += 1
    diff.changes.sort(key=lambda c: (KIND_ORDER[c.kind], c.path))
    return diff
