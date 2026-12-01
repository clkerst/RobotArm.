"""Freeze and verify a distributable snapshot of the repository."""

import argparse
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path

from ci_support import audit_hashes, project_path, sha256
from run_ci import BASELINE, CONFIG

MANIFEST = "MANIFEST.sha256"
OMIT_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "dist"}


def inventory(root):
    files = []
    for directory, dirs, names in os.walk(root):
        dirs[:] = sorted(set(dirs) - OMIT_DIRS)
        for name in [*dirs, *names]:
            if (Path(directory) / name).is_symlink():
                raise ValueError(f"Review symlink before packaging: {name}")
        for name in sorted(names):
            path = Path(directory) / name
            if path.suffix not in (".pyc", ".pyo"):
                files.append(path.relative_to(root).as_posix())
    return sorted(files)


def static_files(paths):
    return [name for name in paths if name != MANIFEST and name.split("/")[0] not in ("logs", "results")]


def verify(root):
    expected = {}
    for line in (root / MANIFEST).read_text().splitlines():
        digest, name = line.split("  ", 1)
        if name in expected:
            raise ValueError(f"Duplicate manifest entry: {name}")
        expected[name] = digest
    issues = audit_hashes(root, expected)
    actual = set(static_files(inventory(root)))
    issues.extend(f"Unlisted static file: {name}" for name in sorted(actual - set(expected)))
    if issues:
        raise ValueError("\n".join(issues))


def package(root, output=None, *, manifest_only=False):
    if (root / BASELINE).read_text().split()[0] != sha256(root / CONFIG):
        raise ValueError("Verification plan differs from its baseline")
    if output and output.is_relative_to(root):
        raise ValueError("Choose an archive path outside the source directory")
    paths = static_files(inventory(root))
    hashes = {p: sha256(root / p) for p in paths}
    manifest = "".join(f"{digest}  {p}\n" for p, digest in hashes.items())
    (root / MANIFEST).write_text(manifest)
    verify(root)
    if manifest_only:
        return
    output = output or root.with_suffix(".zip")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        tmp = Path(work) / "package.zip"
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in inventory(root):
                archive.write(project_path(root, name), f"{root.name}/{name}")
        with zipfile.ZipFile(tmp) as archive:
            if archive.testzip() is not None:
                raise ValueError("Archive CRC verification failed")
            for name in paths:
                with archive.open(f"{root.name}/{name}") as member:
                    if hashlib.file_digest(member, "sha256").hexdigest() != hashes[name]:
                        raise ValueError(f"Static file changed during packaging: {name}")
        os.replace(tmp, output)
    print(json.dumps({"archive": str(output), "sha256": sha256(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", action="store_true")
    action.add_argument("--verify", action="store_true")
    parser.add_argument("--manifest-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            verify(args.root.resolve())
            print("Static manifest verified.")
        else:
            package(args.root.resolve(), args.output.resolve() if args.output else None,
                    manifest_only=args.manifest_only)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
