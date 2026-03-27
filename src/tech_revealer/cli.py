import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table

from tech_revealer.engine import PlaywrightEngine
from tech_revealer.patterns import PatternLoader, CATEGORY_NAMES
from tech_revealer.detector import Detector, DetectionResult


console = Console()


def format_output(
    result: DetectionResult, output_format: str, show_implied: bool = True
) -> str:
    if output_format == "json":
        data = {
            "url": result.url,
            "status_code": result.status_code,
            "title": result.title,
            "detected": [
                {
                    "name": d.name,
                    "confidence": d.confidence,
                    "categories": d.categories,
                    "version": d.version,
                    "website": d.website,
                }
                for d in result.detected
            ],
        }
        if show_implied:
            data["implied"] = [
                {"name": i.name, "confidence": i.confidence, "categories": i.categories}
                for i in result.implied
            ]
        return json.dumps(data, indent=2)
    return ""


def print_results(result: DetectionResult, show_implied: bool = True) -> None:
    console.print(f"\n[bold]URL:[/bold] {result.url}")
    console.print(f"[bold]Status:[/bold] {result.status_code}")
    if result.title:
        console.print(f"[bold]Title:[/bold] {result.title}")

    table = Table(title=f"Detected Technologies ({len(result.detected)})")
    table.add_column("Name", style="cyan")
    table.add_column("Confidence", justify="right")
    table.add_column("Categories")
    table.add_column("Version", justify="right")

    for d in result.detected:
        cats = ", ".join(d.categories[:3]) if d.categories else ""
        table.add_row(d.name, str(d.confidence), cats, d.version or "-")

    console.print(table)

    if show_implied and result.implied:
        implied_table = Table(title=f"Implied Technologies ({len(result.implied)})")
        implied_table.add_column("Name", style="dim")
        implied_table.add_column("Confidence", justify="right", style="dim")

        for i in result.implied:
            implied_table.add_row(i.name, str(i.confidence))

        console.print(implied_table)


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Tech Revealer - Detect technologies on websites using Wappalyzer patterns."""
    pass


@cli.command()
@click.argument("url")
@click.option(
    "--data-path",
    "-d",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Path to Wappalyzer technologies JSON files",
)
@click.option(
    "--format",
    "-f",
    type=click.Choice(["json", "text"]),
    default="text",
    help="Output format",
)
@click.option(
    "--confidence",
    "-c",
    type=int,
    default=90,
    help="Minimum confidence threshold (0-100)",
)
@click.option(
    "--timeout",
    "-t",
    type=int,
    default=30000,
    help="Page load timeout in milliseconds",
)
@click.option(
    "--headless/--no-headless",
    default=True,
    help="Run browser in headless mode",
)
@click.option(
    "--show-implied/--no-implied",
    default=True,
    help="Show implied technologies",
)
@click.option(
    "--user-agent",
    "-u",
    help="Custom user agent string",
)
def detect(
    url: str,
    data_path: Optional[Path],
    format: str,
    confidence: int,
    timeout: int,
    headless: bool,
    show_implied: bool,
    user_agent: Optional[str],
):
    """Detect technologies on a URL."""
    if data_path is None:
        data_path = Path.cwd() / "data" / "technologies"

    if not data_path.exists():
        console.print("[red]Error:[/red] Technologies data not found.")
        console.print(
            f"Please specify --data-path or ensure data/technologies exists at {data_path}"
        )
        sys.exit(1)

    loader = PatternLoader(data_path)
    detector = Detector(loader)

    console.print(f"[cyan]Loading {len(loader.patterns)} technology patterns...[/cyan]")

    async def run():
        async with PlaywrightEngine(
            timeout=timeout,
            user_agent=user_agent,
            headless=headless,
        ) as engine:
            console.print(f"[cyan]Fetching {url}...[/cyan]")
            dom_selectors = detector.get_all_dom_selectors()
            page_data = await engine.fetch(url, dom_selectors=dom_selectors)

            if page_data.html.startswith("Error:"):
                console.print(f"[red]{page_data.html}[/red]")
                sys.exit(1)

            result = detector.detect(page_data, min_confidence=confidence)

            if format == "json":
                output = format_output(result, format, show_implied)
                console.print(output)
            else:
                print_results(result, show_implied)

    asyncio.run(run())


@cli.command()
def categories():
    """List all technology categories."""
    table = Table(title="Technology Categories")
    table.add_column("ID", justify="right")
    table.add_column("Name")

    for cat_id, cat_name in sorted(CATEGORY_NAMES.items()):
        table.add_row(str(cat_id), cat_name)

    console.print(table)


def main():
    cli()


if __name__ == "__main__":
    main()
