"""Offline case construction from ordered, pseudonymous audit records."""

import math
from collections import defaultdict, deque
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

Token = Annotated[str, Field(pattern=r"^[a-zA-Z0-9._-]{1,48}$")]
LIMIT = 2000
WINDOW = 300
MIN_HISTORY = 8


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: Token
    timestamp: str = Field(
        pattern=r"^20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
    )
    account: Token
    device: Token
    action: Literal[
        "login_failed", "login_success", "role_granted", "export", "session_end"
    ]
    size_kib: int = Field(default=0, ge=0, le=1000000000)

    @property
    def seconds(self):
        return int(
            datetime.strptime(self.timestamp, "%Y-%m-%dT%H:%M:%SZ")
            .replace(tzinfo=UTC)
            .timestamp()
        )

    @model_validator(mode="after")
    def check(self):
        _ = self.seconds
        if (self.action == "export") != (self.size_kib > 0):
            raise ValueError("Only exports require a positive size_kib.")
        return self


def parse(text):
    unique = {}
    skipped = 0
    count = 0
    for line_no, line in enumerate(text.removeprefix("\ufeff").splitlines(), 1):
        if not line.strip():
            continue
        count += 1
        if count > LIMIT:
            raise ValueError(f"Limit is {LIMIT} records.")
        try:
            e = Event.model_validate_json(line)
        except ValidationError as exc:
            err = exc.errors(include_input=False)[0]
            key = err["loc"][0] if err["loc"] else "record"
            raise ValueError(
                f"Line {line_no} · invalid {str(key)[:48]}. Check the example format."
            ) from exc
        if e.id in unique:
            if unique[e.id] != e:
                raise ValueError(f"Line {line_no} · conflicting event ID {e.id}.")
            skipped += 1
        else:
            unique[e.id] = e
    if not unique:
        raise ValueError("Provide at least one JSON line.")
    return sorted(unique.values(), key=lambda e: e.timestamp), skipped


def neighbors(event, history):
    """Third-neighbor log distance, fitted only on earlier events in the stream."""
    if len(history) < MIN_HISTORY:
        return None
    ranked = sorted(
        (abs(math.log2(event.size_kib / r.size_kib)), i, r)
        for i, r in enumerate(history)
    )
    distance = ranked[2][0]
    if distance >= 2 and event.size_kib > max(r.size_kib for r in history):
        return distance, [r[2] for r in ranked[:3]]
    return None


def analyze(text):
    events, duplicates = parse(text)
    cases = []
    failures = defaultdict(deque)
    exports = defaultdict(lambda: deque(maxlen=30))
    recent = {}

    def add(rule, level, title, reason, check, rows):
        last = rows[-1]
        cases.append(
            {
                "id": rule + "-" + last.id,
                "rule": rule,
                "severity": level,
                "account": last.account,
                "title": title,
                "time": last.timestamp,
                "reason": reason,
                "check": check,
                "evidence": [e.model_dump() for e in rows],
            }
        )

    for e in events:
        key = (e.account, e.device)
        q = failures[key]
        while q and e.seconds - q[0].seconds > WINDOW:
            q.popleft()
        if e.action == "login_failed":
            q.append(e)
        if e.action == "login_success":
            recent.pop(key, None)
            if len(q) >= 3:
                rows = list(q)[-5:] + [e]
                recent[key] = rows
                add(
                    "AUTH",
                    "Medium",
                    "Sign-in after failures",
                    f"{len(q)} failed sign-ins in the preceding five minutes on {e.device}, then a success. Showing up to five failures.",
                    "Confirm the sign-in with the account owner and compare device records.",
                    rows,
                )
            q.clear()
        if e.action == "session_end":
            recent.pop(key, None)
            q.clear()
        if e.action == "role_granted":
            chain = recent.get(key)
            if chain and e.seconds - chain[-1].seconds <= 600:
                add(
                    "ROLE",
                    "High",
                    "Role change after flagged sign-in",
                    f"A role was granted on {e.device} within ten minutes of a flagged sign-in.",
                    "Compare the role change with the approved access request and reviewer record.",
                    chain + [e],
                )
            else:
                add(
                    "CHANGE",
                    "Low",
                    "Role change to verify",
                    f"A role grant was recorded on {e.device}. No linked sign-in alert in this window.",
                    "Check the change record and approval owner.",
                    [e],
                )
        if e.action == "export":
            history = exports[e.account]
            result = neighbors(e, history)
            if result:
                distance, closest = result
                add(
                    "SIZE",
                    "Medium",
                    "Unusual export volume",
                    f"{e.size_kib:,} KiB exceeds the previous {len(history)} exports. Distance to the third nearest size is {distance:.2f} on a log₂ scale. Showing the three nearest examples.",
                    "Check the scheduled reporting calendar and the data owner's approval.",
                    sorted(closest, key=lambda r: r.timestamp) + [e],
                )
            history.append(e)
    cases.sort(key=lambda c: c["time"], reverse=True)
    cases.sort(key=lambda c: ["High", "Medium", "Low"].index(c["severity"]))
    return {
        "count": len(events),
        "duplicates": duplicates,
        "accounts": len({e.account for e in events}),
        "start": events[0].timestamp,
        "end": events[-1].timestamp,
        "cases": cases,
    }
