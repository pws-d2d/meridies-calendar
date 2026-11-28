#!/usr/bin/env python3
"""Merge the per-event iCal files on meridies.org into one subscribable feed."""
import datetime as dt
import html
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = "https://meridies.org"
LIST_URL = BASE + "/events/?view=list&per_page=-1"   # the site's "All events" option
OUTPUT = Path("public/meridies.ics")
USER_AGENT = "meridies-calendar-sync (personal calendar feed)"
TEXT_PROPS = {"SUMMARY", "DESCRIPTION", "LOCATION"}
PROPS = ["UID", "DTSTAMP", "DTSTART", "DTEND", "SUMMARY", "DESCRIPTION", "LOCATION", "URL"]
PROP_LINE = re.compile(r"^([A-Z][A-Z-]*)((?:;[^:]*)?):(.*)$")


def fetch(url, attempts=3):
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except OSError as exc:
            if attempt == attempts:
                raise RuntimeError(f"Could not fetch {url}: {exc}") from exc
            time.sleep(5 * attempt)


def event_ids(page):
    ids = list(dict.fromkeys(re.findall(r"nuevent_ical=(\d+)", page)))
    total = re.search(r"Showing\s+\d+\s+to\s+\d+\s+of\s+(\d+)\s+events", page)
    if not ids:
        raise RuntimeError("No events found; the site layout may have changed.")
    if total and len(ids) < int(total.group(1)):
        raise RuntimeError(f"Found {len(ids)} of {total.group(1)} events; refusing to publish a partial feed.")
    return ids


def parse_events(text):
    """Return a list of {PROP: (params, raw_value)} for each VEVENT."""
    lines = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if line[:1] in (" ", "\t") and lines:           # standard folded line
            lines[-1] += line[1:]
        elif PROP_LINE.match(line) or not lines:
            lines.append(line)
        elif line:                                      # unescaped newline inside a value
            lines[-1] += "\\n" + line
    events, current = [], None
    for line in lines:
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            events.append(current)
            current = None
        elif current is not None:
            m = PROP_LINE.match(line)
            if m and m.group(1) in PROPS:
                current[m.group(1)] = (m.group(2), m.group(3))
    return events


def unescape(value):
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def escape(value):
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    for old, new in (("\\", "\\\\"), (";", "\\;"), (",", "\\,"), ("\n", "\\n")):
        value = value.replace(old, new)
    return value


def clean(event):
    """Decode HTML entities and apply proper iCal escaping."""
    out = dict(event)
    for name in TEXT_PROPS & out.keys():
        params, value = out[name]
        out[name] = (params, escape(html.unescape(unescape(value)).strip()))
    return out


def fold(line):
    """Fold to at most 75 bytes per line without splitting a character."""
    parts, buf, size = [], "", 0
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > 75:
            parts.append(buf)
            buf, size = " ", 1
        buf += ch
        size += width
    return "\r\n".join(parts + [buf])


def end_date(event):
    value = (event.get("DTEND") or event["DTSTART"])[1]
    return dt.datetime.strptime(value[:8], "%Y%m%d").date()


def merge(previous, current, today):
    """Current listings win. Past events are kept; future events no longer listed are dropped."""
    merged = {e["UID"][1]: e for e in previous if end_date(e) <= today}
    old = {e["UID"][1]: e for e in previous}
    for event in current:
        uid = event["UID"][1]
        before = old.get(uid)
        # The site stamps DTSTAMP at download time; keep ours unless the event changed.
        if before and {k: v for k, v in before.items() if k != "DTSTAMP"} == \
                      {k: v for k, v in event.items() if k != "DTSTAMP"}:
            event = before
        merged[uid] = event
    return sorted(merged.values(), key=lambda e: (e["DTSTART"][1], e["UID"][1]))


def render(events):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//meridies-calendar-sync//EN",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Meridies Events"]
    for event in events:
        lines.append("BEGIN:VEVENT")
        lines += [f"{n}{event[n][0]}:{event[n][1]}" for n in PROPS if n in event]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "".join(fold(line) + "\r\n" for line in lines)


def main():
    current = []
    for event_id in event_ids(fetch(LIST_URL)):
        found = parse_events(fetch(f"{BASE}/?nuevent_ical={event_id}"))
        if not found or any(not {"UID", "DTSTART", "SUMMARY"} <= e.keys() for e in found):
            raise RuntimeError(f"Event {event_id} returned unusable data.")
        current += [clean(e) for e in found]
        time.sleep(1)                                   # be gentle with the site
    previous = parse_events(OUTPUT.read_bytes().decode("utf-8")) if OUTPUT.exists() else []
    events = merge(previous, current, dt.date.today())
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(render(events).encode("utf-8"))
    print(f"Wrote {len(events)} events ({len(current)} currently listed) to {OUTPUT}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        sys.exit(f"ERROR: {exc}")
