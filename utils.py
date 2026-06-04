"""Shared helpers for bettr-alarm (time parsing, sound, display)."""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from collections.abc import Callable, Iterator
from datetime import datetime

from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from alarms import Alarm, AlarmClock

PARSE_ERROR = "couldn't parse that, try HH:MM like 14:30"


def parse_time(raw: str) -> tuple[int, int]:
    """
    Parse a forgiving alarm time into (hour, minute) in 24-hour form.

    Accepts:
      - HH:MM or H:MM with optional single-digit parts (e.g. "9:5" -> 09:05)
      - Compact digits without a colon: "930" -> 09:30, "1430" -> 14:30
      - Hour only: "9" or "14" -> that hour at :00

    Raises ValueError with a clear message when the input cannot be understood.
    """
    text = raw.strip()
    if not text:
        raise ValueError(PARSE_ERROR)

    hour: int
    minute: int

    if ":" in text:
        parts = text.split(":")
        if len(parts) != 2 or not all(p.strip().isdigit() for p in parts):
            raise ValueError(PARSE_ERROR)
        hour_str, minute_str = (p.strip() for p in parts)
        if not hour_str or not minute_str:
            raise ValueError(PARSE_ERROR)
        hour, minute = int(hour_str), int(minute_str)
    elif text.isdigit():
        length = len(text)
        if length <= 2:
            hour, minute = int(text), 0
        elif length == 3:
            hour, minute = int(text[0]), int(text[1:])
        elif length == 4:
            hour, minute = int(text[:2]), int(text[2:])
        else:
            raise ValueError(PARSE_ERROR)
    else:
        raise ValueError(PARSE_ERROR)

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(PARSE_ERROR)

    return hour, minute


def play_sound() -> None:
    """Play a short alert; on Windows uses built-in winsound (no extra installs)."""
    if sys.platform == "win32":
        import winsound

        for _ in range(3):
            winsound.Beep(1000, 500)
        return
    if sys.platform == "darwin":
        os.system(
            "afplay /System/Library/Sounds/Ping.aiff 2>/dev/null "
            "|| afplay /System/Library/Sounds/Glass.aiff 2>/dev/null"
        )
    elif sys.platform.startswith("linux"):
        os.system(
            "paplay /usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga "
            "2>/dev/null || paplay /usr/share/sounds/freedesktop/stereo/complete.oga "
            "2>/dev/null"
        )
    else:
        print("\a", end="", flush=True)


@contextmanager
def key_listener() -> Iterator[Callable[[], str | None]]:
    """
    Yield a non-blocking key poll function for the run loop.

    On Windows uses msvcrt; on Unix TTYs uses cbreak + select.
    Yields a no-op poll when stdin is not interactive.
    """
    if sys.platform == "win32":
        import msvcrt

        def poll() -> str | None:
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                return ch if isinstance(ch, str) else ch.decode(errors="replace")
            return None

        yield poll
        return

    if not sys.stdin.isatty():
        yield lambda: None
        return

    import select
    import termios
    import tty

    old = termios.tcgetattr(sys.stdin)
    tty.setcbreak(sys.stdin.fileno())
    try:

        def poll() -> str | None:
            ready, _, _ = select.select([sys.stdin], [], [], 0)
            if ready:
                return sys.stdin.read(1)
            return None

        yield poll
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)


def format_alarm_table(clock: AlarmClock) -> RenderableType:
    """Build a rich table of active alarms (1-based index)."""
    alarms = clock.list_alarms()
    if not alarms:
        return Text("No active alarms.", style="dim")

    table = Table(show_header=True, header_style="bold")
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Time", style="green")
    table.add_column("Label")
    table.add_column("Status", style="dim")

    for index, alarm in enumerate(alarms, start=1):
        if alarm.snooze_until is not None:
            status = f"snoozed until {alarm.snooze_until:%H:%M:%S}"
        elif alarm.triggered:
            status = "ringing"
        else:
            status = "waiting"
        table.add_row(str(index), alarm.time_str, alarm.label, status)

    return table


def render_run_status(
    clock: AlarmClock, due: list[Alarm], now: datetime
) -> RenderableType:
    """Live status panel for the run loop."""
    clock_text = Text(now.strftime("%H:%M:%S"), style="bold white")
    header = Text.assemble(("bettr-alarm  ", "bold cyan"), clock_text)

    if due:
        lines = [
            Text("RINGING", style="bold red reverse"),
            Text("Press [S] snooze (5 min)  ·  [D] dismiss", style="yellow"),
        ]
        for alarm in due:
            lines.append(Text(f"  • {alarm.label} ({alarm.time_str})", style="red"))
        body = Group(*lines)
        border_style = "red"
    else:
        alarms = clock.list_alarms()
        count = len(alarms)
        if count == 0:
            body = Text("Waiting — no alarms set.", style="dim")
        else:
            body = Text(
                f"Waiting — {count} alarm{'s' if count != 1 else ''} armed",
                style="green",
            )
        border_style = "green"

    return Panel(Group(header, body), border_style=border_style, title="status")
