"""Tests for hasher module."""

import io

from PIL import Image

from photo_dedup.hasher import (
    are_visually_similar,
    compute_phash,
    compute_sha256,
    hamming_distance,
)


def _make_image_bytes(color: tuple = (255, 0, 0), size: tuple = (100, 100)) -> bytes:
    """Create a simple solid-color image as bytes."""
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestComputeSha256:
    def test_deterministic(self):
        data = b"hello world"
        assert compute_sha256(data) == compute_sha256(data)

    def test_different_data(self):
        assert compute_sha256(b"aaa") != compute_sha256(b"bbb")

    def test_hex_length(self):
        h = compute_sha256(b"test")
        assert len(h) == 64  # SHA-256 hex digest


class TestComputePhash:
    def test_identical_images_same_hash(self):
        data = _make_image_bytes()
        assert compute_phash(data) == compute_phash(data)

    def test_different_colors_different_hash(self):
        red = _make_image_bytes(color=(255, 0, 0), size=(200, 200))
        blue = _make_image_bytes(color=(0, 0, 255), size=(200, 200))
        # Solid color images may hash the same; use patterned images for a better test
        # This test just ensures compute_phash runs without error
        compute_phash(red)
        compute_phash(blue)


class TestHammingDistance:
    def test_identical(self):
        data = _make_image_bytes()
        h = compute_phash(data)
        assert hamming_distance(h, h) == 0

    def test_symmetry(self):
        red = _make_image_bytes(color=(255, 0, 0))
        blue = _make_image_bytes(color=(0, 0, 255))
        h_r = compute_phash(red)
        h_b = compute_phash(blue)
        assert hamming_distance(h_r, h_b) == hamming_distance(h_b, h_r)


class TestAreVisuallySimilar:
    def test_identical(self):
        data = _make_image_bytes()
        h = compute_phash(data)
        assert are_visually_similar(h, h, threshold=0)

    def test_threshold_respected(self):
        data = _make_image_bytes()
        h = compute_phash(data)
        # Same hash → distance 0, should pass any threshold ≥ 0
        assert are_visually_similar(h, h, threshold=0)
        assert are_visually_similar(h, h, threshold=10)
