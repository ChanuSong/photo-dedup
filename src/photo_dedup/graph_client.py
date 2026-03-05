"""Microsoft Graph API wrapper for OneDrive file operations."""

from __future__ import annotations

import logging
import time
from datetime import datetime

import requests

from .config import (
    GRAPH_BASE_URL,
    IMAGE_EXTENSIONS,
    INITIAL_BACKOFF,
    MAX_RETRIES,
    PAGE_SIZE,
)
from .models import FileInfo

logger = logging.getLogger(__name__)


class GraphClient:
    """Thin wrapper around Microsoft Graph API for OneDrive."""

    def __init__(self, access_token: str) -> None:
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        })

    # --- HTTP helpers ---

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Make an HTTP request with retry on 429 / 5xx."""
        backoff = INITIAL_BACKOFF
        for attempt in range(MAX_RETRIES):
            resp = self._session.request(method, url, **kwargs)
            if resp.status_code == 429 or resp.status_code >= 500:
                retry_after = int(resp.headers.get("Retry-After", backoff))
                logger.warning(
                    "Request %s %s returned %s, retrying in %ss (attempt %d/%d)",
                    method, url, resp.status_code, retry_after, attempt + 1, MAX_RETRIES,
                )
                time.sleep(retry_after)
                backoff *= 2
                continue
            resp.raise_for_status()
            return resp
        # Final attempt — let it raise on error
        resp = self._session.request(method, url, **kwargs)
        resp.raise_for_status()
        return resp

    def _get_json(self, url: str, params: dict | None = None) -> dict:
        return self._request("GET", url, params=params).json()

    # --- User info ---

    def get_me(self) -> str | None:
        """Return the display name of the authenticated user, or None on failure."""
        try:
            data = self._get_json(f"{GRAPH_BASE_URL}/me", params={"$select": "displayName"})
            return data.get("displayName")
        except Exception:
            return None

    # --- File listing ---

    def list_images(
        self,
        folder_path: str,
        recursive: bool = True,
    ) -> list[FileInfo]:
        """List all image files under the given OneDrive folder path."""
        files: list[FileInfo] = []
        self._collect_images(folder_path, files, recursive)
        return files

    def _collect_images(
        self,
        folder_path: str,
        out: list[FileInfo],
        recursive: bool,
    ) -> None:
        """Recursively collect image files from a folder."""
        url = f"{GRAPH_BASE_URL}/me/drive/root:/{folder_path}:/children"
        params = {"$top": str(PAGE_SIZE), "$select": "id,name,size,createdDateTime,file,folder,parentReference"}

        while url:
            data = self._get_json(url, params=params)
            params = None  # nextLink already includes query params

            for item in data.get("value", []):
                if "folder" in item and recursive:
                    child_path = f"{folder_path}/{item['name']}"
                    self._collect_images(child_path, out, recursive)
                elif "file" in item:
                    fi = self._parse_file_item(item, folder_path)
                    if fi and fi.extension in IMAGE_EXTENSIONS:
                        out.append(fi)

            url = data.get("@odata.nextLink")

    @staticmethod
    def _parse_file_item(item: dict, folder_path: str) -> FileInfo | None:
        try:
            return FileInfo(
                id=item["id"],
                name=item["name"],
                path=f"{folder_path}/{item['name']}",
                size=item["size"],
                created=datetime.fromisoformat(
                    item["createdDateTime"].replace("Z", "+00:00")
                ),
            )
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed item %s: %s", item.get("name", "?"), exc)
            return None

    # --- File content ---

    def download_content(self, file_id: str) -> bytes:
        """Download file content by item ID."""
        url = f"{GRAPH_BASE_URL}/me/drive/items/{file_id}/content"
        resp = self._request("GET", url)
        return resp.content

    # --- Folder / move operations ---

    def ensure_folder(self, parent_path: str, folder_name: str) -> str:
        """Create folder if it doesn't exist. Returns the folder item ID."""
        url = f"{GRAPH_BASE_URL}/me/drive/root:/{parent_path}:/children"
        # Check if folder already exists
        data = self._get_json(url, params={"$filter": f"name eq '{folder_name}'"})
        for item in data.get("value", []):
            if item.get("name") == folder_name and "folder" in item:
                return item["id"]

        # Create it
        url = f"{GRAPH_BASE_URL}/me/drive/root:/{parent_path}:/children"
        body = {
            "name": folder_name,
            "folder": {},
            "@microsoft.graph.conflictBehavior": "fail",
        }
        resp = self._request("POST", url, json=body)
        return resp.json()["id"]

    def move_file(self, file_id: str, dest_folder_id: str) -> None:
        """Move a file to a destination folder."""
        url = f"{GRAPH_BASE_URL}/me/drive/items/{file_id}"
        body = {"parentReference": {"id": dest_folder_id}}
        self._request("PATCH", url, json=body)
