"""Reject colliding experiment outputs before any artifact is written.

Paths may alias through relative spelling, symbolic links or existing hard
links. This preflight protects experiment inputs; it is not a multi-file
atomic publication guarantee or protection against concurrent path changes.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Mapping


def validate_artifact_paths(outputs: Mapping[str, Path | None],
                            inputs: Iterable[Path] = ()) -> None:
    """Require distinct file outputs that do not replace any known input."""
    destinations = [(name, Path(path)) for name, path in outputs.items() if path is not None]
    protected = [Path(path) for path in inputs]

    def aliases(first: Path, second: Path) -> bool:
        if first.resolve() == second.resolve():
            return True
        try:
            return os.path.samefile(first, second)
        except FileNotFoundError:
            return False

    for index, (name, path) in enumerate(destinations):
        if path.is_dir():
            raise ValueError(f"{name} output must be a file, not a directory: {path}")
        # An output that becomes a directory for another output cannot form
        # a valid artifact set, even when neither currently exists.
        for other_name, other in destinations[:index]:
            if aliases(path, other):
                raise ValueError(f"{name} and {other_name} outputs must use distinct files")
            if path.resolve() in other.resolve().parents or other.resolve() in path.resolve().parents:
                raise ValueError(f"{name} and {other_name} outputs cannot contain one another")
        for source in protected:
            if aliases(path, source):
                raise ValueError(f"{name} output would overwrite an experiment input: {source}")
