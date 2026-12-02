"""Private operator summaries and aggregate, credential-free Railway logs."""
import json
from dataclasses import dataclass
from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


def format_time(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z") if value else None


def parse_admin_ids(raw):
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if any(not part.isascii() or not part.isdecimal() or not 0 < int(part) < 2**52 for part in parts):
        raise ValueError("TELEGRAM_ADMIN_IDS must contain positive Telegram user IDs.")
    return frozenset(map(int, parts))


def private_operator(message, allowed_ids):
    sender = getattr(message, "from_user", None)
    return bool(sender and getattr(message.chat, "type", None) == "private" and sender.id in allowed_ids)


@dataclass
class OpsMonitor:
    started: datetime | None = None
    last_cycle: datetime | None = None
    last_success: datetime | None = None
    last_listing: datetime | None = None
    last_delivery: datetime | None = None
    last_admin_test: datetime | None = None
    last_telegram_check: datetime | None = None
    telegram_ok: bool = False
    last_cycle_ok: bool | None = None
    consecutive_errors: int = 0

    def begin(self):
        return dict(searches=0, source_ok=0, source_errors=0, listings=0, sent=0, send_errors=0)

    def finish(self, counters, ok):
        self.last_cycle = utc_now()
        self.last_cycle_ok = ok
        if ok:
            self.last_success = self.last_cycle
            self.consecutive_errors = 0
        else:
            self.consecutive_errors += 1
        self.emit("cycle", **counters)

    def snapshot(self):
        return dict(
            started=format_time(self.started), last_cycle=format_time(self.last_cycle),
            last_success=format_time(self.last_success), last_listing=format_time(self.last_listing),
            last_delivery=format_time(self.last_delivery), last_admin_test=format_time(self.last_admin_test),
            last_telegram_check=format_time(self.last_telegram_check), telegram_ok=self.telegram_ok,
            last_cycle_ok=self.last_cycle_ok, consecutive_errors=self.consecutive_errors,
        )

    def emit(self, event, **info):
        print(json.dumps({"message":"housing_ops " + event, "event":event, **self.snapshot(), **info}), flush=True)

    def healthy(self, interval):
        now = utc_now()
        if not self.started or not self.telegram_ok:
            return False
        return (now - self.last_success).total_seconds() <= 3 * interval if self.last_success else (now - self.started).total_seconds() <= 3 * interval
