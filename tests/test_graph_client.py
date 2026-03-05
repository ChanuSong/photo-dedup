"""Tests for graph_client module."""

from __future__ import annotations

import responses

from photo_dedup.config import GRAPH_BASE_URL
from photo_dedup.graph_client import GraphClient


@responses.activate
def test_list_images_single_page():
    """Listing images returns FileInfo objects for image files."""
    url = f"{GRAPH_BASE_URL}/me/drive/root:/Photos:/children"
    responses.add(
        responses.GET,
        url,
        json={
            "value": [
                {
                    "id": "1",
                    "name": "photo.jpg",
                    "size": 1024,
                    "createdDateTime": "2024-01-01T10:00:00Z",
                    "file": {"mimeType": "image/jpeg"},
                    "parentReference": {"path": "/drive/root:/Photos"},
                },
                {
                    "id": "2",
                    "name": "document.pdf",
                    "size": 2048,
                    "createdDateTime": "2024-01-02T10:00:00Z",
                    "file": {"mimeType": "application/pdf"},
                    "parentReference": {"path": "/drive/root:/Photos"},
                },
            ]
        },
        status=200,
    )

    client = GraphClient("fake-token")
    files = client.list_images("Photos", recursive=False)

    assert len(files) == 1
    assert files[0].name == "photo.jpg"
    assert files[0].size == 1024


@responses.activate
def test_list_images_pagination():
    """Paginated results are followed via @odata.nextLink."""
    url1 = f"{GRAPH_BASE_URL}/me/drive/root:/Photos:/children"
    url2 = f"{GRAPH_BASE_URL}/me/drive/root:/Photos:/children?page=2"

    responses.add(
        responses.GET,
        url1,
        json={
            "value": [
                {
                    "id": "1",
                    "name": "a.jpg",
                    "size": 100,
                    "createdDateTime": "2024-01-01T00:00:00Z",
                    "file": {},
                    "parentReference": {},
                }
            ],
            "@odata.nextLink": url2,
        },
        status=200,
    )
    responses.add(
        responses.GET,
        url2,
        json={
            "value": [
                {
                    "id": "2",
                    "name": "b.png",
                    "size": 200,
                    "createdDateTime": "2024-01-02T00:00:00Z",
                    "file": {},
                    "parentReference": {},
                }
            ]
        },
        status=200,
    )

    client = GraphClient("fake-token")
    files = client.list_images("Photos", recursive=False)
    assert len(files) == 2


@responses.activate
def test_download_content():
    url = f"{GRAPH_BASE_URL}/me/drive/items/item-123/content"
    responses.add(responses.GET, url, body=b"image bytes", status=200)

    client = GraphClient("fake-token")
    data = client.download_content("item-123")
    assert data == b"image bytes"


@responses.activate
def test_move_file():
    url = f"{GRAPH_BASE_URL}/me/drive/items/item-123"
    responses.add(responses.PATCH, url, json={"id": "item-123"}, status=200)

    client = GraphClient("fake-token")
    client.move_file("item-123", "folder-456")  # Should not raise
