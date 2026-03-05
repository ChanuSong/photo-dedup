"""Data classes for photo deduplication."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class FileInfo:
    """Represents a file in OneDrive."""

    id: str
    name: str
    path: str  # full path including parent folder
    size: int
    created: datetime
    sha256: str | None = None
    phash: str | None = None

    @property
    def extension(self) -> str:
        return "." + self.name.rsplit(".", 1)[-1].lower() if "." in self.name else ""


@dataclass
class DuplicateGroup:
    """A group of duplicate files."""

    keep: FileInfo
    duplicates: list[FileInfo] = field(default_factory=list)
    match_type: str = "exact"  # "exact" or "similar"

    @property
    def total_files(self) -> int:
        return 1 + len(self.duplicates)

    @property
    def wasted_bytes(self) -> int:
        return sum(f.size for f in self.duplicates)


@dataclass
class ScanError:
    """An error that occurred during scanning."""

    file_path: str
    phase: str  # "sha256" or "phash"
    message: str


@dataclass
class ScanResult:
    """Result of a dedup scan."""

    total_files_scanned: int = 0
    exact_groups: list[DuplicateGroup] = field(default_factory=list)
    similar_groups: list[DuplicateGroup] = field(default_factory=list)
    errors: list[ScanError] = field(default_factory=list)

    @property
    def all_groups(self) -> list[DuplicateGroup]:
        return self.exact_groups + self.similar_groups

    @property
    def total_duplicates(self) -> int:
        return sum(g.total_files - 1 for g in self.all_groups)

    @property
    def total_wasted_bytes(self) -> int:
        return sum(g.wasted_bytes for g in self.all_groups)
