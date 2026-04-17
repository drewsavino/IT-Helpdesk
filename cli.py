"""CLI entry point for the IT Helpdesk Automation Suite.

All subcommands are grouped here.  Each group delegates to its module;
output formatting lives in this file so the business-logic modules stay
free of UI concerns.
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

import click
from rich import box
from rich.console import Console
from rich.table import Table
from rich.text import Text

from it_helpdesk import config

console = Console()
err_console = Console(stderr=True, style="bold red")


# ---------------------------------------------------------------------------
# Root group
# ---------------------------------------------------------------------------

@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging.")
@click.option(
    "--output-dir",
    type=click.Path(file_okay=False),
    default=None,
    help="Directory for exported files (default: ~/.it_helpdesk/exports).",
)
@click.version_option(package_name="it-helpdesk")
@click.pass_context
def main(ctx: click.Context, verbose: bool, output_dir: str | None) -> None:
    """IT Helpdesk Automation Suite — local, offline-first tooling."""
    config.setup_logging(verbose)
    if output_dir:
        config.output_dir = Path(output_dir)
        config.output_dir.mkdir(parents=True, exist_ok=True)
    ctx.ensure_object(dict)


# ---------------------------------------------------------------------------
# system-info
# ---------------------------------------------------------------------------

@main.command("system-info")
@click.option("--export", is_flag=True, help="Write results to a JSON file.")
def system_info_cmd(export: bool) -> None:
    """Display OS, CPU, RAM, disk, and network information."""
    from it_helpdesk import system_info

    with console.status("Collecting system information…"):
        data = system_info.collect()

    _print_system_info(data)

    if export:
        _export_json(data, "system_info")


def _print_system_info(data: dict) -> None:
    ts = data["collected_at"]
    console.rule(f"[bold cyan]System Info[/bold cyan]  [dim]{ts}[/dim]")

    os_d = data["os"]
    _section("Operating System")
    _kv_table(
        [
            ("Hostname", os_d["hostname"]),
            ("OS", f"{os_d['os']} {os_d['release']}"),
            ("Version", os_d["version"][:60]),
            ("Architecture", os_d["architecture"]),
            ("Uptime", os_d["uptime"]),
            ("Boot Time", os_d["boot_time"]),
        ]
    )

    cpu = data["cpu"]
    _section("CPU")
    _kv_table(
        [
            ("Processor", cpu["processor"][:60] or "N/A"),
            ("Physical Cores", str(cpu["physical_cores"])),
            ("Logical Cores", str(cpu["logical_cores"])),
            ("Frequency", f"{cpu['frequency_mhz']} MHz" if cpu["frequency_mhz"] else "N/A"),
            ("Usage", f"{cpu['usage_percent']}%"),
        ]
    )

    mem = data["memory"]
    _section("Memory")
    _kv_table(
        [
            ("Total RAM", f"{mem['total_gb']} GB"),
            ("Used", f"{mem['used_gb']} GB ({mem['usage_percent']}%)"),
            ("Available", f"{mem['available_gb']} GB"),
            ("Swap Total", f"{mem['swap_total_gb']} GB"),
            ("Swap Used", f"{mem['swap_used_gb']} GB"),
        ]
    )

    _section("Disks")
    t = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    for col in ("Device", "Mount", "FS", "Total", "Used", "Free", "Use%"):
        t.add_column(col)
    for d in data["disks"]:
        pct = d["usage_percent"]
        color = "red" if pct >= 90 else "yellow" if pct >= 75 else "green"
        t.add_row(
            d["device"],
            d["mountpoint"],
            d["fstype"],
            f"{d['total_gb']} GB",
            f"{d['used_gb']} GB",
            f"{d['free_gb']} GB",
            Text(f"{pct}%", style=color),
        )
    console.print(t)

    _section("Network Interfaces")
    t = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    for col in ("Interface", "IPv4", "IPv6", "Up", "Speed"):
        t.add_column(col)
    for iface in data["network"]:
        up_text = (
            Text("Yes", style="green")
            if iface["is_up"]
            else Text("No", style="red")
        )
        t.add_row(
            iface["name"],
            iface["ipv4"] or "—",
            (iface["ipv6"] or "—")[:40],
            up_text,
            f"{iface['speed_mbps']} Mbps" if iface["speed_mbps"] else "—",
        )
    console.print(t)


# ---------------------------------------------------------------------------
# logs group
# ---------------------------------------------------------------------------

@main.group("logs")
def logs_group() -> None:
    """Parse and filter log files."""


@logs_group.command("parse")
@click.argument("path", type=click.Path(exists=True))
@click.option("--severity", "-s", help="Filter to lines matching a severity (ERROR, WARNING, etc.).")
@click.option("--since", type=click.DateTime(formats=["%Y-%m-%d"]), default=None, help="Include lines on or after this date (YYYY-MM-DD).")
@click.option("--until", type=click.DateTime(formats=["%Y-%m-%d"]), default=None, help="Include lines on or before this date (YYYY-MM-DD).")
@click.option("--pattern", "-p", default=None, help="Custom regex to filter lines.")
@click.option("--export", is_flag=True, help="Write matched lines to a text file.")
def logs_parse(
    path: str,
    severity: str | None,
    since: datetime | None,
    until: datetime | None,
    pattern: str | None,
    export: bool,
) -> None:
    """Parse log files at PATH (file or directory)."""
    from it_helpdesk import log_parser

    try:
        results = log_parser.parse(
            path,
            severity=severity,
            since=since.date() if since else None,
            until=until.date() if until else None,
            pattern=pattern,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        err_console.print(f"Error: {exc}")
        sys.exit(1)

    for result in results:
        _print_log_result(result)

    if export:
        lines = []
        for result in results:
            lines.append(f"=== {result.source} ===")
            lines.extend(result.matched_lines)
        content = "\n".join(lines)
        _export_text(content, "log_parse")


def _print_log_result(result) -> None:
    from it_helpdesk.log_parser import ParseResult

    console.rule(f"[bold cyan]{result.source}[/bold cyan]")
    console.print(f"  Total lines : [bold]{result.total_lines}[/bold]")
    console.print(f"  Matched     : [bold yellow]{len(result.matched_lines)}[/bold yellow]")

    if result.severity_counts:
        _section("Severity Breakdown")
        _kv_table(
            [(sev, str(cnt)) for sev, cnt in sorted(result.severity_counts.items())]
        )

    if result.top_messages:
        _section("Top Recurring Messages")
        t = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
        t.add_column("Count", justify="right", style="bold yellow")
        t.add_column("Message")
        for msg, cnt in result.top_messages:
            t.add_row(str(cnt), msg[:120])
        console.print(t)


# ---------------------------------------------------------------------------
# users group
# ---------------------------------------------------------------------------

@main.group("users")
def users_group() -> None:
    """Manage simulated user accounts."""


@users_group.command("list")
@click.option("--department", "-d", default=None, help="Filter by department.")
def users_list(department: str | None) -> None:
    """List all users."""
    from it_helpdesk import users

    rows = users.list_users(department)
    if not rows:
        console.print("[dim]No users found.[/dim]")
        return
    _print_user_table(rows)


@users_group.command("show")
@click.argument("username")
def users_show(username: str) -> None:
    """Show details for a single user."""
    from it_helpdesk import users

    try:
        user = users.get_user(username)
    except KeyError as exc:
        err_console.print(str(exc))
        sys.exit(1)

    _kv_table([(k.replace("_", " ").title(), str(v)) for k, v in user.items()])


@users_group.command("create")
@click.argument("username")
@click.option("--name", required=True, help="Display name.")
@click.option("--email", required=True, help="Email address.")
@click.option("--dept", default="", help="Department.")
def users_create(username: str, name: str, email: str, dept: str) -> None:
    """Create a new user account."""
    from it_helpdesk import users

    try:
        user = users.create_user(username, name, email, dept)
    except ValueError as exc:
        err_console.print(f"Error: {exc}")
        sys.exit(1)

    console.print(f"[green]User created:[/green] {user['username']} ({user['email']})")


@users_group.command("disable")
@click.argument("username")
def users_disable(username: str) -> None:
    """Disable a user account."""
    from it_helpdesk import users

    try:
        users.disable_user(username)
    except KeyError as exc:
        err_console.print(str(exc))
        sys.exit(1)

    console.print(f"[yellow]User disabled:[/yellow] {username}")


@users_group.command("reset-password")
@click.argument("username")
def users_reset_password(username: str) -> None:
    """Generate a new random password for a user."""
    from it_helpdesk import users

    try:
        pw = users.reset_password(username)
    except KeyError as exc:
        err_console.print(str(exc))
        sys.exit(1)

    console.print(f"[bold]New password for[/bold] [cyan]{username}[/cyan]:")
    console.print(f"  [bold green]{pw}[/bold green]")
    console.print("[dim]Share this securely — it is not stored.[/dim]")


@users_group.command("search")
@click.argument("query")
def users_search(query: str) -> None:
    """Search users by username, name, email, or department."""
    from it_helpdesk import users

    rows = users.search_users(query)
    if not rows:
        console.print(f"[dim]No users matching '{query}'.[/dim]")
        return
    _print_user_table(rows)


def _print_user_table(rows: list[dict]) -> None:
    t = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    for col in ("Username", "Display Name", "Email", "Department", "Status", "Created"):
        t.add_column(col)
    for u in rows:
        status_text = (
            Text("active", style="green")
            if u["status"] == "active"
            else Text("disabled", style="red")
        )
        t.add_row(
            u["username"],
            u["display_name"],
            u["email"],
            u["department"] or "—",
            status_text,
            u["created_at"][:10],
        )
    console.print(t)


# ---------------------------------------------------------------------------
# ticket group
# ---------------------------------------------------------------------------

@main.group("ticket")
def ticket_group() -> None:
    """Classify support tickets."""


@ticket_group.command("classify")
@click.argument("description")
@click.option("--suggest-kb", is_flag=True, help="Show relevant KB articles after classification.")
def ticket_classify(description: str, suggest_kb: bool) -> None:
    """Classify a support ticket DESCRIPTION."""
    from it_helpdesk import ticket_classifier, kb

    try:
        result = ticket_classifier.classify(description)
    except ValueError as exc:
        err_console.print(f"Error: {exc}")
        sys.exit(1)

    priority_color = {"High": "red", "Medium": "yellow", "Low": "green"}.get(
        result.priority, "white"
    )

    console.rule("[bold cyan]Ticket Classification[/bold cyan]")
    _kv_table(
        [
            ("Category", result.category),
            ("Priority", Text(result.priority, style=f"bold {priority_color}")),
            ("Matched Keywords", ", ".join(result.matched_keywords) or "none"),
        ]
    )
    _section("Suggested Action")
    console.print(f"  {result.suggestion}")

    if suggest_kb:
        kb.seed_if_empty()
        articles = kb.suggest(result.category, result.matched_keywords)
        if articles:
            _section("Relevant KB Articles")
            for art in articles:
                tags = f"[dim][{art['tags']}][/dim]" if art["tags"] else ""
                console.print(f"  [bold cyan]#{art['id']}[/bold cyan]  {art['title']}  {tags}")
            console.print(
                f"\n  [dim]Run [bold]it-helpdesk kb show <id>[/bold] to read an article.[/dim]"
            )
        else:
            console.print("\n  [dim]No matching KB articles found.[/dim]")


# ---------------------------------------------------------------------------
# Shared formatting helpers
# ---------------------------------------------------------------------------

def _section(title: str) -> None:
    console.print(f"\n  [bold underline]{title}[/bold underline]")


def _kv_table(rows: list[tuple]) -> None:
    t = Table(box=None, show_header=False, padding=(0, 2))
    t.add_column(style="dim", no_wrap=True)
    t.add_column()
    for label, value in rows:
        t.add_row(str(label), value if isinstance(value, Text) else str(value))
    console.print(t)


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------

def _export_json(data: dict, prefix: str) -> None:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = config.output_dir / f"{prefix}_{ts}.json"
    config.output_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    console.print(f"\n[dim]Exported → {path}[/dim]")


def _export_text(content: str, prefix: str) -> None:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = config.output_dir / f"{prefix}_{ts}.txt"
    config.output_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    console.print(f"\n[dim]Exported → {path}[/dim]")


# ---------------------------------------------------------------------------
# kb group
# ---------------------------------------------------------------------------

@main.group("kb")
def kb_group() -> None:
    """Manage the local knowledge base."""


@kb_group.command("list")
def kb_list() -> None:
    """List all KB articles."""
    from it_helpdesk import kb
    kb.seed_if_empty()
    articles = kb.list_articles()
    if not articles:
        console.print("[dim]No KB articles found.[/dim]")
        return
    _print_kb_table(articles)


@kb_group.command("show")
@click.argument("article_id", type=int)
def kb_show(article_id: int) -> None:
    """Display full content of a KB article."""
    from it_helpdesk import kb
    try:
        art = kb.get_article(article_id)
    except KeyError as exc:
        err_console.print(str(exc))
        sys.exit(1)

    console.rule(f"[bold cyan]KB #{art['id']} — {art['title']}[/bold cyan]")
    _kv_table([
        ("Tags", art["tags"] or "—"),
        ("Created", art["created_at"][:10]),
        ("Updated", art["updated_at"][:10]),
    ])
    console.print()
    for line in art["body"].splitlines():
        console.print(f"  {line}")


@kb_group.command("search")
@click.argument("query")
@click.option("--tag", default=None, help="Also filter by this tag.")
def kb_search(query: str, tag: str | None) -> None:
    """Search KB articles by keyword (and optionally by tag)."""
    from it_helpdesk import kb
    kb.seed_if_empty()
    articles = kb.search_articles(query, tag)
    if not articles:
        console.print(f"[dim]No articles matching '{query}'.[/dim]")
        return
    _print_kb_table(articles)


@kb_group.command("add")
@click.option("--title", required=True, help="Article title.")
@click.option("--tags", default="", help="Comma-separated tags.")
@click.option("--body", required=True, help="Article body text.")
def kb_add(title: str, tags: str, body: str) -> None:
    """Add a new KB article."""
    from it_helpdesk import kb
    try:
        art = kb.add_article(title, tags, body)
    except ValueError as exc:
        err_console.print(f"Error: {exc}")
        sys.exit(1)
    console.print(f"[green]Article added:[/green] #{art['id']} — {art['title']}")


@kb_group.command("edit")
@click.argument("article_id", type=int)
@click.option("--title", default=None, help="New title.")
@click.option("--tags", default=None, help="New comma-separated tags.")
@click.option("--body", default=None, help="New body text.")
def kb_edit(article_id: int, title: str | None, tags: str | None, body: str | None) -> None:
    """Edit an existing KB article (only fields provided are updated)."""
    from it_helpdesk import kb
    try:
        art = kb.update_article(article_id, title=title, tags=tags, body=body)
    except (KeyError, ValueError) as exc:
        err_console.print(f"Error: {exc}")
        sys.exit(1)
    console.print(f"[green]Article updated:[/green] #{art['id']} — {art['title']}")


@kb_group.command("delete")
@click.argument("article_id", type=int)
@click.confirmation_option(prompt="Are you sure you want to delete this article?")
def kb_delete(article_id: int) -> None:
    """Permanently delete a KB article."""
    from it_helpdesk import kb
    try:
        kb.delete_article(article_id)
    except KeyError as exc:
        err_console.print(str(exc))
        sys.exit(1)
    console.print(f"[yellow]Article #{article_id} deleted.[/yellow]")


def _print_kb_table(articles: list[dict]) -> None:
    t = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    t.add_column("#", justify="right", style="bold cyan", no_wrap=True)
    t.add_column("Title")
    t.add_column("Tags", style="dim")
    t.add_column("Updated")
    for art in articles:
        t.add_row(
            str(art["id"]),
            art["title"],
            art["tags"] or "—",
            art["updated_at"][:10],
        )
    console.print(t)


# ---------------------------------------------------------------------------
# diag group
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# web command
# ---------------------------------------------------------------------------

@main.command("web")
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind address.")
@click.option("--port", default=5000, show_default=True, help="Port number.")
@click.option("--debug", is_flag=True, help="Enable Flask debug mode (auto-reload).")
def web_cmd(host: str, port: int, debug: bool) -> None:
    """Launch the web UI in your browser."""
    from it_helpdesk.web import create_app
    from it_helpdesk.db import init_db
    init_db()
    console.print(f"[bold green]Starting web UI →[/bold green] http://{host}:{port}")
    console.print("[dim]Press Ctrl+C to stop.[/dim]")
    app = create_app()
    app.run(host=host, port=port, debug=debug)


@main.group("diag")
def diag_group() -> None:
    """Network diagnostics: ping, DNS, port check."""


@diag_group.command("ping")
@click.argument("host")
@click.option("--count", "-c", default=4, show_default=True, help="Number of packets.")
def diag_ping(host: str, count: int) -> None:
    """Ping HOST and report packet loss and latency."""
    from it_helpdesk import diagnostics

    with console.status(f"Pinging {host}…"):
        result = diagnostics.ping_host(host, count)

    icon = "[green]PASS[/green]" if result.success else "[red]FAIL[/red]"
    console.rule(f"[bold cyan]Ping — {host}[/bold cyan]  {icon}")
    _kv_table([
        ("Host", result.host),
        ("Packets Sent", str(result.packets_sent)),
        ("Packets Received", str(result.packets_received)),
        ("Packet Loss", f"{result.packets_sent - result.packets_received} lost"),
        ("Avg Latency", f"{result.latency_ms} ms" if result.latency_ms is not None else "N/A"),
        ("Result", Text("Reachable", style="green") if result.success else Text(result.error or "Unreachable", style="red")),
    ])


@diag_group.command("dns")
@click.argument("hostname")
def diag_dns(hostname: str) -> None:
    """Resolve HOSTNAME to IP addresses."""
    from it_helpdesk import diagnostics

    with console.status(f"Resolving {hostname}…"):
        result = diagnostics.resolve_dns(hostname)

    icon = "[green]PASS[/green]" if result.success else "[red]FAIL[/red]"
    console.rule(f"[bold cyan]DNS — {hostname}[/bold cyan]  {icon}")
    if result.success:
        _kv_table([("Hostname", result.hostname)] + [("Address", a) for a in result.addresses])
    else:
        _kv_table([
            ("Hostname", result.hostname),
            ("Error", Text(result.error or "Resolution failed", style="red")),
        ])


@diag_group.command("port")
@click.argument("host")
@click.argument("port", type=int)
@click.option("--timeout", default=5, show_default=True, help="Connection timeout in seconds.")
def diag_port(host: str, port: int, timeout: int) -> None:
    """Check if TCP PORT is open on HOST."""
    from it_helpdesk import diagnostics

    try:
        with console.status(f"Checking {host}:{port}…"):
            result = diagnostics.check_port(host, port, timeout)
    except ValueError as exc:
        err_console.print(f"Error: {exc}")
        sys.exit(1)

    icon = "[green]OPEN[/green]" if result.success else "[red]CLOSED / FILTERED[/red]"
    console.rule(f"[bold cyan]Port Check — {host}:{port}[/bold cyan]  {icon}")
    _kv_table([
        ("Host", result.host),
        ("Port", str(result.port)),
        ("Status", Text("Open", style="green") if result.success else Text("Closed / filtered", style="red")),
        ("Latency", f"{result.latency_ms} ms" if result.latency_ms is not None else "N/A"),
        *([("Error", Text(result.error, style="red"))] if result.error else []),
    ])
