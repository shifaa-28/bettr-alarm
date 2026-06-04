"""bettr-alarm CLI entry point."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

import click
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

from alarms import AlarmClock
from utils import (
    format_alarm_table,
    key_listener,
    parse_time,
    play_sound,
    render_run_status,
)

# Short-lived session file so separate CLI invocations (add, then run) share state.
# Deleted when `run` exits — not long-term storage.
SESSION_PATH = Path(".bettr-alarm-session.json")


def _load_clock() -> AlarmClock:
    clock = AlarmClock()
    if not SESSION_PATH.exists():
        return clock
    for item in json.loads(SESSION_PATH.read_text(encoding="utf-8")):
        alarm = clock.add(item["hour"], item["minute"], item["label"])
        alarm.triggered = item["triggered"]
        snooze = item.get("snooze_until")
        if snooze:
            alarm.snooze_until = datetime.fromisoformat(snooze)
    return clock


def _save_clock(clock: AlarmClock) -> None:
    payload = [
        {
            "hour": alarm.hour,
            "minute": alarm.minute,
            "label": alarm.label,
            "triggered": alarm.triggered,
            "snooze_until": alarm.snooze_until.isoformat()
            if alarm.snooze_until
            else None,
        }
        for alarm in clock.list_alarms()
    ]
    SESSION_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _clear_session() -> None:
    SESSION_PATH.unlink(missing_ok=True)


@click.group()
@click.pass_context
def cli(ctx: click.Context) -> None:
    """A simple terminal alarm clock (in-memory; gone when the process exits)."""
    ctx.ensure_object(dict)
    ctx.obj["clock"] = _load_clock()


@cli.command()
@click.argument("time")
@click.option("--label", "-l", default=None, help="Optional name for this alarm.")
@click.pass_context
def add(ctx: click.Context, time: str, label: str | None) -> None:
    """Set an alarm at TIME (e.g. 14:30, 9:5, or 930)."""
    try:
        hour, minute = parse_time(time)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    alarm = ctx.obj["clock"].add(hour, minute, label)
    _save_clock(ctx.obj["clock"])
    click.echo(f"Added {alarm.label} at {alarm.time_str}")


@cli.command("list")
@click.pass_context
def list_alarms(ctx: click.Context) -> None:
    """Show all active alarms."""
    console = Console()
    console.print(format_alarm_table(ctx.obj["clock"]))


@cli.command()
@click.argument("target")
@click.pass_context
def cancel(ctx: click.Context, target: str) -> None:
    """Cancel an alarm by 1-based index or label."""
    try:
        removed = ctx.obj["clock"].cancel(target)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    _save_clock(ctx.obj["clock"])
    click.echo(f"Cancelled {removed.label} ({removed.time_str})")


@cli.command()
@click.pass_context
def run(ctx: click.Context) -> None:
    """Start the alarm loop (polls every second until Ctrl+C)."""
    clock: AlarmClock = ctx.obj["clock"]
    console = Console()

    if not clock.list_alarms():
        console.print(
            "[yellow]No alarms in this session.[/] "
            "Add some first, e.g. [bold]python alarm.py add 14:30[/]"
        )

    console.print(
        "[dim]Ctrl+C to quit. When ringing: [S] snooze 5 min, [D] dismiss.[/]"
    )

    with key_listener() as poll_key:
        with Live(
            render_run_status(clock, [], datetime.now()),
            console=console,
            refresh_per_second=4,
        ) as live:
            try:
                while True:
                    now = datetime.now()
                    due = clock.check_alarms(now)

                    if due:
                        play_sound()
                        key = poll_key()
                        if key is not None:
                            lowered = key.lower()
                            if lowered == "s":
                                for alarm in due:
                                    clock.snooze(alarm)
                                _save_clock(clock)
                            elif lowered == "d":
                                for alarm in list(due):
                                    clock.dismiss(alarm)
                                _save_clock(clock)

                    live.update(render_run_status(clock, due, now))
                    time.sleep(1)
            except KeyboardInterrupt:
                live.update(
                    Panel(
                        Text("Stopped.", style="dim"),
                        border_style="dim",
                        title="status",
                    )
                )
                console.print()
            finally:
                _clear_session()


if __name__ == "__main__":
    cli()
