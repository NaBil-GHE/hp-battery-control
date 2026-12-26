"""Battery history in SQLite, with statistics and export."""

import csv
import io
import os
import sqlite3
from statistics import fmean as mean
from statistics import median

from . import userdata

# Applied in order; PRAGMA user_version records how far a database has got.
MIGRATIONS = [
    """CREATE TABLE samples (
         ts INTEGER NOT NULL, battery TEXT NOT NULL, percent REAL, status TEXT,
         ac INTEGER, power_w REAL, voltage_v REAL, health REAL, temperature_c REAL,
         cycles REAL, PRIMARY KEY (battery, ts))""",
    "CREATE INDEX samples_ts ON samples (ts)",
]
COLUMNS = ("ts", "battery", "percent", "status", "ac", "power_w", "voltage_v",
           "health", "temperature_c", "cycles")
MAX_ROWS = 200_000


def path():
    return userdata.data_dir() / "history.db"


def _open(file):
    db = sqlite3.connect(file, timeout=5)
    try:
        db.execute("PRAGMA journal_mode=WAL")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("history was written by a newer version")
        while version < len(MIGRATIONS):
            with db:
                db.execute("BEGIN IMMEDIATE")
                # Another process may have migrated while this one waited.
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version < len(MIGRATIONS):
                    db.execute(MIGRATIONS[version])
                    version += 1
                    db.execute(f"PRAGMA user_version = {version}")
        db.execute("SELECT ts FROM samples LIMIT 1").fetchall()
    except BaseException:
        db.close()
        raise
    return db


def connect():
    """Open the database. A corrupt one is set aside and a new one started."""
    file = path()
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        return _open(file)
    except sqlite3.OperationalError:
        raise  # Busy, full disk, permissions: not corruption.
    except sqlite3.DatabaseError:
        os.replace(file, file.with_name("history.db.corrupt"))
        for suffix in ("-wal", "-shm"):
            file.with_name(file.name + suffix).unlink(missing_ok=True)
        return _open(file)


def heartbeat(interval):
    """Longest time an unchanged reading goes unrecorded."""
    return max(600, interval * 5)


def gap_limit(interval):
    return heartbeat(interval) + interval * 2


def _signature(row):
    power = row["power_w"]
    return (row["percent"], row["status"], row["ac"],
            None if power is None else round(power), row["health"], row["cycles"])


def record(db, now, batteries, ac, config):
    """Store one sample per battery, skipping readings that did not change."""
    written = 0
    for reading in batteries:
        row = dict(zip(COLUMNS, (
            int(now), reading["name"], reading["capacity_percent"], reading["status"],
            None if ac is None else int(ac), reading["battery_power_w"],
            reading["voltage_v"], reading["health_percent"], reading["temperature_c"],
            reading["cycle_count"])))
        last = db.execute(f"SELECT {','.join(COLUMNS)} FROM samples WHERE battery = ? "
                          "ORDER BY ts DESC LIMIT 1", (row["battery"],)).fetchone()
        if last:
            previous = dict(zip(COLUMNS, last))
            if (_signature(previous) == _signature(row)
                    and row["ts"] - previous["ts"] < heartbeat(config["interval_seconds"])):
                continue
        with db:
            db.execute(f"INSERT OR REPLACE INTO samples VALUES ({','.join('?' * len(COLUMNS))})",
                       tuple(row.values()))
        written += 1
    with db:
        db.execute("DELETE FROM samples WHERE ts < ?", (now - config["retention_days"] * 86400,))
        db.execute("DELETE FROM samples WHERE rowid IN (SELECT rowid FROM samples "
                   "ORDER BY ts DESC LIMIT -1 OFFSET ?)", (MAX_ROWS,))
    return written


def rows(db, since, until=None, battery=None):
    sql, args = f"SELECT {','.join(COLUMNS)} FROM samples WHERE ts >= ?", [since]
    if until is not None:
        sql, args = sql + " AND ts <= ?", args + [until]
    if battery is None:
        first = db.execute("SELECT MIN(battery) FROM samples").fetchone()[0]
        battery = first
    sql, args = sql + " AND battery = ? ORDER BY ts", args + [battery]
    return [dict(zip(COLUMNS, r)) for r in db.execute(sql, args)]


def series(samples, since, until, points, interval):
    """Averaged points for a chart. A None entry marks a stretch with no data."""
    width = max(1, (until - since) / max(1, points))
    groups, previous = [], None
    for sample in samples:
        gap = previous is not None and sample["ts"] - previous > gap_limit(interval)
        bucket = int((sample["ts"] - since) / width)
        if gap:
            groups.append(None)
        if gap or not groups or groups[-1][0] != bucket:
            groups.append((bucket, []))
        groups[-1][1].append(sample)
        previous = sample["ts"]
    out = []
    for group in groups:
        if group is None:
            out.append(None)
            continue
        point = {"ts": round(mean(s["ts"] for s in group[1]))}
        for key in ("percent", "power_w", "health", "temperature_c"):
            values = [s[key] for s in group[1] if s[key] is not None]
            point[key] = round(mean(values), 2) if values else None
        out.append(point)
    return out


def sessions(samples, interval):
    """Unbroken runs of charging or discharging."""
    out, run = [], []

    def close():
        if len(run) > 1:
            power = [abs(s["power_w"]) for s in run if s["power_w"] is not None]
            out.append({"kind": run[0]["status"], "start": run[0]["ts"], "end": run[-1]["ts"],
                        "seconds": run[-1]["ts"] - run[0]["ts"],
                        "start_percent": run[0]["percent"], "end_percent": run[-1]["percent"],
                        "average_w": round(mean(power), 2) if power else None})
        run.clear()

    for sample in samples:
        if run and (sample["status"] != run[0]["status"]
                    or sample["ts"] - run[-1]["ts"] > gap_limit(interval)):
            close()
        if sample["status"] in ("Charging", "Discharging"):
            run.append(sample)
    close()
    return out


def statistics(samples, interval):
    """Only what was observed. None means there is not enough data."""
    found = sessions(samples, interval)

    def rate(status):
        values = [abs(s["power_w"]) for s in samples
                  if s["status"] == status and s["power_w"] is not None]
        return round(mean(values), 2) if values else None

    seconds = drop = 0
    for s in found:
        if s["kind"] == "Discharging" and None not in (s["start_percent"], s["end_percent"]):
            seconds += s["seconds"]
            drop += max(0, s["start_percent"] - s["end_percent"])
    charging = [s["seconds"] for s in found if s["kind"] == "Charging"]
    days = {}
    for s in samples:
        if s["health"] is not None:
            days.setdefault(s["ts"] // 86400, []).append(s["health"])
    trend = [{"ts": day * 86400, "health": round(median(v), 1)} for day, v in sorted(days.items())]
    return {
        "samples": len(samples),
        "average_discharge_w": rate("Discharging"),
        "average_charge_w": rate("Charging"),
        # Scaled from at least 10 points of observed discharge.
        "observed_full_runtime_min": round(seconds / drop * 100 / 60) if drop >= 10 else None,
        "average_charge_session_min": round(mean(charging) / 60) if charging else None,
        "health_trend": trend,
        "sessions": found[-20:],
    }


def to_csv(samples):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(samples)
    return out.getvalue()
