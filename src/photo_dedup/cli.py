"""CLI entry point for photo-dedup."""

from __future__ import annotations

import argparse
import logging
import sys

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.prompt import Prompt

from .auth import clear_token_cache, get_access_token
from .config import DEFAULT_PHASH_THRESHOLD, DEFAULT_TRASH_FOLDER
from .config_file import UserConfig, load_config, save_config
from .dedup import run_scan
from .display import confirm_all, print_error_table, print_group_table, print_summary
from .graph_client import GraphClient
from .models import DuplicateGroup, FileInfo

console = Console()


# --- First-run guide ---

_FIRST_RUN_GUIDE = """\
[bold]photo-dedup[/bold]을 사용하려면 Azure 앱 등록이 필요합니다.

[bold]1.[/bold] https://portal.azure.com → Azure Active Directory → 앱 등록 → 새 등록
[bold]2.[/bold] 리디렉션 URI: [cyan]https://login.microsoftonline.com/common/oauth2/nativeclient[/cyan]
[bold]3.[/bold] API 권한 → Microsoft Graph → [cyan]Files.ReadWrite.All[/cyan], [cyan]User.Read[/cyan] 추가
[bold]4.[/bold] 앱 (클라이언트) ID를 복사하여 아래 명령어 실행:

  [green]photo-dedup init[/green]
"""


def _print_first_run_guide() -> None:
    console.print(Panel(_FIRST_RUN_GUIDE, title="시작 가이드", border_style="blue"))


# --- Subcommands ---


def cmd_init() -> None:
    """Interactive config creation."""
    console.print("[bold]photo-dedup 초기 설정[/bold]\n")

    cfg = load_config()

    client_id = Prompt.ask(
        "Azure 앱 (클라이언트) ID",
        default=cfg.client_id or "",
    ).strip()
    if not client_id:
        console.print("[red]client_id는 필수입니다.[/red]")
        sys.exit(1)

    folders_input = Prompt.ask(
        "스캔할 OneDrive 폴더 (쉼표 구분)",
        default=", ".join(cfg.folders) if cfg.folders else "사진",
    )
    folders = [f.strip() for f in folders_input.split(",") if f.strip()]

    trash = Prompt.ask(
        "중복 파일 이동 폴더",
        default=cfg.trash_folder or DEFAULT_TRASH_FOLDER,
    )

    threshold = Prompt.ask(
        "pHash 임계값",
        default=str(cfg.phash_threshold if cfg.phash_threshold is not None else DEFAULT_PHASH_THRESHOLD),
    )

    new_cfg = UserConfig(
        client_id=client_id,
        folders=folders,
        trash_folder=trash,
        phash_threshold=int(threshold),
    )
    path = save_config(new_cfg)
    console.print(f"\n[green]설정 저장 완료:[/green] {path}")


def cmd_logout() -> None:
    """Remove cached tokens."""
    clear_token_cache()
    console.print("[green]로그아웃 완료. 토큰 캐시가 삭제되었습니다.[/green]")


# --- Scan (default) ---


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="photo-dedup",
        description="Detect and remove duplicate photos in OneDrive.",
    )
    sub = p.add_subparsers(dest="command")

    # init
    sub.add_parser("init", help="대화형으로 설정 파일 생성")

    # logout
    sub.add_parser("logout", help="토큰 캐시 삭제 (로그아웃)")

    # scan options (on root parser for backward compat)
    p.add_argument(
        "--client-id",
        help="Azure App (client) ID with Files.ReadWrite.All permission.",
    )
    p.add_argument(
        "--folders",
        nargs="+",
        help="OneDrive folder paths to scan (e.g. 'Photos' 'Camera Roll').",
    )
    p.add_argument(
        "--recursive",
        action="store_true",
        default=True,
        help="Scan subfolders recursively (default: True).",
    )
    p.add_argument(
        "--no-recursive",
        action="store_false",
        dest="recursive",
        help="Do not scan subfolders.",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Show duplicates without moving any files.",
    )
    p.add_argument(
        "--exact-only",
        action="store_true",
        help="Only detect exact (SHA-256) duplicates, skip pHash phase.",
    )
    p.add_argument(
        "--phash-threshold",
        type=int,
        default=None,
        help=f"Hamming distance threshold for visual similarity (default: {DEFAULT_PHASH_THRESHOLD}).",
    )
    p.add_argument(
        "--trash-folder",
        default=None,
        help=f"Name of the folder to move duplicates into (default: {DEFAULT_TRASH_FOLDER}).",
    )
    p.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return p


def _merge_config(args: argparse.Namespace) -> argparse.Namespace:
    """Merge config file values into CLI args (CLI wins)."""
    cfg = load_config()

    if not args.client_id:
        args.client_id = cfg.client_id
    if not args.folders:
        args.folders = cfg.folders or None
    if args.trash_folder is None:
        args.trash_folder = cfg.trash_folder or DEFAULT_TRASH_FOLDER
    if args.phash_threshold is None:
        args.phash_threshold = cfg.phash_threshold if cfg.phash_threshold is not None else DEFAULT_PHASH_THRESHOLD

    return args


def _move_duplicates(
    client: GraphClient,
    groups: list[DuplicateGroup],
    trash_folder: str,
) -> tuple[int, int]:
    """Move duplicate files to trash folder. Returns (moved, failed)."""
    folder_cache: dict[str, str] = {}
    all_dupes = [(g, d) for g in groups for d in g.duplicates]

    moved = 0
    failed = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
    ) as progress:
        task = progress.add_task("Moving duplicates…", total=len(all_dupes))
        for group, dup in all_dupes:
            parent_path = group.keep.path.rsplit("/", 1)[0]
            if parent_path not in folder_cache:
                try:
                    folder_cache[parent_path] = client.ensure_folder(
                        parent_path, trash_folder
                    )
                except Exception as exc:
                    console.print(f"[red]Failed to create trash folder at {parent_path}: {exc}[/red]")
                    failed += len([d for g, d in all_dupes if g.keep.path.rsplit("/", 1)[0] == parent_path])
                    progress.advance(task)
                    continue

            try:
                client.move_file(dup.id, folder_cache[parent_path])
                moved += 1
            except Exception as exc:
                console.print(f"[red]Failed to move {dup.path}: {exc}[/red]")
                failed += 1
            progress.advance(task)

    return moved, failed


def cmd_scan(args: argparse.Namespace) -> None:
    """Default scan command."""
    args = _merge_config(args)

    if not args.client_id:
        _print_first_run_guide()
        sys.exit(1)

    if not args.folders:
        console.print("[red]스캔할 폴더를 지정해주세요 (--folders 또는 config.toml).[/red]")
        sys.exit(1)

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.WARNING)

    # Authenticate
    console.print("[bold]Authenticating…[/bold]")
    try:
        token = get_access_token(args.client_id)
    except RuntimeError as exc:
        console.print(f"[red]Authentication failed: {exc}[/red]")
        sys.exit(1)

    client = GraphClient(token)

    # Display username
    display_name = client.get_me()
    if display_name:
        console.print(f"[green]안녕하세요, {display_name}님![/green]\n")
    else:
        console.print("[green]Authenticated successfully.[/green]\n")

    # Collect files from all specified folders
    all_files: list[FileInfo] = []
    for folder in args.folders:
        console.print(f"Scanning [bold]{folder}[/bold]…")
        try:
            found = client.list_images(folder, recursive=args.recursive)
            console.print(f"  Found {len(found)} images.")
            all_files.extend(found)
        except Exception as exc:
            console.print(f"[red]  Error scanning {folder}: {exc}[/red]")

    if not all_files:
        console.print("[yellow]No image files found.[/yellow]")
        sys.exit(0)

    console.print(f"\nTotal images: {len(all_files)}\n")

    # Run dedup scan
    result = run_scan(
        client,
        all_files,
        exact_only=args.exact_only,
        phash_threshold=args.phash_threshold,
    )

    # Dry-run: just show results
    if args.dry_run:
        print_summary(result)
        for i, g in enumerate(result.all_groups, 1):
            print_group_table(g, i)
        if result.errors:
            print_error_table(result.errors)
        sys.exit(0)

    # Interactive confirmation and move
    approved = confirm_all(result)
    if not approved:
        console.print("No files will be moved.")
        sys.exit(0)

    moved, failed = _move_duplicates(client, approved, args.trash_folder)
    console.print(f"\n[green]Done.[/green] Moved {moved} files. Failed: {failed}.")

    if result.errors:
        print_error_table(result.errors)


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)

    if args.command == "init":
        cmd_init()
    elif args.command == "logout":
        cmd_logout()
    else:
        cmd_scan(args)


if __name__ == "__main__":
    main()
