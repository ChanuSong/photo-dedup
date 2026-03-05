"""Rich terminal UI: tables, progress bars, confirmation prompts."""

from __future__ import annotations

from rich.console import Console
from rich.prompt import Confirm, Prompt
from rich.table import Table

from .models import DuplicateGroup, ScanError, ScanResult

console = Console()


def _human_size(nbytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(nbytes) < 1024:
            return f"{nbytes:.1f} {unit}"
        nbytes /= 1024  # type: ignore[assignment]
    return f"{nbytes:.1f} TB"


def print_error_table(errors: list[ScanError]) -> None:
    """Print errors as a Rich table."""
    if not errors:
        return
    table = Table(title=f"Errors ({len(errors)})")
    table.add_column("File", style="bold")
    table.add_column("Phase")
    table.add_column("Message", style="red")
    for err in errors:
        table.add_row(err.file_path, err.phase, err.message)
    console.print(table)


def print_summary(result: ScanResult) -> None:
    """Print a high-level scan summary."""
    console.print()
    console.print(f"[bold]Scanned:[/bold] {result.total_files_scanned} files")
    console.print(f"[bold]Exact duplicate groups:[/bold] {len(result.exact_groups)}")
    console.print(f"[bold]Visually similar groups:[/bold] {len(result.similar_groups)}")
    console.print(
        f"[bold]Total duplicates:[/bold] {result.total_duplicates} files "
        f"({_human_size(result.total_wasted_bytes)})"
    )
    if result.errors:
        console.print(f"[yellow]Errors:[/yellow] {len(result.errors)}")
    console.print()


def print_group_table(group: DuplicateGroup, index: int) -> None:
    """Print a table for a single duplicate group."""
    label = "Exact" if group.match_type == "exact" else "Similar"
    table = Table(title=f"Group {index} — {label} ({group.total_files} files)")
    table.add_column("Action", style="bold")
    table.add_column("File")
    table.add_column("Size", justify="right")
    table.add_column("Created")

    table.add_row(
        "[green]KEEP[/green]",
        group.keep.path,
        _human_size(group.keep.size),
        group.keep.created.strftime("%Y-%m-%d %H:%M"),
    )
    for dup in group.duplicates:
        table.add_row(
            "[red]MOVE[/red]",
            dup.path,
            _human_size(dup.size),
            dup.created.strftime("%Y-%m-%d %H:%M"),
        )
    console.print(table)


def confirm_all(result: ScanResult) -> list[DuplicateGroup]:
    """Let the user review and approve groups to process.

    Returns the list of approved groups.
    """
    groups = result.all_groups
    if not groups:
        console.print("[green]No duplicates found.[/green]")
        return []

    print_summary(result)

    mode = Prompt.ask(
        "Review mode",
        choices=["all", "individual", "cancel"],
        default="all",
    )

    if mode == "cancel":
        return []

    if mode == "all":
        for i, g in enumerate(groups, 1):
            print_group_table(g, i)
        if Confirm.ask("\nProceed with moving all duplicates?"):
            return groups
        return []

    # Individual review
    approved: list[DuplicateGroup] = []
    for i, g in enumerate(groups, 1):
        print_group_table(g, i)
        if Confirm.ask("Move duplicates in this group?"):
            approved.append(g)
    return approved
