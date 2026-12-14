import os
import re
import html
import time
import random
import signal
import datetime
import subprocess
import json
import urllib.request
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
YT_CLIENT_ID = os.getenv("YT_CLIENT_ID")
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN")

client = genai.Client(api_key=GEMINI_KEY)
HISTORY_FILE = "history.json"
BEACONS_FILE = "beacons_links.md"
HTML_PAGE_FILE = "index.html"

HOOK_ANGLES = [
    {
        "id": "money_saver",
        "name": "Stop Paying Monthly Fees",
        "prompt": "Open with a punchy money-saving hook: 'Stop paying monthly subscriptions when this free website does it in seconds!' Use short, energetic sentences."
    },
    {
        "id": "before_after",
        "name": "Instant Transformation",
        "prompt": "Open immediately on the visual result: 'Watch what happens to this file in three seconds on this free website!' Keep every sentence under 8 words."
    },
    {
        "id": "hidden_gem",
        "name": "99% Don't Know This",
        "prompt": "Open with curiosity: 'Ninety-nine percent of people still do not know this free website exists!' Sound excited and fast-paced."
    },
    {
        "id": "time_hack",
        "name": "Save Hours Every Week",
        "prompt": "Open with urgency: 'If you work on a computer, this free shortcut saves hours every week!' Use punchy, high-energy phrasing."
    },
    {
        "id": "illegal_feel",
        "name": "Feels Illegal To Use",
        "prompt": "Open with bold contrast: 'This free browser tool feels illegal to use and needs zero sign up!' Keep the energy high."
    }
]

NICHES = [
    "Free online photo object removers and background erasers",
    "Browser-based image compressors and format converters",
    "Interactive code snippet image generators and formatters",
    "Free online whiteboards, flowcharts, and mind-map makers",
    "Instant text comparison, diff checkers, and plagiarism tools",
    "Color palette generators, font pairers, and UI contrast checkers",
    "JSON, CSV, and data structure visualizers",
    "Interactive math, graphing, and 3D formula calculators",
    "Free PDF merging, splitting, and browser OCR extractors",
    "Browser-based audio trimmers, vocal removers, and sound generators",
    "Online QR code designers, barcode makers, and mockup tools",
    "Markdown editors, resume builders, and instant invoice generators",
    "Website speed testers, SEO meta checkers, and screen rulers",
    "AI writing paraphrasers, summarizers, and grammar fixers without login"
]

VERIFIED_RECIPES = {
    "cleanup.pictures": {"action": "photo_brush", "url": "https://cleanup.pictures"},
    "squoosh.app": {"action": "photo_upload", "url": "https://squoosh.app"},
    "ray.so": {"action": "code_editor", "url": "https://ray.so"},
    "excalidraw.com": {"action": "canvas_draw", "url": "https://excalidraw.com"},
    "diffchecker.com": {"action": "diff_compare", "url": "https://www.diffchecker.com"},
    "coolors.co": {"action": "spacebar_generate", "url": "https://coolors.co/generate"},
    "jsoncrack.com": {"action": "canvas_pan", "url": "https://jsoncrack.com/editor"},
    "desmos.com": {"action": "math_plot", "url": "https://www.desmos.com/calculator"}
}

VOICES = [
    {"voice": "en-US-ChristopherNeural", "accent_ass": "&H0000FFFF&", "badge": "yellow"},
    {"voice": "en-US-SteffanNeural", "accent_ass": "&H00FFFF00&", "badge": "cyan"},
    {"voice": "en-US-AriaNeural", "accent_ass": "&H0066FF66&", "badge": "0x66FF66"}
]

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "403 forbidden", "502 bad gateway"
]

def get_youtube_service():
    creds = Credentials(
        token=None,
        refresh_token=YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YT_CLIENT_ID,
        client_secret=YT_CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )
    return build("youtube", "v3", credentials=creds)

def clean_ffmpeg_text(text, max_len=32):
    cleaned = re.sub(r"[^A-Za-z0-9 ?!.\-/+]", "", text).strip().upper()
    return cleaned[:max_len]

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

# Auto-apprendimento: legge le views reali da YouTube e sceglie strategia vincente (75% exploit / 25% explore)
def analyze_performance_and_pick_strategy(history):
    video_ids = [item["video_id"] for item in history[-30:] if item.get("video_id")]
    if video_ids:
        try:
            yt = get_youtube_service()
            resp = yt.videos().list(part="statistics", id=",".join(video_ids)).execute()
            stats_map = {v["id"]: v.get("statistics", {}) for v in resp.get("items", [])}
            for item in history:
                vid = item.get("video_id")
                if vid in stats_map:
                    item["views"] = int(stats_map[vid].get("viewCount", item.get("views", 0)))
                    item["likes"] = int(stats_map[vid].get("likeCount", item.get("likes", 0)))
            print(f"Synced real YouTube metrics for {len(stats_map)} videos.")
        except Exception as e:
            print(f"Metrics sync skipped: {e}")

    today = datetime.datetime.utcnow().date()
    angle_scores = {a["id"]: [] for a in HOOK_ANGLES}
    format_scores = {"single": [], "top3": []}
    top_examples = []

    for item in history:
        views = item.get("views", 0)
        if views <= 0:
            continue
        try:
            pub_date = datetime.datetime.strptime(item.get("date", ""), "%Y-%m-%d").date()
            age_days = max(1, (today - pub_date).days)
        except Exception:
            age_days = 1
        velocity = (views + item.get("likes", 0) * 5) / age_days
        aid = item.get("hook_angle_id")
        if aid in angle_scores:
            angle_scores[aid].append(velocity)
        fmt = item.get("format_type", "single")
        if fmt in format_scores:
            format_scores[fmt].append(velocity)
        if item.get("hook_line"):
            top_examples.append((velocity, item["hook_line"], item.get("title", "")))

    top_examples.sort(reverse=True, key=lambda x: x[0])
    winning_hooks = [f"Hook: '{h}' | Title: '{t}'" for _, h, t in top_examples[:3]]

    # 75% sfrutta i formati/hook con più views al giorno, 25% esplora nuove combinazioni
    exploit = random.random() < 0.75 and any(angle_scores.values())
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

def clean_ffmpeg_text(text, max_len=32):
    cleaned = re.sub(r"[^A-Za-z0-9 ?!.\-/+]", "", text).strip().upper()
    return cleaned[:max_len]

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

def analyze_performance_and_pick_strategy(history):
    all_vids = list(dict.fromkeys([item["video_id"] for item in history if item.get("video_id")]))
    if all_vids:
        try:
            yt = get_youtube_service()
            found_ids = set()
            stats_map = {}
            for i in range(0, len(all_vids), 50):
                batch = all_vids[i:i + 50]
                resp = yt.videos().list(part="statistics", id=",".join(batch)).execute()
                for v in resp.get("items", []):
                    found_ids.add(v["id"])
                    stats_map[v["id"]] = v.get("statistics", {})

            before_len = len(history)
            history[:] = [it for it in history if not it.get("video_id") or it["video_id"] in found_ids]
            removed_count = before_len - len(history)
            if removed_count > 0:
                print(f"Auto-cleanup: removed {removed_count} entries of deleted YouTube videos.")
                with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                    json.dump(history[-500:], f, indent=2, ensure_ascii=False)
                update_public_pages(history)

            for item in history:
                vid = item.get("video_id")
                if vid in stats_map:
                    item["views"] = int(stats_map[vid].get("viewCount", item.get("views", 0)))
                    item["likes"] = int(stats_map[vid].get("likeCount", item.get("likes", 0)))
            print(f"Synced real YouTube metrics for {len(stats_map)} active videos.")
        except Exception as e:
            print(f"Metrics/cleanup sync skipped: {e}")

    today = datetime.datetime.now(datetime.timezone.utc).date()
    angle_scores = {a["id"]: [] for a in HOOK_ANGLES}
    format_scores = {"single": [], "top3": []}
    top_examples = []

    for item in history:
        views = item.get("views", 0)
        if views <= 0:
            continue
        try:
            pub_date = datetime.datetime.strptime(item.get("date", ""), "%Y-%m-%d").date()
            age_days = max(1, (today - pub_date).days)
        except Exception:
            age_days = 1
        velocity = (views + item.get("likes", 0) * 5) / age_days
        aid = item.get("hook_angle_id")
        if aid in angle_scores:
            angle_scores[aid].append(velocity)
        fmt = item.get("format_type", "single")
        if fmt in format_scores:
            format_scores[fmt].append(velocity)
        if item.get("hook_line"):
            top_examples.append((velocity, item["hook_line"], item.get("title", "")))

    top_examples.sort(reverse=True, key=lambda x: x[0])
    winning_hooks = [f"Hook: '{h}' | Title: '{t}'" for _, h, t in top_examples[:3]]

    exploit = random.random() < 0.75 and any(angle_scores.values())
    if exploit:
        best_angle_id = max(
            HOOK_ANGLES,
            key=lambda a: (sum(angle_scores[a["id"]]) / len(angle_scores[a["id"]])) if angle_scores[a["id"]] else 0
        )["id"]
        chosen_angle = next(a for a in HOOK_ANGLES if a["id"] == best_angle_id)
        avg_single = (sum(format_scores["single"]) / len(format_scores["single"])) if format_scores["single"] else 1.0
        avg_top3 = (sum(format_scores["top3"]) / len(format_scores["top3"])) if format_scores["top3"] else 1.1
        chosen_format = "top3" if avg_top3 >= avg_single else "single"
        print(f"Self-Learning [EXPLOIT]: format={chosen_format}, angle={chosen_angle['name']}")
    else:
        recent_angles = {item.get("hook_angle_id") for item in history[-2:]}
        candidates = [a for a in HOOK_ANGLES if a["id"] not in recent_angles] or HOOK_ANGLES
        chosen_angle = random.choice(candidates)
        chosen_format = "top3" if (len(history) % 3 == 2) else "single"
        print(f"Self-Learning [EXPLORE]: format={chosen_format}, angle={chosen_angle['name']}")

    return chosen_format, chosen_angle, winning_hooks

def update_public_pages(history_list):
    md_lines = ["# 🔗 DailyWebShortcuts — All Tools", ""]
    cards_html = []

    for item in reversed(history_list[-250:]):
        tool = item.get("tool_name", "AI Tool")
        domain = item.get("tool_domain", "")
        url = item.get("tool_url") or (f"https://{domain}" if domain else "https://google.com")
        angle = item.get("topic_angle", "Free Productivity Web Tool").title()
        label = item.get("beacons_label") or f"⚡ {tool} — {angle}"
        date_str = item.get("date", "")
        vid = item.get("video_id", "")
        yt_link = f"https://youtube.com/shorts/{vid}" if vid else ""

        md_lines.append(f"- **{label}**: {url}")

        safe_label = html.escape(label)
        safe_url = html.escape(url, quote=True)
        safe_domain = html.escape(domain or url.replace("https://", ""))
        safe_date = html.escape(date_str)
        short_btn = (
            f'<a class="short-link" href="{html.escape(yt_link, quote=True)}" target="_blank" rel="noopener">▶ Watch Short</a>'
            if yt_link else ""
        )

        cards_html.append(f"""
        <div class="card" data-search="{html.escape((label + ' ' + domain).lower(), quote=True)}">
          <a class="main-btn" href="{safe_url}" target="_blank" rel="noopener">
            <span class="btn-title">{safe_label}</span>
            <span class="btn-domain">{safe_domain} ↗</span>
          </a>
          <div class="card-meta">
            <span>Added {safe_date}</span>
            {short_btn}
          </div>
        </div>
        """)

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
    .badge { display: inline-block; background: rgba(56, 189, 248, 0.15); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.35); padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; letter-spacing: 0.5px; margin-bottom: 10px; }
    h1 { font-size: 24px; font-weight: 800; margin-bottom: 6px; }
    .bio { color: #94a3b8; font-size: 14px; line-height: 1.45; margin-bottom: 14px; }
    .yt-btn { display: inline-block; background: #ef4444; color: #fff; text-decoration: none; font-weight: 700; font-size: 13px; padding: 8px 16px; border-radius: 999px; }
    .search-box { width: 100%; padding: 13px 16px; border-radius: 12px; border: 1px solid #1e293b; background: #0f172a; color: #fff; font-size: 15px; margin-bottom: 18px; outline: none; }
    .search-box:focus { border-color: #38bdf8; }
    .card { background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; transition: transform 0.15s ease, border-color 0.15s ease; }
    .card:hover { border-color: #38bdf8; transform: translateY(-1px); }
    .main-btn { text-decoration: none; color: #f8fafc; display: block; }
    .btn-title { display: block; font-size: 16px; font-weight: 700; line-height: 1.35; margin-bottom: 4px; }
    .btn-domain { display: inline-block; font-size: 13px; color: #38bdf8; font-weight: 600; }
    .card-meta { display: flex; justify-content: space-between; align-items: center; margin-top: 10px; padding-top: 8px; border-top: 1px solid #1f2937; font-size: 12px; color: #64748b; }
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
    <input id="searchInput" class="search-box" type="text" placeholder="Search tools (e.g. PDF, image, OCR, math)..." onkeyup="filterCards()" />
    <div id="cardsList">
      __CARDS_HTML__
    </div>
  </div>
  <script>
    function filterCards() {
      const q = document.getElementById('searchInput').value.toLowerCase();
      document.querySelectorAll('.card').forEach(card => {
        card.style.display = card.getAttribute('data-search').includes(q) ? 'block' : 'none';
      });
    }
  </script>
</body>
</html>"""

    with open(HTML_PAGE_FILE, "w", encoding="utf-8") as f:
        f.write(page_template.replace("__CARDS_HTML__", "\n".join(cards_html)))
    print(f"Updated {HTML_PAGE_FILE} ({len(history_list)} total tools).")

def generate_content_plan(format_type, angle, winning_hooks, history, extra_banned=None):
    chosen_niche = random.choice(NICHES)
    past_domains = [item.get("tool_domain", "").lower() for item in history[-200:] if item.get("tool_domain")]
    past_hooks = [item.get("hook_line", "") for item in history[-20:] if item.get("hook_line")]
    if extra_banned:
        past_domains.extend(d.lower() for d in extra_banned if d)

    count_needed = 3 if format_type == "top3" else 1
    win_hint = f"Top performing hooks on our channel so far:\n{chr(10).join(winning_hooks)}" if winning_hooks else ""

    prompt = f"""
    You are a viral tech YouTube Shorts creator filming live screen demos of free websites.
    Format: {"TOP 3 FREE WEBSITES RAPID LIST (3 tools in one 30-second Short)" if format_type == "top3" else "SINGLE DEEP LIVE DEMO (1 tool with real action)"}.
    Target niche: {chosen_niche}.
    Hook angle: {angle['prompt']}
    {win_hint}

    FORBIDDEN DOMAINS (already covered): {json.dumps(past_domains)}
    FORBIDDEN OPENING HOOKS (never repeat these): {json.dumps(past_hooks)}

    Task:
    Pick {count_needed} real, genuinely useful free website(s) NOT in the forbidden domains list.
    CRITICAL RULES:
    1. Each website MUST work immediately on its public URL WITHOUT forcing login/signup first.
    2. Use exact root homepage URLs only (e.g. "https://squoosh.app", "https://excalidraw.com").
    3. Write a punchy, high-energy voiceover script (75-88 words) using SHORT sentences (5-9 words each) and exclamation marks so the TTS voice sounds dynamic and exciting!
    4. End with: "Save this before you lose it, and grab all links in my bio!"

    Return strictly valid JSON:
    {{
      "hook_line": "The exact first sentence of the script",
      "tools": [
        {{
          "tool_name": "Exact Name",
          "tool_domain": "example.com",
          "tool_url": "https://example.com",
          "topic_angle": "4-word use case",
          "beacons_label": "⚡ Tool Name — Short Clear Benefit",
          "demo_text_input": "Realistic text/formula to type into this site"
        }}
      ],
      "script_text": "Full spoken script (clean plain text, no emojis, no asterisks)",
      "tags": ["ai tools", "useful websites", "productivity", "tech tips"],
      "title": "Curiosity-driven YouTube Shorts title under 72 characters",
      "description": "2-sentence description of the featured tool(s) #shorts #aitools #websites #productivity"
    }}
    """

    models = ["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    last_err = None
    for m in models:
        for _ in range(2):
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config={"response_mime_type": "application/json"}
                )
                raw = resp.text.strip()
                if raw.startswith("```"):
                    raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
                data = json.loads(raw)
                for t in data.get("tools", []):
                    dom = t.get("tool_domain", "").lower().replace("https://", "").replace("http://", "").strip("/")
                    t["tool_domain"] = dom
                    if dom in VERIFIED_RECIPES:
                        t["tool_url"] = VERIFIED_RECIPES[dom]["url"]
                        t["action_type"] = VERIFIED_RECIPES[dom]["action"]
                    else:
                        match = re.match(r"^(https?://[^/]+)", t.get("tool_url", "").strip())
                        t["tool_url"] = match.group(1) if match else f"https://{dom}"
                        t["action_type"] = "generic"
                return data
            except Exception as e:
                last_err = e
                time.sleep(8)
    raise RuntimeError(f"Gemini generation failed: {last_err}")
def generate_voice_and_subs(text, voice, output_wav="voice.wav", output_vtt="subs.vtt"):
    print(f"Generating energetic voice ({voice}, +15% rate, +4Hz pitch)...")
    clean_speech = re.sub(r"\s+", " ", text).strip()
    raw_mp3 = "raw_voice.mp3"
    subprocess.run(
        [
            "edge-tts",
            "--voice", voice,
            "--rate=+15%",
            "--pitch=+4Hz",
            "--text", clean_speech,
            "--write-media", raw_mp3,
            "--write-subtitles", output_vtt
        ],
        check=True
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", raw_mp3, "-ar", "44100", "-ac", "2", output_wav],
        check=True
    )
    return output_wav, output_vtt

def vtt_time_to_seconds(vtt_time):
    vtt_time = vtt_time.strip().replace(",", ".")
    parts = vtt_time.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])

def seconds_to_ass_time(sec):
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def vtt_to_ass(vtt_path, accent_ass, ass_path="subs.ass"):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Liberation Sans,74,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,410,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if not os.path.exists(vtt_path):
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(header)
        return ass_path

    with open(vtt_path, "r", encoding="utf-8") as f:
        content = f.read()

    blocks = re.split(r"\n\s*\n", content.strip())
    events = []

    for block in blocks:
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        for idx, line in enumerate(lines):
            if "-->" in line:
                times = line.split("-->")
                start_sec = max(0.0, vtt_time_to_seconds(times[0]) - 0.22)
                end_sec = max(start_sec + 0.25, vtt_time_to_seconds(times[1].split()[0]) - 0.22)
                duration = max(0.25, end_sec - start_sec)

                caption_lines = lines[idx + 1:]
                clean_text = " ".join(caption_lines)
                clean_text = re.sub(r"<[^>]+>", "", clean_text)
                clean_text = clean_text.replace("{", "(").replace("}", ")").upper()
                words = clean_text.split()
                if not words:
                    break

                chunks = []
                i = 0
                while i < len(words):
                    step = 2 if (len(words) - i) == 4 or len(words[i]) > 7 else 3
                    chunks.append(words[i:i + step])
                    i += step

                total_chars = sum(sum(len(w) for w in ch) for ch in chunks) or 1
                curr_t = start_sec

                for ch in chunks:
                    ch_chars = sum(len(w) for w in ch) or 1
                    ch_dur = duration * (ch_chars / total_chars)
                    word_t = curr_t

                    for w_idx, word in enumerate(ch):
                        w_weight = max(1, len(word)) / ch_chars
                        w_end = min(end_sec, word_t + (ch_dur * w_weight))
                        styled_words = [
                            (rf"{{\c{accent_ass}}}{w}{{\c&H00FFFFFF&}}" if j == w_idx else w)
                            for j, w in enumerate(ch)
                        ]
                        events.append(
                            f"Dialogue: 0,{seconds_to_ass_time(word_t)},{seconds_to_ass_time(w_end)},Default,,0,0,0,,{' '.join(styled_words)}"
                        )
                        word_t = w_end
                    curr_t = min(end_sec, curr_t + ch_dur)
                break

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return ass_path

def prepare_real_demo_photo(out_path="real_demo_photo.jpg"):
    try:
        req = urllib.request.Request(
            "https://picsum.photos/id/1015/900/900.jpg",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as resp, open("base_landscape.jpg", "wb") as f:
            f.write(resp.read())
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", "base_landscape.jpg",
                "-vf",
                "drawbox=x=380:y=380:w=140:h=140:color=0xef4444@0.95:t=fill,"
                "drawtext=text='REMOVE':fontcolor=white:fontsize=26:x=395:y=438",
                "-q:v", "2", out_path
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True
        )
        return os.path.abspath(out_path)
    except Exception:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=900x900:rate=1",
                "-vf", "drawbox=x=370:y=370:w=160:h=160:color=0xef4444:t=fill",
                "-vframes", "1", out_path
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True
        )
        return os.path.abspath(out_path)

def click_matching_buttons(driver, keywords, max_clicks=2):
    from selenium.webdriver.common.by import By
    clicks = 0
    buttons = driver.find_elements(By.CSS_SELECTOR, "button, a[role='button'], input[type='submit'], [role='menuitem']")
    for btn in buttons:
        if clicks >= max_clicks:
            break
        try:
            txt = (btn.text or btn.get_attribute("value") or btn.get_attribute("aria-label") or "").strip().lower()
            if btn.is_displayed() and txt and any(k in txt for k in keywords):
                loc = btn.location
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({loc['x'] + 30}, {loc['y'] + 15});")
                time.sleep(0.35)
                btn.click()
                clicks += 1
                time.sleep(1.8)
        except Exception:
            continue
    return clicks

def capture_single_tool_demo(tool, idx=0, quick_mode=False):
    url = tool.get("tool_url", "")
    demo_text = tool.get("demo_text_input", "Productivity Demo")
    action_type = tool.get("action_type", "generic")
    raw_recording = f"raw_demo_{idx}.mp4"
    before_photo = ""
    success = False

    xvfb_proc = None
    rec_proc = None
    driver = None

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.common.action_chains import ActionChains

        display_num = f":{95 + idx}"
        xvfb_proc = subprocess.Popen(
            ["Xvfb", display_num, "-screen", "0", "1080x1980x24", "-ac"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(1.2)
        os.environ["DISPLAY"] = display_num
        env = os.environ.copy()

        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument(f"--app={url}")
        opts.add_argument("--window-size=1080,1980")
        opts.add_argument("--window-position=0,0")
        opts.add_argument("--hide-scrollbars")
        opts.add_argument("--disable-infobars")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(20)
        print(f"Capturing live demo [{idx + 1}]: {tool['tool_name']} ({url})")
        time.sleep(3.2)

        current_url = (driver.current_url or "").lower()
        page_title = (driver.title or "").lower()
        body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 800);").lower()
        has_password = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        has_elements = driver.execute_script("return document.querySelectorAll('canvas, input, textarea, button, a').length;")

        is_blocked = (
            any(k in current_url for k in ["/login", "/signin", "/auth", "accounts."])
            or has_password
            or any(err in page_title or err in body_text for err in ERROR_INDICATORS)
            or (len(body_text.strip()) < 25 and has_elements < 3)
        )

        if not is_blocked:
            driver.execute_script("""
                const selectors = [
                    '[id*="cookie" i]', '[class*="cookie" i]',
                    '[id*="consent" i]', '[class*="consent" i]',
                    '[id*="gdpr" i]', '[class*="gdpr" i]',
                    '[id*="onetrust" i]', '[class*="onetrust" i]',
                    'iframe[src*="consent" i]', 'iframe[src*="cookie" i]'
                ];
                selectors.forEach(sel => document.querySelectorAll(sel).forEach(el => el.remove()));
                document.body.style.overflow = 'auto';

                const ptr = document.createElement('div');
                ptr.id = 'bot-cursor';
                ptr.style.cssText = 'position:fixed;width:34px;height:34px;border-radius:50%;background:rgba(250,204,21,0.95);border:4px solid #000;box-shadow:0 4px 12px rgba(0,0,0,0.5);z-index:999999;pointer-events:none;transition:all 0.3s ease;top:460px;left:540px;';
                document.body.appendChild(ptr);
                window.moveBotCursor = (x, y) => { ptr.style.left = x + 'px'; ptr.style.top = y + 'px'; };
            """)
            time.sleep(0.4)

            if action_type in ("photo_brush", "photo_upload") and not quick_mode:
                before_photo = prepare_real_demo_photo(f"before_{idx}.jpg")

            rec_proc = subprocess.Popen(
                [
                    "ffmpeg", "-y", "-f", "x11grab", "-video_size", "1080x1920",
                    "-framerate", "30", "-i", f"{display_num}+0,60",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", raw_recording
                ],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            time.sleep(0.5)

            if action_type in ("photo_brush", "photo_upload"):
                file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                if file_inputs:
                    photo = before_photo or prepare_real_demo_photo(f"before_{idx}.jpg")
                    file_inputs[0].send_keys(photo)
                    time.sleep(2.2)
                    click_matching_buttons(driver, ["continue with sd", "continue", "skip", "accept", "got it"], max_clicks=2)
                    time.sleep(1.2)
                    if action_type == "photo_brush":
                        canvases = driver.find_elements(By.TAG_NAME, "canvas")
                        for cv in canvases:
                            if cv.is_displayed() and cv.size.get("width", 0) > 200:
                                actions = ActionChains(driver)
                                actions.move_to_element_with_offset(cv, 0, 0).click_and_hold()
                                for dx, dy in [(40, 0), (-80, 20), (80, 20), (-80, -40)]:
                                    actions.move_by_offset(dx, dy)
                                actions.release().perform()
                                time.sleep(4.2)
                                break
                    else:
                        time.sleep(3.0)

            elif action_type == "spacebar_generate":
                body = driver.find_element(By.TAG_NAME, "body")
                for _ in range(4):
                    body.send_keys(Keys.SPACE)
                    time.sleep(1.2)

            elif action_type == "canvas_draw":
                canvases = driver.find_elements(By.TAG_NAME, "canvas")
                if canvases:
                    actions = ActionChains(driver)
                    actions.move_to_element_with_offset(canvases[0], -110, -70).click_and_hold().move_by_offset(220, 0).move_by_offset(0, 140).move_by_offset(-220, 0).move_by_offset(0, -140).release().perform()
                    time.sleep(2.5)

            elif action_type == "diff_compare":
                tas = [t for t in driver.find_elements(By.TAG_NAME, "textarea") if t.is_displayed()]
                if len(tas) >= 2:
                    tas[0].click()
                    tas[0].send_keys("Delivery within 30 business days.")
                    tas[1].click()
                    tas[1].send_keys("Delivery within 7 business days.")
                    click_matching_buttons(driver, ["find difference", "compare", "diff"], max_clicks=1)
                    time.sleep(2.8)

            else:
                file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                if file_inputs:
                    sample = prepare_real_demo_photo(f"sample_{idx}.jpg")
                    file_inputs[0].send_keys(sample)
                    time.sleep(2.0)
                    click_matching_buttons(driver, ["continue", "convert", "process", "extract", "generate", "start"], max_clicks=2)
                    time.sleep(2.5)
                else:
                    inputs = driver.find_elements(By.CSS_SELECTOR, "textarea, input[type='text'], input:not([type])")
                    for el in inputs:
                        if el.is_displayed() and el.size.get("width", 0) > 100:
                            el.click()
                            el.send_keys(Keys.CONTROL, "a")
                            el.send_keys(Keys.BACKSPACE)
                            for ch in demo_text[:45]:
                                el.send_keys(ch)
                                time.sleep(0.025)
                            el.send_keys(Keys.RETURN)
                            break
                    click_matching_buttons(driver, ["convert", "generate", "create", "try", "start", "search"], max_clicks=1)
                    time.sleep(2.2)

            for step in range(2):
                driver.execute_script("window.scrollBy({top: 240, behavior: 'smooth'});")
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({360 + step * 160}, {680 + step * 90});")
                time.sleep(1.0)

            rec_proc.send_signal(signal.SIGINT)
            rec_proc.wait(timeout=10)
            rec_proc = None

            if os.path.exists(raw_recording) and os.path.getsize(raw_recording) > 60000:
                success = True
        else:
            print(f"Skipping blocked/login site: {url}")

    except Exception as e:
        print(f"Capture error on {url}: {e}")
    finally:
        if rec_proc:
            try:
                rec_proc.terminate()
            except Exception:
                pass
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
        if xvfb_proc:
            try:
                xvfb_proc.terminate()
            except Exception:
                pass

    return success, raw_recording, before_photo
def generate_verified_script(active_tools, angle, winning_hooks, history):
    past_hooks = [item.get("hook_line", "") for item in history[-20:] if item.get("hook_line")]
    win_hint = f"Top performing hooks on our channel:\n{chr(10).join(winning_hooks)}" if winning_hooks else ""
    tools_summary = json.dumps([
        {"tool_name": t["tool_name"], "tool_domain": t["tool_domain"], "topic_angle": t.get("topic_angle", "")}
        for t in active_tools
    ])
    n = len(active_tools)

    prompt = f"""
    You are a viral tech YouTube Shorts creator.
    Write a punchy, high-energy voiceover script (70-85 words) covering ONLY these exact {n} verified website(s):
    {tools_summary}

    Hook angle: {angle['prompt']}
    {win_hint}
    FORBIDDEN OPENING HOOKS: {json.dumps(past_hooks)}

    RULES:
    1. Mention ONLY the {n} website(s) listed above in exact order. Do NOT mention any extra websites.
    2. Use short, dynamic sentences (5-9 words each) and exclamation marks.
    3. End with: "Save this before you lose it, and grab all links in my bio!"

    Return strictly valid JSON:
    {{
      "hook_line": "Exact first sentence of the script",
      "script_text": "Full spoken script (clean plain text, no emojis, no asterisks)",
      "tags": ["ai tools", "useful websites", "productivity", "tech tips"],
      "title": "Curiosity-driven YouTube Shorts title matching the {n} tool(s), under 72 characters",
      "description": "2-sentence description of the featured tool(s) #shorts #aitools #websites #productivity"
    }}
    """
    models = ["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    for m in models:
        try:
            resp = client.models.generate_content(
                model=m,
                contents=prompt,
                config={"response_mime_type": "application/json"}
            )
            raw = resp.text.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(raw)
        except Exception:
            time.sleep(5)
    return None

def build_video_sequence(captured_items, style, total_duration):
    valid_items = [it for it in captured_items if it.get("success") and os.path.exists(it.get("raw_video", ""))]
    if not valid_items:
        raise RuntimeError("Nessuna registrazione reale riuscita: caricamento annullato per evitare video vuoti.")

    clips = []
    badge_bg = style.get("badge", "yellow")
    n = len(valid_items)

    used_time = 0.0
    if n == 1 and valid_items[0].get("before_photo") and os.path.exists(valid_items[0]["before_photo"]):
        before_clip = "clip_before.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", valid_items[0]["before_photo"],
                "-filter_complex",
                "[0:v]scale=1080:1920,boxblur=16:2,eq=brightness=-0.32[bg];"
                "[0:v]scale=900:900[fg];"
                "[bg][fg]overlay=(W-w)/2:530,"
                "drawtext=text='BEFORE':fontcolor=white:fontsize=46:box=1:boxcolor=0xef4444@0.92:boxborderw=14:x=(w-text_w)/2:y=430,"
                "format=yuv420p[v]",
                "-map", "[v]", "-t", "2.0", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", before_clip
            ],
            check=True
        )
        clips.append(before_clip)
        used_time += 2.0

    remaining = max(8.0, total_duration - used_time + 0.1)
    seg_dur = round(remaining / n, 3)

    for idx, item in enumerate(valid_items):
        tool = item["tool"]
        raw_vid = item["raw_video"]
        out_seg = f"seg_{idx}.mp4"
        prefix = f"#{idx + 1} " if n > 1 else ""

        t_name = tool.get("tool_name", "").strip()
        t_dom = tool.get("tool_domain", "").strip()
        norm_name = re.sub(r"[^a-z0-9]", "", t_name.lower())
        norm_dom = re.sub(r"[^a-z0-9]", "", t_dom.split(".")[0].lower())
        raw_label = f"{prefix}{t_dom}" if (not t_name or norm_name == norm_dom or norm_dom in norm_name) else f"{prefix}{t_name} - {t_dom}"
        label_txt = clean_ffmpeg_text(raw_label, 32)

        cmd_r = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", raw_vid
        ]
        rec_dur = max(2.0, float(subprocess.check_output(cmd_r).decode().strip()))
        trim_start = 0.8 if rec_dur > 4.0 else 0.0
        usable = max(1.5, rec_dur - trim_start)
        pts = round(seg_dur / usable, 4)

        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", str(trim_start), "-i", raw_vid,
                "-vf",
                f"setpts={pts}*PTS,crop=1080:1880:0:40,scale=1080:1920:flags=lanczos,"
                f"drawtext=text='{label_txt}':fontcolor={badge_bg}:fontsize=34:box=1:boxcolor=black@0.88:boxborderw=14:x=(w-text_w)/2:y=115,"
                f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.85:fontsize=26:x=(w-text_w)/2:y=192,"
                f"fps=30,setsar=1,format=yuv420p",
                "-t", str(seg_dur), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", out_seg
            ],
            check=True
        )
        clips.append(out_seg)

    return clips

def render_final_video(audio_file, ass_file, clip_files, duration, output_file="final_short.mp4"):
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    bgm_expr = (
        "0.045*sin(2*PI*293.66*t)*(0.6+0.4*sin(2*PI*3*t))+"
        "0.032*sin(2*PI*369.99*t)+"
        "0.032*sin(2*PI*440.00*t)*(0.5+0.5*cos(2*PI*1.5*t))"
    )

    filter_complex = (
        f"[0:v]ass={ass_file},format=yuv420p[v];"
        f"aevalsrc='{bgm_expr}':d={duration + 1}:s=44100,"
        f"highpass=f=200,lowpass=f=2000,aformat=sample_rates=44100:channel_layouts=stereo[bgm];"
        f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.20[voice];"
        f"[voice][bgm]amix=inputs=2:duration=first:normalize=0[a]"
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", "inputs.txt", "-i", audio_file,
            "-filter_complex", filter_complex,
            "-map", "[v]", "-map", "[a]", "-t", str(duration),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", output_file
        ],
        check=True
    )
    return output_file

def get_next_publish_time_iso():
    now = datetime.datetime.now(datetime.timezone.utc)
    candidates = []
    for day_offset in (0, 1):
        base_day = (now + datetime.timedelta(days=day_offset)).replace(minute=0, second=0, microsecond=0)
        for hr in (13, 21):
            dt = base_day.replace(hour=hr)
            if dt > now:
                candidates.append(dt)
    next_slot = min(candidates)
    diff_sec = (next_slot - now).total_seconds()
    if 60 <= diff_sec <= 6600:
        return next_slot.strftime("%Y-%m-%dT%H:%M:%SZ")
    return None

def upload_to_youtube(video_path, metadata, tools_list):
    youtube = get_youtube_service()
    tools_desc = "\n".join([f"- {t['tool_name']} ({t['tool_domain']})" for t in tools_list])
    publish_at = get_next_publish_time_iso()

    if publish_at:
        status_block = {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False
        }
        print(f"Scheduling exact YouTube publishAt: {publish_at}")
    else:
        status_block = {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }

    body = {
        "snippet": {
            "title": f"{metadata['title'][:88]} #shorts",
            "description": f"{metadata['description']}\n\nFeatured:\n{tools_desc}\nAll links in bio.\n#aitools #websites #shortcuts #productivity",
            "categoryId": "28",
            "tags": metadata.get("tags", []) + ["shorts", "ai tools", "useful websites", "productivity"]
        },
        "status": status_block
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    print(f"Uploaded Short! Video ID: {response['id']}")
    return response["id"]

if __name__ == "__main__":
    print("Starting video creation v9.2 (Auto-Cleanup + Exact Schedule + Verified Audio Sync)...")
    history = load_history()
    chosen_format, chosen_angle, winning_hooks = analyze_performance_and_pick_strategy(history)
    chosen_voice = random.choice(VOICES)

    banned_domains = []
    plan = None
    captured = []
    active_tools = []
    planned_count = 1

    for attempt in range(4):
        fmt_try = chosen_format if attempt == 0 else "single"
        plan = generate_content_plan(fmt_try, chosen_angle, winning_hooks, history, extra_banned=banned_domains)
        tools_try = plan.get("tools", [])[:3]
        planned_count = len(tools_try)
        is_top3 = planned_count > 1

        temp_captured = []
        for idx, t in enumerate(tools_try):
            ok, raw_v, before_p = capture_single_tool_demo(t, idx=(attempt * 3 + idx), quick_mode=is_top3)
            if ok:
                temp_captured.append({"tool": t, "success": True, "raw_video": raw_v, "before_photo": before_p})
            else:
                banned_domains.append(t.get("tool_domain", ""))

        if (is_top3 and len(temp_captured) >= 2) or (not is_top3 and len(temp_captured) == 1):
            captured = temp_captured
            active_tools = [c["tool"] for c in temp_captured]
            chosen_format = "top3" if len(active_tools) > 1 else "single"
            break
        print(f"Attempt {attempt + 1} did not capture a valid screen. Retrying with another tool...")

    if not captured:
        raise RuntimeError("Nessun sito ha superato il controllo video reale: nessun video pubblicato.")

    # Se in Top 3 sono passati solo 2 siti su 3, rigenera lo script solo per i 2 siti effettivi
    if len(active_tools) != planned_count:
        print(f"Re-syncing voice script to match {len(active_tools)} verified tools...")
        synced_plan = generate_verified_script(active_tools, chosen_angle, winning_hooks, history)
        if synced_plan:
            plan.update(synced_plan)

    audio_file, vtt_file = generate_voice_and_subs(plan["script_text"], chosen_voice["voice"])
    cmd_dur = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_file]
    duration = float(subprocess.check_output(cmd_dur).decode().strip())
    ass_file = vtt_to_ass(vtt_file, chosen_voice["accent_ass"])

    clips = build_video_sequence(captured, chosen_voice, duration)
    final_video = render_final_video(audio_file, ass_file, clips, duration)
    video_id = upload_to_youtube(final_video, plan, active_tools)

    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    for t in active_tools:
        history.append({
            "date": today_str,
            "video_id": video_id,
            "format_type": chosen_format,
            "hook_angle_id": chosen_angle["id"],
            "hook_line": plan.get("hook_line", ""),
            "title": plan.get("title", ""),
            "tool_name": t.get("tool_name", ""),
            "tool_domain": t.get("tool_domain", ""),
            "tool_url": t.get("tool_url", ""),
            "topic_angle": t.get("topic_angle", ""),
            "beacons_label": t.get("beacons_label", ""),
            "views": 0,
            "likes": 0
        })

    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[-500:], f, indent=2, ensure_ascii=False)
    update_public_pages(history)
    print("Workflow v9.2 completed!")
    
