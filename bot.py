import os
import re
import html
import time
import random
import datetime
import subprocess
import json
import sys
import traceback
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import video_queue as vq
import recipes as rcp
import notify

try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
YT_CLIENT_ID = os.getenv("YT_CLIENT_ID")
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN")

TOOLS_FILE = "tools.json"
HISTORY_FILE = "history.json"
BEACONS_FILE = "beacons_links.md"
HTML_PAGE_FILE = "index.html"

HOOK_ANGLES = [
    {"id": "money_saver", "name": "Free Alternative",
     "prompt": "Open with the job people usually pay software for ONLY if this tool is a genuine free alternative to a well-known paid product; otherwise open with the everyday problem it solves."},
    {"id": "before_after", "name": "Instant Transformation",
     "prompt": "Open with the concrete starting situation (the messy input) and promise the finished result in one short sentence."},
    {"id": "hidden_gem", "name": "Useful Find",
     "prompt": "Open by naming the specific problem and saying you found a tool for exactly that. Sound like a real tech creator sharing a useful find, no hype."},
    {"id": "time_hack", "name": "Quick Win",
     "prompt": "Open with the annoying task people waste time on, then say this tool handles it in seconds."},
]

OUTRO_ANGLES = [
    "End with a short, specific question about the viewer's own use case.",
    "End on the visible result, with no call to action.",
    "End by naming who would use this tool most, in one short sentence.",
]

VOICES = [
    {"voice": "en-US-AndrewMultilingualNeural", "accent_ass": "&H0000FFFF&", "badge": "yellow"},
    {"voice": "en-US-BrianMultilingualNeural", "accent_ass": "&H00FFFF00&", "badge": "cyan"},
    {"voice": "en-US-EmmaMultilingualNeural", "accent_ass": "&H0066FF66&", "badge": "0x66FF66"}
]

MAX_PER_RUN = int(os.getenv("MAX_PER_RUN", "2"))
MIN_FINAL, MAX_FINAL = 8.0, 25.0   # durata finale del video, dettata dalle azioni reali
BLOCKED_DOMAINS = ["12ft.io", "12ft.dev", "12ft.ink"]   # bypass paywall e simili: mai

AUDIT_PATTERN = re.compile(
    r"accessib|wcag|webaim|\baudit|lighthouse|page ?speed|core web vitals|seo (audit|analy|check|score)|security (scan|check)|vulnerab|penetration", re.I)

def is_audit_tool(tool):
    """Tool di diagnosi tecnica: il risultato non si capisce a colpo d'occhio in uno Short."""
    text = f"{tool.get('tool_name', '')} {tool.get('tool_domain', '')} {tool.get('real_use', '')}"
    return bool(AUDIT_PATTERN.search(text))

def is_blocked(domain):
    d = (domain or "").lower()
    return any(b in d for b in BLOCKED_DOMAINS)

# --- Rifiuti (video cancellati in Studio) e tipi di tool -------------------------------
TOOL_TYPES = ["file converter", "image editor", "pdf tool", "text tool", "media editor", "generator",
              "calculator", "design canvas", "developer tool", "audit checker", "productivity", "other"]
REJECTED_FILE = "rejected.json"
REJECT_SUSPEND_DAYS = {"unset": 90, "tool": 90, "demo": 14}   # "reason" modificabile a mano in rejected.json
TYPE_PROMOTE_MIN = 2      # cancellazioni dello stesso tool_type per finire nel prompt come "evita se simili"
PROMPT_RECENT_CASES = 5   # casi singoli recenti mostrati a Gemini

def normalize_tool_type(tool):
    """Etichetta canonica: solo valori di TOOL_TYPES. Se manca o è fuori lista: 'audit checker' se il filtro lo riconosce, altrimenti 'other'."""
    t = " ".join(re.sub(r"[^a-z ]", " ", str(tool.get("tool_type") or "").lower()).split())
    if t in TOOL_TYPES:
        return t
    return "audit checker" if is_audit_tool(tool) else "other"

def load_rejected():
    if os.path.exists(REJECTED_FILE):
        try:
            with open(REJECTED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
        except Exception as e:
            print(f"rejected.json non leggibile: {e}")
    return []

def save_rejected(entries):
    with open(REJECTED_FILE, "w", encoding="utf-8") as f:
        json.dump(entries[-200:], f, indent=2, ensure_ascii=False)

def record_rejection(item):
    """Video sparito da YouTube (cancellato in Studio): salva dominio, nome, uso, tipo e punteggio presi dalla coda."""
    rec = item.get("record") or {}
    entries = load_rejected()
    if any(e.get("video_id") == item.get("video_id") for e in entries):
        return
    entries.append({
        "date": datetime.date.today().isoformat(),
        "video_id": item.get("video_id", ""),
        "tool_domain": item.get("tool_domain") or rec.get("tool_domain", ""),
        "tool_name": rec.get("tool_name", ""),
        "real_use": rec.get("topic_angle", ""),
        "tool_type": rec.get("tool_type") or "other",
        "viewer_value": rec.get("viewer_value"),
        "reason": "unset",   # a mano: "tool" (tool sbagliato) oppure "demo" (demo venuta male)
    })
    save_rejected(entries)
    print(f"Rifiuto registrato: {entries[-1]['tool_domain']} ({entries[-1]['tool_type']}, viewer_value={entries[-1]['viewer_value']}).")

def _rejection_active(e):
    days = REJECT_SUSPEND_DAYS.get(e.get("reason") or "unset", 90)
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(e.get("date", ""))).days < days
    except Exception:
        return True

def rejected_domains():
    return [e["tool_domain"] for e in load_rejected() if e.get("tool_domain") and _rejection_active(e)]

def rejected_guidance():
    """Testo per il prompt di scoperta: tipi promossi (>=2 cancellazioni o reason 'tool') + ultimi casi singoli. Tono di guida, non divieto."""
    entries = [e for e in load_rejected() if e.get("reason") != "demo"]
    if not entries:
        return ""
    counts, marked = {}, set()
    for e in entries:
        t = e.get("tool_type") or "other"
        if t == "other":
            continue
        counts[t] = counts.get(t, 0) + 1
        if e.get("reason") == "tool":
            marked.add(t)
    types = [f"{t} (x{n})" for t, n in sorted(counts.items(), key=lambda x: -x[1]) if n >= TYPE_PROMOTE_MIN or t in marked]
    singles = [f"{e.get('tool_name', '')} - {e.get('real_use', '')}"[:90] for e in entries[-PROMPT_RECENT_CASES:]]
    txt = "The channel owner deleted some earlier videos; treat this as soft guidance, not an absolute ban. "
    if types:
        txt += f"Avoid tools of these types if similar: {', '.join(types)}. "
    txt += f"Recently rejected examples (avoid similar ones): {json.dumps(singles, ensure_ascii=False)}. "
    return txt

MUSIC_DIR = "music"  # metti qui brani con licenza che consente l'uso (mp3, wav, m4a)

def load_verified_tools():
    if not os.path.exists(TOOLS_FILE):
        return []
    with open(TOOLS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []

VERIFIED_TOOLS = load_verified_tools()

def get_youtube_service():
    creds = Credentials(
        token=None,
        refresh_token=YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YT_CLIENT_ID,
        client_secret=YT_CLIENT_SECRET,
        scopes=[
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.readonly"
        ]
    )
    return build("youtube", "v3", credentials=creds)

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []

def update_public_pages(history_list):
    md_lines = ["# DailyWebShortcuts — All Featured Tools", ""]
    cards_html = []

    for item in reversed(history_list[-300:]):
        tool = item.get("tool_name", "Web Tool")
        domain = item.get("tool_domain", "")
        url = item.get("tool_url") or (f"https://{domain}" if domain else "https://google.com")
        angle = item.get("topic_angle", "Free Productivity Web Tool").title()
        label = item.get("beacons_label") or f"{tool} — {angle}"
        date_str = item.get("date", "")
        vid = item.get("video_id", "")
        yt_link = f"https://youtube.com/shorts/{vid}" if vid else ""

        md_lines.append(f"- **{label}**: {url}")
        safe_label = html.escape(label)
        safe_url = html.escape(url, quote=True)
        safe_domain = html.escape(domain or url.replace("https://", ""))
        safe_date = html.escape(date_str)
        short_btn = f'<a class="short-link" href="{html.escape(yt_link, quote=True)}" target="_blank" rel="noopener">Watch Short</a>' if yt_link else ""

        cards_html.append(f"""
        <div class="card" data-search="{html.escape((label + ' ' + domain).lower(), quote=True)}">
          <a class="main-btn" href="{safe_url}" target="_blank" rel="noopener">
            <span class="btn-title">{safe_label}</span>
            <span class="btn-domain">{safe_domain} ↗</span>
          </a>
          <div class="card-meta"><span>Added {safe_date}</span>{short_btn}</div>
        </div>""")

    with open(BEACONS_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    page_template = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>@DailyWebShortcuts — Free AI Tools & Websites</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { background: #090d16; color: #f8fafc; min-height: 100vh; padding: 28px 16px 60px; display: flex; justify-content: center; }
    .container { width: 100%; max-width: 540px; }
    .header { text-align: center; margin-bottom: 22px; }
    .badge { display: inline-block; background: rgba(56, 189, 248, 0.15); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.35); padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; margin-bottom: 10px; }
    h1 { font-size: 24px; font-weight: 800; margin-bottom: 6px; }
    .bio { color: #94a3b8; font-size: 14px; line-height: 1.45; margin-bottom: 14px; }
    .yt-btn { display: inline-block; background: #ef4444; color: #fff; text-decoration: none; font-weight: 700; font-size: 13px; padding: 8px 16px; border-radius: 999px; }
    .search-box { width: 100%; padding: 13px 16px; border-radius: 12px; border: 1px solid #1e293b; background: #0f172a; color: #fff; font-size: 15px; margin-bottom: 18px; outline: none; }
    .card { background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; }
    .main-btn { text-decoration: none; color: #f8fafc; display: block; }
    .btn-title { display: block; font-size: 16px; font-weight: 700; margin-bottom: 4px; }
    .btn-domain { display: inline-block; font-size: 13px; color: #38bdf8; font-weight: 600; }
    .card-meta { display: flex; justify-content: space-between; margin-top: 10px; padding-top: 8px; border-top: 1px solid #1f2937; font-size: 12px; color: #64748b; }
    .short-link { color: #facc15; text-decoration: none; font-weight: 600; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="badge">AUTO-UPDATED DAILY</div>
      <h1>@DailyWebShortcuts</h1>
      <p class="bio">Every free AI tool, hidden website &amp; productivity shortcut featured in my YouTube Shorts.</p>
      <a class="yt-btn" href="https://www.youtube.com/@DailyWebShortcuts" target="_blank" rel="noopener">Subscribe on YouTube</a>
    </div>
    <input id="searchInput" class="search-box" type="text" placeholder="Search tools..." onkeyup="filterCards()" />
    <div id="cardsList">__CARDS_HTML__</div>
  </div>
  <script>
    function filterCards() {
      const q = document.getElementById('searchInput').value.toLowerCase();
      document.querySelectorAll('.card').forEach(c => c.style.display = c.getAttribute('data-search').includes(q) ? 'block' : 'none');
    }
  </script>
</body>
</html>"""

    with open(HTML_PAGE_FILE, "w", encoding="utf-8") as f:
        f.write(page_template.replace("__CARDS_HTML__", "\n".join(cards_html)))

def analyze_performance_and_pick_strategy(history):
    all_vids = list(dict.fromkeys([item["video_id"] for item in history if item.get("video_id")]))
    if all_vids:
        try:
            yt = get_youtube_service()
            found_ids = set()
            stats_map = {}
            for i in range(0, len(all_vids), 50):
                resp = yt.videos().list(part="statistics", id=",".join(all_vids[i:i + 50])).execute()
                for v in resp.get("items", []):
                    found_ids.add(v["id"])
                    stats_map[v["id"]] = v.get("statistics", {})
            before_len = len(history)
            history[:] = [it for it in history if not it.get("video_id") or it["video_id"] in found_ids]
            if len(history) < before_len:
                with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                    json.dump(history[-500:], f, indent=2, ensure_ascii=False)
                update_public_pages(history)
            for item in history:
                vid = item.get("video_id")
                if vid in stats_map:
                    item["views"] = int(stats_map[vid].get("viewCount", item.get("views", 0)))
                    item["likes"] = int(stats_map[vid].get("likeCount", item.get("likes", 0)))
        except Exception as e:
            print(f"Metrics sync skipped: {e}")

    today = datetime.datetime.now(datetime.timezone.utc).date()
    angle_scores = {a["id"]: [] for a in HOOK_ANGLES}
    format_scores = {"single": [], "top3": []}
    top_examples = []

    for item in history:
        views = item.get("views", 0)
        if views <= 0:
            continue
        try:
            age_days = max(1, (today - datetime.datetime.strptime(item.get("date", ""), "%Y-%m-%d").date()).days)
        except Exception:
            age_days = 1
        vel = (views + item.get("likes", 0) * 5) / age_days
        if item.get("hook_angle_id") in angle_scores:
            angle_scores[item["hook_angle_id"]].append(vel)
        if item.get("format_type") in format_scores:
            format_scores[item["format_type"]].append(vel)
        if item.get("hook_line"):
            top_examples.append((vel, item["hook_line"], item.get("title", "")))

    top_examples.sort(reverse=True, key=lambda x: x[0])
    winning_hooks = [f"Hook: '{h}' | Title: '{t}'" for _, h, t in top_examples[:3]]

    if random.random() < 0.75 and any(angle_scores.values()):
        best_id = max(HOOK_ANGLES, key=lambda a: (sum(angle_scores[a["id"]]) / len(angle_scores[a["id"]])) if angle_scores[a["id"]] else 0)["id"]
        chosen_angle = next(a for a in HOOK_ANGLES if a["id"] == best_id)
        avg_s = (sum(format_scores["single"]) / len(format_scores["single"])) if format_scores["single"] else 1.0
        avg_t = (sum(format_scores["top3"]) / len(format_scores["top3"])) if format_scores["top3"] else 1.1
        chosen_format = "top3" if avg_t >= avg_s else "single"
    else:
        recent_angles = {item.get("hook_angle_id") for item in history[-2:]}
        chosen_angle = random.choice([a for a in HOOK_ANGLES if a["id"] not in recent_angles] or HOOK_ANGLES)
        chosen_format = "top3" if (len(history) % 3 == 2) else "single"

    return chosen_format, chosen_angle, winning_hooks

def call_gemini_json(prompt):
    from google.genai import types
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    local_client = genai.Client(api_key=api_key)
    models = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
    last_err = None
    for attempt in range(3):
        for model_name in models:
            try:
                resp = local_client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7),
                )
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", (resp.text or "").strip(), flags=re.I).strip()
                return json.loads(raw)
            except Exception as e:
                last_err = e
                print(f"Model {model_name} warning: {e}")
                time.sleep(2)
        time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"Gemini generation failed: {last_err}")

def select_fresh_verified_tools(history, count_needed, extra_banned=None):
    used_domains = {item.get("tool_domain", "").lower() for item in history if item.get("tool_domain")}
    if extra_banned:
        used_domains.update(d.lower() for d in extra_banned if d)
    used_domains.update(BLOCKED_DOMAINS)

    discovered = []
    try:
        res = call_gemini_json(
            f"Suggest {count_needed + 2} real, genuinely useful, 100% free web apps/tools that work IMMEDIATELY in a mobile browser WITHOUT signup or login walls. "
            f"FORBIDDEN DOMAINS: {json.dumps(list(used_domains)[-120:])}. "
            f"{rejected_guidance()}"
            "Prefer tools whose result is self-explanatory at a glance for a non-expert (a converted file, a generated item, a visible before/after). Technical audit or diagnostic tools (accessibility, SEO, performance, security checkers) are LOW priority: pick one only if its result is clearly understandable by a non-technical viewer within 2 seconds. Prefer lesser-known but reliable tools. NEVER paywall bypassers, piracy, downloaders of protected content, or adult/gambling sites. "
            f"tool_type must be exactly one of {json.dumps(TOOL_TYPES)} (use 'other' only if none fits; never invent new labels). "
            "Return strictly valid JSON: {\"tools\": [{\"tool_name\": \"...\", \"tool_domain\": \"example.com\", \"tool_url\": \"https://example.com\", \"real_use\": \"short accurate description\", \"tool_type\": \"one label from the list\", \"demo_input\": \"sample text if needed\"}]}"
        )
        for t in res.get("tools", []):
            dom = (t.get("tool_domain") or "").lower().strip()
            url = (t.get("tool_url") or "").strip()
            if dom and url.startswith("http") and dom not in used_domains and not is_blocked(dom):
                discovered.append(t)
    except Exception as e:
        print(f"Discovery fallback: {e}")

    # Preferenza leggera: i tool di audit passano per ultimi (non sono più esclusi a priori).
    pref = [t for t in discovered if not is_audit_tool(t)]
    low = [t for t in discovered if is_audit_tool(t)]
    if len(pref) < count_needed:
        cands = [t for t in VERIFIED_TOOLS if t["tool_domain"].lower() not in used_domains and not is_blocked(t["tool_domain"])]
        fb_pref = [t for t in cands if not is_audit_tool(t)]
        fb_low = [t for t in cands if is_audit_tool(t)]
        pref.extend(dict(t) for t in random.sample(fb_pref, min(count_needed - len(pref), len(fb_pref))))
        low.extend(dict(t) for t in fb_low)   # ultima risorsa
    out = (pref + low)[:count_needed]
    for t in out:
        t["tool_type"] = normalize_tool_type(t)
    return out

def write_script(demo, angle, history, max_words):
    """Scrive la voce DOPO la registrazione: spiega A COSA SERVE lo strumento, non legge lo schermo."""
    tool = demo["tool"]
    past = [i.get("hook_line", "") for i in history[-25:] if i.get("hook_line")]
    events = [{"second": round(e["t"], 1), "action": e["type"], "target": e["label"]} for e in demo["events"]]
    take = tool.get("my_take", "")
    nums = demo.get("proof", {}).get("readable_numbers", [])
    prompt = f"""
    Write the voiceover for a YouTube Short that EXPLAINS A WEB TOOL to a normal person. The 3 images are the start, middle and END of the real screen recording.
    Tool: {tool.get('tool_name')} ({tool.get('tool_domain')}). What it is for: {tool.get('real_use')}.
    What the demo did, in order: {json.dumps(events)}
    Result visible on the final frame: {json.dumps(demo.get('proof', {}).get('text', ''))}. Numbers verified there (the only ones you may quote): {json.dumps(nums)}. Quoting a number is OPTIONAL
    Creator's own opinion (use it if present, never invent one): {json.dumps(take)}
    Hook style: {angle['prompt']}. Forbidden openings: {json.dumps(past)}

    The viewer must finish the video knowing: (1) what problem this tool solves, (2) what the tool does, (3) who it is useful for, (4) what the demo just produced.
    Structure, in plain spoken English, at most {max_words} words:
    1. Hook (under 12 words): the real-life problem, in the viewer's words. Not the tool name, not a screen description.
    2. What it is and does (1-2 sentences): say what the tool is for and what you get out of it. You MAY use well-known facts about this tool's main purpose, as long as they agree with the claimed use and with the images.
    3. How it works (1 sentence): mention ONLY steps that appear in the action list above (never a setting or option the demo did not touch); the idea in everyday words ("drop in your file, pick a size, get the smaller version"), matched to the demo actions.
    4. The result (1 sentence): what the demo produced, plus at most ONE verified number, and ONLY if a non-expert gets it immediately (a file size, a count, a percentage saved, a copied confirmation) or you explain in plain words what it measures and whether it is good. If it needs technical explanation or the screen does not show what it refers to, quote no number at all.
    5. Ending: {random.choice(OUTRO_ANGLES)}

    Never do this:
    - Do not read or describe the screen: no button names, menu names, colors, the cursor, "now I click", "as you can see".
    - If the result shows several counts together (e.g. removals AND additions), quote all of them or none; never only one.
    - Do not invent features, prices, subscriptions, comparisons with other products, savings, or numbers outside the verified list. If you are unsure a feature exists, leave it out.
    - No filler ("save this for next time"), no hype ("game changer", "99% don't know"), no personal experiences.
    - Do not say "free" or "no sign up" unless the claimed use above says so.
    Set matches_tool=false if the images do not show the tool producing a result, or the demo is trivial ("Hello world").
    Set explains_purpose=true only if your script clearly states what problem the tool solves and what it does.
    Return JSON: {{"matches_tool": true/false, "explains_purpose": true/false, "hook_line":"first sentence","on_screen_hook":"max 5 words, the benefit not the tool name","script_text":"...","title":"under 70 chars, says what the tool does","description":"2 sentences","tags":["..."]}}
    """
    meta = _vision_json(prompt, extract_keyframes(demo))
    if not meta or not meta.get("matches_tool") or not meta.get("explains_purpose") or not meta.get("script_text"):
        return None
    return meta

def generate_voice_and_subs(text, voice, output_wav="voice.wav", output_vtt="subs.vtt"):
    clean_speech = re.sub(r"\s+", " ", text).strip()
    raw_mp3 = "raw_voice.mp3"
    last_err = None
    for attempt in range(4):   # edge-tts chiude spesso la connessione (1006): errore temporaneo, si riprova
        try:
            subprocess.run(["edge-tts", "--voice", voice, "--rate=+7%", "--text", clean_speech, "--write-media", raw_mp3, "--write-subtitles", output_vtt], check=True)
            last_err = None
            break
        except subprocess.CalledProcessError as e:
            last_err = e
            wait = 5 * (2 ** attempt)
            print(f"edge-tts fallito (tentativo {attempt + 1}/4): ritento tra {wait}s")
            time.sleep(wait)
    if last_err is not None:
        raise RuntimeError(f"edge-tts non disponibile dopo 4 tentativi: {last_err}")
    subprocess.run(["ffmpeg", "-y", "-i", raw_mp3, "-ar", "44100", "-ac", "2", output_wav], check=True)
    return output_wav, output_vtt

def vtt_time_to_seconds(vtt_time):
    parts = vtt_time.strip().replace(",", ".").split(":")
    return int(parts[0]) * 60 + float(parts[1]) if len(parts) == 2 else int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])

def seconds_to_ass_time(sec):
    sec = max(0.0, sec)
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def vtt_to_ass(vtt_path, accent_ass, ass_path="subs.ass"):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Liberation Sans,72,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,410,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if not os.path.exists(vtt_path):
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(header)
        return ass_path

    with open(vtt_path, "r", encoding="utf-8") as f:
        lines = [l.strip() for l in f.read().splitlines()]

    cues = []
    i = 0
    while i < len(lines):
        if "-->" in lines[i]:
            times = lines[i].split("-->")
            start_sec = vtt_time_to_seconds(times[0])
            end_sec = vtt_time_to_seconds(times[1].split()[0])
            i += 1
            txt_lines = []
            while i < len(lines) and lines[i] and "-->" not in lines[i]:
                if not lines[i].isdigit():
                    txt_lines.append(lines[i])
                i += 1
            clean_text = re.sub(r"<[^>]+>", "", " ".join(txt_lines)).replace("{", "(").replace("}", ")").upper().strip()
            if clean_text:
                cues.append((start_sec, max(start_sec + 0.25, end_sec), clean_text))
        else:
            i += 1

    events = []
    for c_idx, (start_sec, end_sec, clean_text) in enumerate(cues):
        if c_idx + 1 < len(cues) and end_sec > cues[c_idx + 1][0]:
            end_sec = max(start_sec + 0.2, cues[c_idx + 1][0] - 0.02)
        duration = max(0.25, end_sec - start_sec)
        words = clean_text.split()

        chunks, w_pos = [], 0
        while w_pos < len(words):
            step = 2 if (len(words) - w_pos) == 4 or len(words[w_pos]) > 7 else 3
            chunks.append(words[w_pos:w_pos + step])
            w_pos += step

        total_chars = sum(sum(len(w) for w in ch) for ch in chunks) or 1
        curr_t = start_sec

        for ch in chunks:
            ch_chars = sum(len(w) for w in ch) or 1
            ch_dur = duration * (ch_chars / total_chars)
            word_t = curr_t
            ch = [part for w in ch for part in (re.findall(r".{1,18}(?:[/\-]|$)", w) if len(w) > 18 else [w]) if part]

            for w_idx, word in enumerate(ch):
                w_weight = max(1, len(word)) / ch_chars
                w_end = min(end_sec, word_t + (ch_dur * w_weight))
                pop = r"{\fscx108\fscy108\t(0,75,\fscx100\fscy100)}" if w_idx == 0 else ""
                styled_words = [rf"{{\c{accent_ass}}}{w}{{\c&H00FFFFFF&}}" if j == w_idx else w for j, w in enumerate(ch)]
                events.append(f"Dialogue: 0,{seconds_to_ass_time(word_t)},{seconds_to_ass_time(w_end)},Default,,0,0,0,,{pop}{' '.join(styled_words)}")
                word_t = w_end

            curr_t = min(end_sec, curr_t + ch_dur)

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return ass_path

from capture import capture_single_tool_demo, build_video_sequence, extract_keyframes, media_duration, _vision_json

def render_final_video(audio_file, ass_file, video_file, duration, domain, hook, output_file="final_short.mp4"):
    for name, text in (("hook.txt", hook.upper()[:34]), ("domain.txt", domain)):
        with open(name, "w", encoding="utf-8") as f:
            f.write(text)
    video = (
        f"[0:v]ass={ass_file},"
        "drawtext=textfile=hook.txt:expansion=none:fontcolor=white:fontsize=46:box=1:boxcolor=black@0.85:boxborderw=18:x=(w-text_w)/2:y=130-text_h/2:enable='lt(t,2.5)',"
        "drawtext=textfile=domain.txt:expansion=none:fontcolor=white:fontsize=34:box=1:boxcolor=black@0.7:boxborderw=12:x=(w-text_w)/2:y=130-text_h/2:enable='gte(t,2.5)',"
        "format=yuv420p[v]"
    )
    inputs = ["-i", video_file, "-i", audio_file]
    tracks = [os.path.join(MUSIC_DIR, f) for f in os.listdir(MUSIC_DIR) if f.lower().endswith((".mp3", ".wav", ".m4a"))] if os.path.isdir(MUSIC_DIR) else []
    loud = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]"
    if tracks:
        inputs += ["-stream_loop", "-1", "-i", random.choice(tracks)]
        audio = ("[1:a]aformat=sample_rates=44100:channel_layouts=stereo[vo];"
                 "[2:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.10[m];"
                 f"[vo][m]amix=inputs=2:duration=first:normalize=0,{loud}")
    else:
        audio = f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,{loud}"
    subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", f"{video};{audio}", "-map", "[v]", "-map", "[a]",
                    "-t", str(duration), "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-c:a", "aac", "-b:a", "192k", output_file], check=True)
    video_dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
                                               "-of", "default=noprint_wrappers=1:nokey=1", output_file]).decode().strip())
    if video_dur < duration - 0.5:
        raise RuntimeError(f"Video troncato: {video_dur:.1f}s contro {duration:.1f}s di audio")
    return output_file

def upload_to_youtube(video_path, metadata, tools_list, publish_at):
    youtube = get_youtube_service()
    tools_desc = "\n".join([f"- {t['tool_name']} ({t['tool_domain']})" for t in tools_list])
    body = {
        "snippet": {
            "title": f"{metadata['title'][:88]} #shorts",
            "description": f"{metadata['description']}\n\nFeatured:\n{tools_desc}\nAll links in bio.\n#aitools #websites #shortcuts #productivity",
            "categoryId": "28",
            "tags": metadata.get("tags", []) + ["shorts", "ai tools", "useful websites", "productivity"]
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": vq.iso(publish_at),
            "selfDeclaredMadeForKids": False
        }
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    print(f"Uploaded Short! Video ID: {response['id']} (publishAt {vq.iso(publish_at)})")
    return response["id"]

def reconcile_with_youtube(q, history):
    """Sposta in history i video diventati pubblici (e solo allora aggiorna le pagine di link)."""
    if not q["items"]:
        return
    try:
        yt = get_youtube_service()
        statuses = {}
        bad_upload = set()
        ids = [i["video_id"] for i in q["items"]]
        for k in range(0, len(ids), 50):
            resp = yt.videos().list(part="status", id=",".join(ids[k:k + 50])).execute()
            for v in resp.get("items", []):
                statuses[v["id"]] = v["status"].get("privacyStatus")
                if v["status"].get("uploadStatus") in ("failed", "rejected"):
                    bad_upload.add(v["id"])
    except Exception as e:
        print(f"Riconciliazione saltata (nessuna modifica alla coda): {e}")
        return
    published, dropped, stuck = vq.reconcile(q, statuses)
    for it in dropped:
        print(f"Video {it['video_id']} ({it['tool_domain']}) non esiste più: tolto dalla coda.")
        record_rejection(it)   # si arriva qui solo se videos.list è riuscita (altrimenti return sopra)
    for vid in bad_upload:
        print(f"ATTENZIONE: {vid} ha uploadStatus failed/rejected su YouTube: non è un tuo rifiuto, non va in rejected.json.")
    for it in stuck:
        print(f"ATTENZIONE: {it['video_id']} è ancora privato dopo {it['publish_at']}. "
              "Controlla in YouTube Studio (se succede sempre, il progetto API potrebbe richiedere l'audit).")
    if published:
        for it in published:
            rec = dict(it["record"])
            rec["date"] = it["date"]
            history.append(rec)
            print(f"Pubblicato: {it['video_id']} ({it['tool_domain']})")
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history[-500:], f, indent=2, ensure_ascii=False)
        update_public_pages(history)

def pick_angle(base_angle, known):
    recent = {r.get("hook_angle_id") for r in known[-2:]}
    if base_angle["id"] not in recent:
        return base_angle
    return random.choice([a for a in HOOK_ANGLES if a["id"] not in recent] or HOOK_ANGLES)

def produce_one(history, q, recipes, base_angle):
    """Crea un video e lo carica come private + publishAt. True se è entrato in coda."""
    known = history + [it["record"] for it in q["items"]]
    angle = pick_angle(base_angle, known)
    voice = random.choice(VOICES)
    banned = [it["tool_domain"] for it in q["items"]] + rcp.suspended_domains(recipes) + rejected_domains()
    result = None

    used, skipped = 0, 0   # tentativi reali / tool saltati (es. mancano le foto): i saltati non consumano i 7 tentativi
    while used < 7 and skipped < 20:
        attempt = used
        tools = select_fresh_verified_tools(known, 1, extra_banned=banned)
        if not tools:
            break
        tool = tools[0]
        banned.append(tool.get("tool_domain", ""))
        demo, fail = capture_single_tool_demo(tool, idx=attempt, recipes=recipes)
        if fail == "skip":
            skipped += 1
            continue
        used += 1
        if not demo:
            if fail == "quality":
                print(f"Demo scartata per viewer_value basso ({tool.get('tool_domain')}): non conta come fallimento ricetta.")
                continue
            if rcp.record_failure(recipes, tool, fail or "real", "demo scartata"):
                print(f"Ricetta sospesa per {tool.get('tool_domain')} (2 fallimenti reali).")
            rcp.save_recipes(recipes)
            continue
        rcp.save_recipes(recipes)  # ricetta appena salvata
        max_words = int(min(58, max(26, demo["duration"] * 2.4)))
        for _ in range(3):
            plan = write_script(demo, angle, known, max_words)
            if not plan:
                break
            try:
                audio, vtt = generate_voice_and_subs(plan["script_text"], voice["voice"])
            except Exception as e:
                print(f"Voce non generata per {tool.get('tool_domain')}: {e}")
                break
            length = media_duration(audio)
            final_len = length + 0.4
            too_long = final_len > MAX_FINAL or length > demo["duration"] / 0.8 + 2.5
            too_short = final_len < MIN_FINAL or demo["duration"] / 1.8 + 1.2 > length + 0.4
            if not too_long and not too_short:
                result = (demo, plan, audio, vtt, length)
                break
            max_words = int(max_words * (0.82 if too_long else 1.2))
        if result:
            break

    if not result:
        return False

    demo, plan, audio, vtt, length = result
    tool = demo["tool"]
    sequence = build_video_sequence(demo, length + 0.4)
    final = render_final_video(audio, vtt_to_ass(vtt, voice["accent_ass"]), sequence, length + 0.4,
                               tool.get("tool_domain", ""), plan.get("on_screen_hook") or tool.get("tool_name", ""))
    publish_at = vq.next_publish_slot(q)
    video_id = upload_to_youtube(final, plan, [tool], publish_at)
    record = {
        "date": publish_at.strftime("%Y-%m-%d"),
        "video_id": video_id, "format_type": "single", "hook_angle_id": angle["id"],
        "hook_line": plan.get("hook_line", ""), "title": plan.get("title", ""),
        "tool_name": tool.get("tool_name", ""), "tool_domain": tool.get("tool_domain", ""),
        "tool_url": tool.get("tool_url", ""), "topic_angle": tool.get("real_use", ""),
        "beacons_label": tool.get("beacons_label", ""), "views": 0, "likes": 0,
        "tool_type": normalize_tool_type(tool), "viewer_value": (demo.get("proof") or {}).get("viewer_value"),
    }
    vq.add_item(q, video_id, publish_at, tool, record)
    vq.save_queue(q)  # subito: se il resto del run fallisce, il video non va perso
    return True

if __name__ == "__main__":
    print("Starting video creation v15 (coda, private + publishAt, prova di successo, ricette)...")
    history = load_history()
    q = vq.load_queue()
    reconcile_with_youtube(q, history)
    vq.save_queue(q)
    _, base_angle, _ = analyze_performance_and_pick_strategy(history)
    recipes = rcp.load_recipes()

    to_make = min(MAX_PER_RUN, max(0, vq.QUEUE_MAX - len(q["items"])))
    print(f"In coda: {len(q['items'])}/{vq.QUEUE_MAX}. Da produrre in questo run: {to_make}.")
    produced = 0
    for _ in range(to_make):
        try:
            if produce_one(history, q, recipes, base_angle):
                produced += 1
            else:
                print("Nessuna demo abbastanza buona: niente video per questo giro.")
                break
        except Exception:
            traceback.print_exc()
            break

    rcp.save_recipes(recipes)
    vq.save_queue(q)
    if len(q["items"]) < vq.LOW_QUEUE_THRESHOLD:
        notify.send_alert(f"Coda video bassa: {len(q['items'])} in coda (soglia {vq.LOW_QUEUE_THRESHOLD}). Prodotti in questo run: {produced}.")
    print(f"Workflow completato. Prodotti: {produced}. In coda: {len(q['items'])}.")
    if to_make and not produced:
        sys.exit(1)
        
