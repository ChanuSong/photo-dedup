"""Core deduplication engine — 2-phase pipeline."""

from __future__ import annotations

import logging
from collections import defaultdict

from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from .graph_client import GraphClient
from .hasher import compute_phash, compute_sha256, are_visually_similar
from .models import DuplicateGroup, FileInfo, ScanError, ScanResult

logger = logging.getLogger(__name__)


class UnionFind:
    """Simple union-find for grouping similar files."""

    def __init__(self) -> None:
        self._parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        if x not in self._parent:
            self._parent[x] = x
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]
            x = self._parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self._parent[ra] = rb


def _pick_keeper(files: list[FileInfo]) -> tuple[FileInfo, list[FileInfo]]:
    """Keep the oldest file; return (keeper, duplicates)."""
    sorted_files = sorted(files, key=lambda f: f.created)
    return sorted_files[0], sorted_files[1:]


def run_scan(
    client: GraphClient,
    files: list[FileInfo],
    *,
    exact_only: bool = False,
    phash_threshold: int = 10,
) -> ScanResult:
    """Run the 2-phase dedup scan.

    Phase 1: Exact duplicates (size pre-group → SHA-256).
    Phase 2: Visual similarity (pHash + union-find).
    """
    result = ScanResult(total_files_scanned=len(files))

    # --- Phase 1: Exact duplicates ---
    # Pre-group by size
    size_groups: dict[int, list[FileInfo]] = defaultdict(list)
    for f in files:
        size_groups[f.size].append(f)

    candidates = {gid: group for gid, group in size_groups.items() if len(group) > 1}
    files_to_hash = [f for group in candidates.values() for f in group]

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
    ) as progress:
        task = progress.add_task("Phase 1: Computing SHA-256…", total=len(files_to_hash))
        for f in files_to_hash:
            try:
                data = client.download_content(f.id)
                f.sha256 = compute_sha256(data)
            except Exception as exc:
                result.errors.append(ScanError(file_path=f.path, phase="sha256", message=str(exc)))
                logger.warning("SHA-256 error for %s: %s", f.path, exc)
            progress.advance(task)

    # Group by SHA-256
    sha_groups: dict[str, list[FileInfo]] = defaultdict(list)
    for f in files_to_hash:
        if f.sha256:
            sha_groups[f.sha256].append(f)

    exact_file_ids: set[str] = set()
    for sha, group in sha_groups.items():
        if len(group) > 1:
            keeper, dupes = _pick_keeper(group)
            result.exact_groups.append(
                DuplicateGroup(keep=keeper, duplicates=dupes, match_type="exact")
            )
            exact_file_ids.update(f.id for f in group)

    if exact_only:
        return result

    # --- Phase 2: Visual similarity (pHash) ---
    remaining = [f for f in files if f.id not in exact_file_ids]

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
    ) as progress:
        task = progress.add_task("Phase 2: Computing pHash…", total=len(remaining))
        for f in remaining:
            try:
                data = client.download_content(f.id)
                f.phash = compute_phash(data)
            except Exception as exc:
                result.errors.append(ScanError(file_path=f.path, phase="phash", message=str(exc)))
                logger.warning("pHash error for %s: %s", f.path, exc)
            progress.advance(task)

    hashable = [f for f in remaining if f.phash]
    if len(hashable) < 2:
        return result

    # Pairwise comparison with union-find
    uf = UnionFind()
    id_map = {f.id: f for f in hashable}

    for i, a in enumerate(hashable):
        for b in hashable[i + 1 :]:
            if are_visually_similar(a.phash, b.phash, threshold=phash_threshold):
                uf.union(a.id, b.id)

    # Collect groups
    groups_map: dict[str, list[FileInfo]] = defaultdict(list)
    for f in hashable:
        root = uf.find(f.id)
        groups_map[root].append(f)

    for group in groups_map.values():
        if len(group) > 1:
            keeper, dupes = _pick_keeper(group)
            result.similar_groups.append(
                DuplicateGroup(keep=keeper, duplicates=dupes, match_type="similar")
            )

    return result
