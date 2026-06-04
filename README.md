# bettr-alarm

A Python CLI alarm clock built as a take-home assignment for Bettr's Senior Software Engineer role.

## Install

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Add an alarm
python alarm.py add 14:30
python alarm.py add 9:00 --label "standup"

# List active alarms
python alarm.py list

# Cancel by index or label
python alarm.py cancel 1
python alarm.py cancel "standup"

# Start the alarm loop
python alarm.py run
# While ringing: S to snooze 5 min, D to dismiss, Ctrl+C to quit
```

## Requirements Refinement

Before writing any code I used Claude as a thought partner to pressure test what an alarm clock actually needs to do. The question I started with was — what's the minimum behavior that, if missing, makes it not an alarm clock?

I landed on: it has to ring at a scheduled time, keep ringing until you do something about it, and not crash if you mistype the time. Everything else is negotiable.

What I kept: set alarm by HH:MM, optional label, multiple alarms at once, snooze for 5 minutes, dismiss, list active alarms, cancel by label or index, forgiving time input (930 works, 9:5 works).

What I cut and why:
- Recurring alarms — needs a scheduler, that's a different problem entirely
- Timezones — adds complexity with no real value for a single-user CLI tool
- Persistent storage — alarms survive until you quit, that's fine for this scope
- AM/PM parsing — 24 hour only keeps the input logic simple and unambiguous

## Architecture Decisions

The main decision was polling loop vs threading. Threading sounds more "correct" but it means shared state, locks, and race conditions — real sources of bugs. For a CLI tool with one user checking every second, a simple while loop with time.sleep(1) is not a compromise, it's the right call. Less code, easier to reason about, nothing subtle to go wrong.

For time input I went with a forgiving parser — 930 becomes 9:30, 9:5 becomes 9:05 — but if it genuinely can't understand the input it fails loudly with a clear message instead of guessing wrong silently. Guided, not punished.

If I had more time I'd add JSON-based persistent storage so alarms survive a restart, and proper test coverage on the time parser edge cases.