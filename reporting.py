"""Admin reporting for SmartDesk. The screen and CSV use one filtered dataset."""
import csv
from collections import Counter
from datetime import timedelta
from io import StringIO

from flask import Response, abort, render_template, request

PERIODS = {"7": "7 days", "30": "30 days", "90": "90 days", "all": "All time"}
PRIORITIES = ("Critical", "High", "Medium", "Low")


def metrics(rows):
    counts = Counter(r["sla"]["status"] for r in rows)
    met = counts["Met SLA"]
    graded = met + counts["Breached SLA"]
    durations = [r["sla"]["resolution_seconds"] for r in rows
                 if r["sla"]["resolution_seconds"] is not None]
    mean = None
    if durations:
        minutes = round(sum(durations) / len(durations) / 60)
        mean = f"{minutes // 60}h {minutes % 60:02d}m" if minutes else "<1 min"
    closed = sum(r["status"] == "Resolved" for r in rows)
    return dict(total=len(rows), active=len(rows)-closed, resolved=closed,
                overdue=counts["Overdue"], soon=counts["Due Soon"],
                assessed=graded, met=met, measured=len(durations), average=mean,
                compliance=f"{100*met/graded:.1f}%" if graded else None)


def volumes(rows, start, today):
    """Equal-width calendar day groups, including zero-volume intervals."""
    days = Counter(r["local_created"].date() for r in rows if r["local_created"])
    if not days and not start:
        return []
    start = start or min(days)
    span = (today - start).days + 1
    width = max(1, (span + 29) // 30)
    totals = Counter()
    for day, count in days.items():
        totals[(day - start).days // width] += count
    peak = max(totals.values(), default=0) or 1
    bars = []
    for i in range((span + width - 1)//width):
        first = start + timedelta(days=i*width)
        last = first + timedelta(days=min(width-1, (today-first).days))
        label = first.strftime("%d %b %Y")
        if last != first:
            label += " – " + last.strftime("%d %b %Y")
        bars.append(dict(label=label, count=totals[i], pct=100*totals[i]/peak))
    return bars


def csv_text(value):
    # Treat spreadsheet formulas in user-controlled fields as literal text.
    text = str(value or "")
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t","\r","\n")) else text


def export(rows, period):
    buf = StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(["Ticket ID", "Title", "Created (AWST)", "Priority", "Status",
                     "Assignee ID", "Current assignee", "Deadline (AWST)", "Resolved (AWST)",
                     "SLA result", "Resolution seconds"])
    for r in rows:
        sla = r["sla"]
        writer.writerow([r["id"], csv_text(r["title"]), r["created"], csv_text(r["priority"]),
                         csv_text(r["status"]), r["assigned_to"], csv_text(r["agent"]),
                         r["deadline"], r["finished"], sla["status"], sla["resolution_seconds"]])
    return Response("\ufeff"+buf.getvalue(), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="SmartDesk-{period}.csv"'})


def report(db, now, perth, parse_time, ticket_sla, download=False):
    period = request.args.get("period", "all")
    if period not in PERIODS:
        abort(400)
    today = now.astimezone(perth).date()
    start = None if period == "all" else today - timedelta(days=int(period)-1)

    def local(value):
        instant = parse_time(value)
        return instant.astimezone(perth) if instant else None

    def stamp(instant):
        return instant.strftime("%Y-%m-%d %H:%M:%S") if instant else ""

    rows = []
    for record in db.execute("""
        SELECT t.id,t.title,t.priority,t.status,t.assigned_to,t.created_at,t.due_at,
               t.resolved_at,u.name AS agent
        FROM tickets t LEFT JOIN users u ON u.id=t.assigned_to
        ORDER BY t.id DESC
    """):
        r = dict(record)
        created = local(r["created_at"])
        if created and created > now:
            continue
        if start and (not created or created.date() < start):
            continue
        r["agent"] = r["agent"] or "Unassigned"
        r["local_created"] = created
        r["created"] = stamp(created)
        r["deadline"] = stamp(local(r["due_at"]))
        r["finished"] = stamp(local(r["resolved_at"]))
        r["sla"] = ticket_sla(r, now)
        rows.append(r)
    if download:
        return export(rows, period)

    staff = dict(db.execute("SELECT id,name FROM users WHERE role='IT Support' ORDER BY name,id"))
    groups = {uid: [] for uid in staff}
    for r in rows:
        uid = r["assigned_to"]
        staff.setdefault(uid, r["agent"])
        groups.setdefault(uid, []).append(r)
    team = [dict(name=staff[uid], uid=uid, **metrics(group)) for uid, group in groups.items()]
    team.sort(key=lambda item: (item["uid"] is None, -item["active"], item["name"]))
    counts = Counter(r["priority"] for r in rows)
    priority = [(p, counts[p], round(100*counts[p]/len(rows), 1) if rows else 0)
                for p in dict.fromkeys((*PRIORITIES, *counts))]
    return render_template("analytics.html", periods=PERIODS, period=period, stats=metrics(rows),
                           bars=volumes(rows,start,today), team=team, priority=priority,
                           missing=sum(r["local_created"] is None for r in rows),
                           asof=now.astimezone(perth).strftime("%d %b %Y, %H:%M AWST"))
