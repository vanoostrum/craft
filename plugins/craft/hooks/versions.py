# Copyright (C) 2026 Theo van Oostrum
"""The craft release version: one type for the hooks and the release scripts.

The release scripts and `release_tag.py` import it from here, because the
shipped plugin cannot import from `.claude/` or `.github/`.
"""

from typing import NamedTuple, Self, override


class Version(NamedTuple):
    """A release version `X.Y.Z`. Versions order as their numbers do."""

    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> Self | None:
        """Return `text` as a version, or None when it is not `X.Y.Z`."""
        parts = text.split(".")
        if len(parts) != len(cls._fields) or not all(
            part.isascii() and part.isdigit() for part in parts
        ):
            return None
        return cls(*(int(part) for part in parts))

    @classmethod
    def from_tag(cls, text: str) -> Self | None:
        """Return the version of the tag `vX.Y.Z`, or None for any other text."""
        return cls.parse(text[1:]) if text.startswith("v") else None

    @override
    def __str__(self) -> str:
        """Return the version as `X.Y.Z`."""
        return f"{self.major}.{self.minor}.{self.patch}"

    @property
    def tag(self) -> str:
        """Return the release tag `vX.Y.Z`."""
        return f"v{self}"
