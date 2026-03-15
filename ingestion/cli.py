"""
Ingestion CLI
Command-line interface for document ingestion
"""

import os
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table
from rich import print as rprint

from ingestion.pipeline import ingest_document, get_collection_stats
from ingestion.loaders import SUPPORTED_EXTENSIONS


console = Console()


@click.group()
def cli():
    """OG Research Agent - Document Ingestion CLI"""
    pass


@cli.command()
@click.option(
    "--path",
    "-p",
    type=click.Path(exists=True),
    required=True,
    help="Path to document or directory"
)
@click.option(
    "--doc-type",
    "-d",
    type=click.Choice([
        "spe_paper",
        "anp_report",
        "reservoir_report",
        "completion_report",
        "norm",
        "las_log",
        "other"
    ]),
    default="other",
    help="Document type"
)
@click.option(
    "--field",
    "-f",
    default="",
    help="Field name"
)
@click.option(
    "--well",
    "-w",
    default="",
    help="Well name"
)
@click.option(
    "--year",
    "-y",
    type=int,
    default=2024,
    help="Publication year"
)
@click.option(
    "--source",
    "-s",
    default="",
    help="Source reference"
)
def ingest(path, doc_type, field, well, year, source):
    """
    Ingest documents into the knowledge base.

    Examples:

    \b
    # Ingest a single PDF
    python -m ingestion.cli ingest --path ./documents/report.pdf --doc-type reservoir_report --field Marlim

    \b
    # Ingest all files in a directory
    python -m ingestion.cli ingest --path ./documents --doc-type spe_paper --year 2023
    """
    path_obj = Path(path)

    # Determine files to process
    files = []

    if path_obj.is_file():
        files = [path_obj]
    elif path_obj.is_dir():
        files = []
        for ext in SUPPORTED_EXTENSIONS:
            files.extend(path_obj.rglob(f"*{ext}"))

    if not files:
        console.print(f"[red]No supported files found in {path}[/red]")
        sys.exit(1)

    console.print(f"\n[bold]Found {len(files)} file(s) to ingest[/bold]\n")

    # Prepare metadata
    metadata = {
        "doc_type": doc_type,
        "field_name": field,
        "well_name": well,
        "year": year,
        "source": source or path_obj.name,
        "filename": path_obj.name if path_obj.is_file() else ""
    }

    # Ingest with progress
    total_ingested = 0
    total_skipped = 0
    results = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:

        task = progress.add_task(
            f"Ingesting {len(files)} file(s)...",
            total=len(files)
        )

        for file_path in files:
            progress.update(
                task,
                description=f"Ingesting {file_path.name}..."
            )

            try:
                result = ingest_document(str(file_path), metadata.copy())

                total_ingested += result.get("ingested", 0)
                total_skipped += result.get("skipped_duplicates", 0)

                results.append({
                    "filename": file_path.name,
                    "status": "success",
                    "ingested": result.get("ingested", 0),
                    "skipped": result.get("skipped_duplicates", 0)
                })

            except Exception as e:
                results.append({
                    "filename": file_path.name,
                    "status": "error",
                    "error": str(e)
                })

            progress.advance(task)

    # Display results table
    console.print("\n")

    table = Table(title="Ingestion Results")
    table.add_column("Filename", style="cyan")
    table.add_column("Status", style="green")
    table.add_column("Ingester", justify="right")
    table.add_column("Skipped", justify="right")

    for result in results:
        status = result.get("status", "unknown")
        status_color = "green" if status == "success" else "red"

        table.add_row(
            result.get("filename", ""),
            f"[{status_color}]{status}[/{status_color}]",
            str(result.get("ingested", 0)),
            str(result.get("skipped", 0))
        )

    console.print(table)

    # Summary
    console.print(f"\n[bold]Summary:[/bold]")
    console.print(f"  Total ingested: {total_ingested} chunks")
    console.print(f"  Total skipped: {total_skipped} duplicates")


@cli.command()
def stats():
    """Show knowledge base statistics"""

    try:
        kb_stats = get_collection_stats()

        if "error" in kb_stats:
            console.print(f"[red]Error: {kb_stats['error']}[/red]")
            sys.exit(1)

        console.print("\n[bold]Knowledge Base Statistics[/bold]\n")

        console.print(
            f"Collection: [cyan]{kb_stats.get('collection_name', 'N/A')}[/cyan]")
        console.print(
            f"Total chunks: [bold]{kb_stats.get('total_chunks', 0)}[/bold]")

        by_type = kb_stats.get("by_doc_type", {})

        if by_type:
            console.print("\n[bold]By Document Type:[/bold]")

            table = Table()
            table.add_column("Document Type", style="cyan")
            table.add_column("Count", justify="right")

            for doc_type, count in sorted(by_type.items(), key=lambda x: x[1], reverse=True):
                table.add_row(doc_type, str(count))

            console.print(table)

    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        sys.exit(1)


@cli.command()
@click.option(
    "--path",
    "-p",
    type=click.Path(exists=True),
    required=True,
    help="Path to watch for new files"
)
@click.option(
    "--doc-type",
    "-d",
    type=click.Choice([
        "spe_paper",
        "anp_report",
        "reservoir_report",
        "completion_report",
        "norm",
        "las_log",
        "other"
    ]),
    default="other",
    help="Document type"
)
@click.option(
    "--field",
    "-f",
    default="",
    help="Field name"
)
@click.option(
    "--year",
    "-y",
    type=int,
    default=2024,
    help="Publication year"
)
def watch(path, doc_type, field, year):
    """
    Watch a directory for new files and auto-ingest.

    Requires watchdog package.
    """
    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
    except ImportError:
        console.print("[red]watchdog package required for watch mode.[/red]")
        console.print("Install with: pip install watchdog")
        sys.exit(1)

    class IngestHandler(FileSystemEventHandler):
        def __init__(self, metadata):
            self.metadata = metadata

        def on_created(self, event):
            if event.is_directory:
                return

            file_path = Path(event.src_path)
            if file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                console.print(
                    f"\n[green]New file detected: {file_path.name}[/green]")

                try:
                    result = ingest_document(str(file_path), self.metadata)
                    console.print(
                        f"  Ingested: {result.get('ingested', 0)} chunks, "
                        f"Skipped: {result.get('skipped_duplicates', 0)}"
                    )
                except Exception as e:
                    console.print(f"[red]Error: {str(e)}[/red]")

    metadata = {
        "doc_type": doc_type,
        "field_name": field,
        "well_name": "",
        "year": year,
        "source": "",
        "filename": ""
    }

    event_handler = IngestHandler(metadata)
    observer = Observer()
    observer.schedule(event_handler, path, recursive=True)

    console.print(f"[bold]Watching {path} for new files...[/bold]")
    console.print("Press Ctrl+C to stop.")

    observer.start()

    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        console.print("\n[yellow]Stopped watching.[/yellow]")

    observer.join()


if __name__ == "__main__":
    cli()
