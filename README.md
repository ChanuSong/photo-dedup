# photo-dedup

[![Checks](https://github.com/ChanuSong/photo-dedup/actions/workflows/checks.yml/badge.svg)](https://github.com/ChanuSong/photo-dedup/actions/workflows/checks.yml)
**Find duplicate photos in OneDrive, review the matches, and move selected copies into a separate folder.**

A Python command-line utility combining Microsoft Graph integration with two kinds of matching: byte-identical files using SHA-256, and visually similar images using perceptual hashes.

[한국어 설치·사용 안내](README.ko.md) · [Core implementation](src/photo_dedup/dedup.py) · [Tests](tests/)

## Workflow

```text
Sign in → list images → exact matches → visual matches
        → review groups → confirm → move selected copies
```

`--dry-run` shows results without moving files. In interactive mode, the user reviews groups before approving moves. The oldest file in each group is selected as the keeper; approved copies move to `_Duplicates` rather than being deleted.

## Design choices

| Choice | Reason and tradeoff |
| :--- | :--- |
| Group by file size before SHA-256 comparison. | Reduce the number of downloads needed for the exact-match phase. |
| Use pHash for visual similarity. | Find some resized or edited copies; similarity is a candidate for review, not proof of identical content. |
| Separate matching from confirmation and moves. | Let users inspect what the tool proposes before changing their library. |
| Handle pagination and retry transient Graph errors. | Account for API behavior beyond a single successful request. |

The visual phase uses pairwise comparison and transitive grouping. This is a practical personal utility, not a benchmarked large-library service. Exact-match groups are excluded from the subsequent visual phase, so a resized variant of an exact-match group can be missed.

## Setup

Requirements: Python 3.10+, a Microsoft account with OneDrive, and an Azure app registration configured for delegated Microsoft Graph access.

Follow the [Azure setup guide](README.ko.md#사전-준비-azure-앱-만들기), then:

```sh
git clone https://github.com/ChanuSong/photo-dedup.git
cd photo-dedup
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
photo-dedup init
photo-dedup --dry-run
```

On Windows, activate the environment with `.venv\Scripts\activate` instead.

The first scan opens a browser for Microsoft sign-in. Configuration is stored in `~/.photo-dedup/config.toml`.

## Useful commands

```sh
# Preview exact duplicates only
photo-dedup --dry-run --exact-only

# Preview exact and visual matches in a chosen folder
photo-dedup --dry-run --folders "Photos"

# Review groups interactively and move only approved copies
photo-dedup

# Clear saved sign-in information
photo-dedup logout
```

Run `photo-dedup --help` for all options.

## Verify without a OneDrive account

```sh
python -m pip install -e ".[dev]"
python -m pytest tests/ -v
```

The tests exercise hashing, grouping, keeper selection, download failures, and Graph-client behavior using local fixtures and mocked requests. They do not modify a real photo library.

## Code map

- [Authentication](src/photo_dedup/auth.py) — Microsoft sign-in.
- [Graph client](src/photo_dedup/graph_client.py) — listing, pagination, downloads, retries, and moves.
- [Deduplication](src/photo_dedup/dedup.py) — exact and visual grouping.
- [CLI](src/photo_dedup/cli.py) — configuration, preview, and execution.
- [Display and confirmation](src/photo_dedup/display.py) — user review.

Personal utility by [Chanwoo Song](https://github.com/ChanuSong) · [Portfolio](https://chanwoosong.com/)
