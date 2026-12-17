"""Coda dei video già caricati su YouTube come private + publishAt.

Ogni elemento: video_id, date (giorno di pubblicazione), publish_at (ISO 8601 UTC),
tool_domain, tool_name, record (la riga che finirà in history.json alla pubblicazione).
"""
import json
import os
import datetime

QUEUE_FILE = "queue.json"
QUEUE_MAX = 7
LOW_QUEUE_THRESHOLD = 3
SLOTS_UTC = [(12, 0), (20, 0)]        # orari fissi di pubblicazione (UTC)
REVIEW_DAYS = 14                      # controllo umano all'inizio
REVIEW_LEAD_HOURS = 24                # margine per guardare/cancellare il video in Studio
NORMAL_LEAD_HOURS = 2
STUCK_AFTER_HOURS = 3
UTC = datetime.timezone.utc


def utcnow():
    return datetime.datetime.now(UTC)


def iso(dt):
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def load_queue(path=QUEUE_FILE):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                data.setdefault("started_at", None)
                return data
        except Exception:
            pass
    return {"started_at": None, "items": []}


def save_queue(q, path=QUEUE_FILE):
    q["items"].sort(key=lambda i: i["publish_at"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(q, f, indent=2, ensure_ascii=False)


def in_review_period(q, now=None):
    now = now or utcnow()
    if not q.get("started_at"):
        return True
    return now < parse_iso(q["started_at"]) + datetime.timedelta(days=REVIEW_DAYS)


def next_publish_slot(q, now=None):
    """Primo orario fisso libero, dopo il margine di sicurezza e dopo l'ultimo già in coda."""
    now = now or utcnow()
    lead = REVIEW_LEAD_HOURS if in_review_period(q, now) else NORMAL_LEAD_HOURS
    floor = now + datetime.timedelta(hours=lead)
    if q["items"]:
        floor = max(floor, max(parse_iso(i["publish_at"]) for i in q["items"]))
    for offset in range(0, 4):
        day = floor.date() + datetime.timedelta(days=offset)
        for h, m in SLOTS_UTC:
            cand = datetime.datetime(day.year, day.month, day.day, h, m, tzinfo=UTC)
            if cand > floor:
                return cand
    raise RuntimeError("Nessuno slot di pubblicazione trovato")


def add_item(q, video_id, publish_at, tool, record, now=None):
    now = now or utcnow()
    if not q.get("started_at"):
        q["started_at"] = iso(now)
    q["items"].append({
        "video_id": video_id,
        "date": publish_at.strftime("%Y-%m-%d"),
        "publish_at": iso(publish_at),
        "tool_domain": tool.get("tool_domain", ""),
        "tool_name": tool.get("tool_name", ""),
        "record": record,
    })


def reconcile(q, statuses, now=None):
    """statuses: {video_id: privacyStatus}; un id assente = video cancellato.
    Da chiamare solo se la chiamata all'API è riuscita.
    Ritorna (pubblicati, cancellati, bloccati)."""
    now = now or utcnow()
    published, dropped, stuck, keep = [], [], [], []
    for it in q["items"]:
        st = statuses.get(it["video_id"])
        if st == "public":
            published.append(it)
        elif st is None:
            dropped.append(it)
        else:
            if parse_iso(it["publish_at"]) + datetime.timedelta(hours=STUCK_AFTER_HOURS) < now:
                stuck.append(it)
            keep.append(it)
    q["items"] = keep
    return published, dropped, stuck
