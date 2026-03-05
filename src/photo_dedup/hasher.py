"""SHA-256 and perceptual hash computation."""

from __future__ import annotations

import hashlib
import io

import imagehash
from PIL import Image


def compute_sha256(data: bytes) -> str:
    """Return hex-encoded SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()


def compute_phash(data: bytes) -> str:
    """Return string representation of perceptual hash."""
    img = Image.open(io.BytesIO(data))
    return str(imagehash.phash(img))


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Compute Hamming distance between two hex-encoded pHash strings."""
    h_a = imagehash.hex_to_hash(hash_a)
    h_b = imagehash.hex_to_hash(hash_b)
    return h_a - h_b


def are_visually_similar(hash_a: str, hash_b: str, threshold: int = 10) -> bool:
    """Check whether two pHash values are within the similarity threshold."""
    return hamming_distance(hash_a, hash_b) <= threshold
