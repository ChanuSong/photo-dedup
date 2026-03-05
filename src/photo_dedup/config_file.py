"""TOML config file support (~/.photo-dedup/config.toml)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib  # type: ignore[no-redef]

import tomli_w

CONFIG_DIR = "~/.photo-dedup"
CONFIG_FILE = "config.toml"


@dataclass
class UserConfig:
    """Values loaded from config.toml."""

    client_id: str | None = None
    folders: list[str] = field(default_factory=list)
    trash_folder: str | None = None
    phash_threshold: int | None = None


def _config_path() -> Path:
    return Path(os.path.expanduser(CONFIG_DIR)) / CONFIG_FILE


def load_config() -> UserConfig:
    """Load config from TOML file. Returns defaults if file doesn't exist."""
    path = _config_path()
    if not path.exists():
        return UserConfig()

    with open(path, "rb") as f:
        data = tomllib.load(f)

    return UserConfig(
        client_id=data.get("client_id"),
        folders=data.get("folders", []),
        trash_folder=data.get("trash_folder"),
        phash_threshold=data.get("phash_threshold"),
    )


def save_config(cfg: UserConfig) -> Path:
    """Write config to TOML file. Returns the path written."""
    path = _config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    data: dict = {}
    if cfg.client_id:
        data["client_id"] = cfg.client_id
    if cfg.folders:
        data["folders"] = cfg.folders
    if cfg.trash_folder:
        data["trash_folder"] = cfg.trash_folder
    if cfg.phash_threshold is not None:
        data["phash_threshold"] = cfg.phash_threshold

    with open(path, "wb") as f:
        tomli_w.dump(data, f)

    return path
