"""Ricette: passaggi riusciti per sito, con sospensione dopo 2 fallimenti reali consecutivi.

Fallimenti 'infra' (timeout di rete/Chrome, errori di Gemini) e 'skip' (input mancanti
sul nostro lato) NON contano. Solo 'real' (sito rotto, nessuna prova di successo, ecc.).
"""
import json
import os
import difflib
import datetime

RECIPES_FILE = "recipes.json"
MAX_REAL_FAILURES = 2
SUSPEND_DAYS = 21
UTC = datetime.timezone.utc

INFRA_PATTERNS = (
    "timeout", "timed out", "net::err", "err_connection", "err_name_not_resolved", "err_internet",
    "chrome not reachable", "disconnected", "session deleted", "invalid session id",
    "target window already closed", "unable to receive message from renderer", "devtoolsactiveport",
    "connection refused", "connection reset", "max retries exceeded", "429", "503", "quota",
)


def _now():
    return datetime.datetime.now(UTC)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def classify_error(err):
    text = f"{type(err).__name__} {err}".lower()
    return "infra" if any(p in text for p in INFRA_PATTERNS) else "real"


def load_recipes(path=RECIPES_FILE):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("sites"), dict):
                return data
        except Exception:
            pass
    return {"sites": {}}


def save_recipes(recipes, path=RECIPES_FILE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(recipes, f, indent=2, ensure_ascii=False)


def site_key(tool):
    return (tool.get("tool_domain") or "").lower().strip()


def is_suspended(site, now=None):
    until = (site or {}).get("suspended_until")
    return bool(until) and _parse(until) > (now or _now())


def suspended_domains(recipes, now=None):
    return [d for d, s in recipes["sites"].items() if is_suspended(s, now)]


def usable_recipe(recipes, tool):
    """Lista di round (ogni round = lista di passi), oppure None."""
    site = recipes["sites"].get(site_key(tool))
    if site and site.get("rounds") and not is_suspended(site):
        return site["rounds"]
    return None


def record_success(recipes, tool, rounds):
    if not rounds:
        return
    site = recipes["sites"].setdefault(site_key(tool), {"successes": 0, "real_failures": 0, "infra_failures": 0})
    site.update({"rounds": rounds, "real_failures": 0, "suspended_until": None,
                 "last_ok": _iso(_now()), "tool_url": tool.get("tool_url", "")})
    site["successes"] = site.get("successes", 0) + 1


def record_failure(recipes, tool, kind, reason=""):
    """kind: 'real' | 'infra' | 'skip'. Ritorna True se il sito è stato appena sospeso."""
    if kind == "skip":
        return False
    site = recipes["sites"].setdefault(site_key(tool), {"successes": 0, "real_failures": 0, "infra_failures": 0})
    site["last_fail"] = _iso(_now())
    site["last_reason"] = (reason or "")[:200]
    if kind == "infra":
        site["infra_failures"] = site.get("infra_failures", 0) + 1
        return False
    site["real_failures"] = site.get("real_failures", 0) + 1
    if site["real_failures"] >= MAX_REAL_FAILURES and not is_suspended(site):
        site["suspended_until"] = _iso(_now() + datetime.timedelta(days=SUSPEND_DAYS))
        return True
    return False


def describe_element(el):
    return {"tag": el.get("tag", ""), "type": el.get("type", ""),
            "text": (el.get("text") or "").strip().lower(), "accept": el.get("accept", "")}


def find_element(dom_map, desc, min_score=3.0):
    """Ritrova nella pagina attuale l'elemento descritto da un passo della ricetta."""
    best, best_score = None, 0.0
    for el in dom_map:
        if el.get("tag") != desc.get("tag"):
            continue
        score = 1.0
        if desc.get("type") and el.get("type") == desc["type"]:
            score += 2
        if desc.get("accept") and el.get("accept") == desc["accept"]:
            score += 3
        want, have = desc.get("text", ""), (el.get("text") or "").strip().lower()
        if want and have:
            score += 4 if want == have else 3 * difflib.SequenceMatcher(None, want, have).ratio()
        elif not want and not have:
            score += 1
        if score > best_score:
            best, best_score = el, score
    return best if best_score >= min_score else None
