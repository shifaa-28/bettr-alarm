"""In-memory alarm registry and firing logic for one CLI session."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

SNOOZE_MINUTES = 5


@dataclass
class Alarm:
    hour: int
    minute: int
    label: str
    triggered: bool = field(default=False, compare=False)
    snooze_until: datetime | None = field(default=None, compare=False)

    @property
    def time_str(self) -> str:
        return f"{self.hour:02d}:{self.minute:02d}"


class AlarmClock:
    """Holds active alarms; nothing is persisted after the process exits."""

    def __init__(self) -> None:
        self._alarms: list[Alarm] = []

    def add(self, hour: int, minute: int, label: str | None = None) -> Alarm:
        if label is None:
            label = f"alarm-{len(self._alarms) + 1}"
        alarm = Alarm(hour=hour, minute=minute, label=label)
        self._alarms.append(alarm)
        return alarm

    def list_alarms(self) -> list[Alarm]:
        return list(self._alarms)

    def cancel(self, target: str) -> Alarm:
        """Remove an alarm by 1-based index or label. Returns the removed alarm."""
        alarm = self._find(target)
        self._alarms.remove(alarm)
        return alarm

    def snooze(self, alarm: Alarm) -> None:
        if alarm not in self._alarms:
            raise ValueError("alarm not found")
        alarm.triggered = False
        alarm.snooze_until = datetime.now().replace(microsecond=0) + timedelta(
            minutes=SNOOZE_MINUTES
        )

    def dismiss(self, alarm: Alarm) -> None:
        """Stop ringing and remove this alarm (one-shot; no repeat tomorrow)."""
        if alarm not in self._alarms:
            raise ValueError("alarm not found")
        self._alarms.remove(alarm)

    def check_alarms(self, now: datetime | None = None) -> list[Alarm]:
        """
        Return alarms that should be ringing right now.

        - Fires when the clock reaches the scheduled hour:minute.
        - Keeps returning triggered alarms every poll until snooze or dismiss.
        - After snooze, stays quiet until snooze_until, then rings again.
        """
        if now is None:
            now = datetime.now().replace(microsecond=0)
        else:
            now = now.replace(microsecond=0)

        due: list[Alarm] = []
        for alarm in self._alarms:
            if alarm.snooze_until is not None:
                if now < alarm.snooze_until:
                    continue
                alarm.snooze_until = None
                alarm.triggered = True
                due.append(alarm)
                continue

            if alarm.triggered:
                due.append(alarm)
                continue

            if now.hour == alarm.hour and now.minute == alarm.minute:
                alarm.triggered = True
                due.append(alarm)

        return due

    def _find(self, target: str) -> Alarm:
        text = target.strip()
        if not text:
            raise ValueError("no alarm matched; use a label or 1-based index")

        if text.isdigit():
            index = int(text)
            if index < 1 or index > len(self._alarms):
                raise ValueError(
                    f"no alarm at index {index}; valid range is 1–{len(self._alarms)}"
                )
            return self._alarms[index - 1]

        matches = [a for a in self._alarms if a.label == text]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(f"multiple alarms labeled {text!r}")
        raise ValueError(f"no alarm labeled {text!r}")
