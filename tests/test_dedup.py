"""Tests for dedup engine."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

from photo_dedup.dedup import UnionFind, _pick_keeper, run_scan
from photo_dedup.models import FileInfo, ScanError


def _file(id_: str, size: int = 100, created_hour: int = 12, sha: str | None = None) -> FileInfo:
    return FileInfo(
        id=id_,
        name=f"{id_}.jpg",
        path=f"Photos/{id_}.jpg",
        size=size,
        created=datetime(2024, 1, 1, created_hour, tzinfo=timezone.utc),
        sha256=sha,
    )


class TestUnionFind:
    def test_self(self):
        uf = UnionFind()
        assert uf.find("a") == "a"

    def test_union(self):
        uf = UnionFind()
        uf.union("a", "b")
        assert uf.find("a") == uf.find("b")

    def test_transitive(self):
        uf = UnionFind()
        uf.union("a", "b")
        uf.union("b", "c")
        assert uf.find("a") == uf.find("c")

    def test_separate_groups(self):
        uf = UnionFind()
        uf.union("a", "b")
        uf.union("c", "d")
        assert uf.find("a") != uf.find("c")


class TestPickKeeper:
    def test_keeps_oldest(self):
        files = [_file("new", created_hour=14), _file("old", created_hour=10)]
        keeper, dupes = _pick_keeper(files)
        assert keeper.id == "old"
        assert len(dupes) == 1
        assert dupes[0].id == "new"


class TestRunScan:
    def test_exact_duplicates(self):
        """Files with the same size get downloaded and grouped by SHA-256."""
        f1 = _file("a", size=1000, created_hour=10)
        f2 = _file("b", size=1000, created_hour=12)
        f3 = _file("c", size=2000, created_hour=14)  # different size

        client = MagicMock()
        # a and b have same content, c is different
        client.download_content.side_effect = lambda fid: {
            "a": b"same content here!",
            "b": b"same content here!",
            "c": b"totally different content!!",
        }[fid]

        result = run_scan(client, [f1, f2, f3], exact_only=True)
        assert len(result.exact_groups) == 1
        assert result.exact_groups[0].keep.id == "a"  # older
        assert result.exact_groups[0].duplicates[0].id == "b"

    def test_no_duplicates(self):
        f1 = _file("a", size=100, created_hour=10)
        f2 = _file("b", size=200, created_hour=12)

        client = MagicMock()
        result = run_scan(client, [f1, f2], exact_only=True)
        assert len(result.exact_groups) == 0

    def test_download_error_handled(self):
        f1 = _file("a", size=100, created_hour=10)
        f2 = _file("b", size=100, created_hour=12)

        client = MagicMock()
        client.download_content.side_effect = Exception("network error")

        result = run_scan(client, [f1, f2], exact_only=True)
        assert len(result.errors) == 2
        assert all(isinstance(e, ScanError) for e in result.errors)
        assert result.errors[0].phase == "sha256"
        assert "network error" in result.errors[0].message
        assert len(result.exact_groups) == 0
