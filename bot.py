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
TOOLS_FILE = "tools.json"
HISTORY_FILE = "history.json"
BEACONS_FILE = "beacons_links.md"
HTML_PAGE_FILE = "index.html"

HOOK_ANGLES = [
    {
        "id": "money_saver",
        "name": "Stop Paying Monthly Fees",
        "prompt": "Open with a practical money-saving hook: 'Stop paying monthly subscriptions when this free website does it right in your browser.' Keep sentences crisp and natural."
    },
    {
        "id": "before_after",
        "name": "Instant Transformation",
        "prompt": "Open right on the action: 'Watch how fast this free website gets the job done with zero sign up.' Keep every sentence under 9 words."
    },
    {
        "id": "hidden_gem",
        "name": "99% Don't Know This",
        "prompt": "Open with genuine curiosity: 'Most people still have no idea this free browser tool exists.' Sound like a real tech creator sharing a useful find."
    },
    {
        "id": "time_hack",
        "name": "Save Hours Every Week",
        "prompt": "Open with clear utility: 'If you use a computer every day, this free shortcut will save you serious time.' Keep it punchy and direct."
    }
]
OUTRO_ANGLES = [
    "End with a quick comment question: 'Which one are you trying first? Drop it in the comments.'",
    "End with a practical save reminder: 'Hit save so you actually have this next time you need it.'",
    "End with a casual bio mention: 'All direct links are waiting in my bio if you want to test them.'",
    "DO NOT add any call-to-action at the end. Stop speaking immediately after the last feature so the video loops fast.",
    "End with a smooth replay loop: 'And that is honestly why...' so it flows right back into the opening line.",
    "End with a peer-to-peer share prompt: 'Send this to someone who still wastes hours doing this manually.'",
    "End with a playful comment trigger: 'Be honest, did you already know this existed or is this brand new?'",
    "End with a crisp punchline on cost: 'Zero downloads, zero subscriptions, right inside your browser.'",
    "End with a short follow prompt: 'Follow for a new free browser shortcut every single day.'",
    "End by repeating the exact website name clearly so viewers can type it straight into their browser.",
    "End with a direct challenge: 'Try it once on your next project and tell me how much time it saved.'",
    "End with a clean utility wrap-up: 'Bookmark this one, because you will definitely need it sooner than you think.'"
]

VOICES = [
    {"voice": "en-US-AndrewMultilingualNeural", "accent_ass": "&H0000FFFF&", "badge": "yellow"},
    {"voice": "en-US-BrianMultilingualNeural", "accent_ass": "&H00FFFF00&", "badge": "cyan"},
    {"voice": "en-US-EmmaMultilingualNeural", "accent_ass": "&H0066FF66&", "badge": "0x66FF66"}
]

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "403 forbidden", "502 bad gateway"
]

def load_verified_tools():
    if not os.path.exists(TOOLS_FILE):
        raise RuntimeError(f"Missing {TOOLS_FILE} in repository root.")
    with open(TOOLS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not data:
        raise RuntimeError(f"{TOOLS_FILE} must be a non-empty JSON list.")
    return data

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
        short_btn = (
            f'<a class="short-link" href="{html.escape(yt_link, quote=True)}" '
            f'target="_blank" rel="noopener">Watch Short</a>'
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
    <input id="searchInput" class="search-box" type="text" placeholder="Search tools (e.g. PDF, photo, code, math, QR)..." onkeyup="filterCards()" />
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

def select_fresh_verified_tools(history, count_needed, extra_banned=None):
    today = datetime.datetime.now(datetime.timezone.utc).date()
    blocked_21d = set()
    for item in history:
        dom = item.get("tool_domain", "").lower()
        if not dom:
            continue
        try:
            pub_date = datetime.datetime.strptime(item.get("date", ""), "%Y-%m-%d").date()
            if (today - pub_date).days < 21:
                blocked_21d.add(dom)
        except Exception:
            blocked_21d.add(dom)

    if extra_banned:
        blocked_21d.update(d.lower() for d in extra_banned if d)

    candidates = [t for t in VERIFIED_TOOLS if t["tool_domain"].lower() not in blocked_21d]
    if len(candidates) < count_needed:
        recent_6 = {item.get("tool_domain", "").lower() for item in history[-6:]}
        if extra_banned:
            recent_6.update(d.lower() for d in extra_banned if d)
        candidates = [t for t in VERIFIED_TOOLS if t["tool_domain"].lower() not in recent_6] or VERIFIED_TOOLS

    selected = random.sample(candidates, min(count_needed, len(candidates)))
    return [dict(t) for t in selected]
def call_gemini_json(prompt):
    models = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview"]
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
                return json.loads(raw)
            except Exception as e:
                print(f"Model {m} warning: {e}")
                last_err = e
                time.sleep(6)
    raise RuntimeError(f"Gemini generation failed: {last_err}")

def generate_content_plan(format_type, angle, winning_hooks, history, extra_banned=None):
    count_needed = 3 if format_type == "top3" else 1
    chosen_tools = select_fresh_verified_tools(history, count_needed, extra_banned=extra_banned)
    past_hooks = [item.get("hook_line", "") for item in history[-25:] if item.get("hook_line")]
    win_hint = f"Top performing hooks on our channel:\n{chr(10).join(winning_hooks)}" if winning_hooks else ""

    tools_brief = json.dumps([
        {
            "tool_name": t["tool_name"],
            "tool_domain": t["tool_domain"],
            "what_it_actually_does": t["real_use"]
        }
        for t in chosen_tools
    ])

    mode_desc = (
        "TOP 3 USEFUL WEBSITES (cover all 3 tools rapidly in exact order)"
        if len(chosen_tools) > 1
        else "SINGLE LIVE SCREEN DEMO (1 website shown in action)"
    )

    prompt = f"""
    You are a sharp, authentic tech creator making a YouTube Short showing real screen demos of free websites.
    Format: {mode_desc}.
    Selected verified website(s):
    {tools_brief}

    Hook angle: {angle['prompt']}
    {win_hint}
    FORBIDDEN OPENING HOOKS: {json.dumps(past_hooks)}

    STRICT RULES:
    1. Cover ONLY the {len(chosen_tools)} website(s) listed above, in exact order, describing ONLY their true function.
    2. Match singular vs plural strictly (if 3 tools, never say "this file" or "this website" as if there is only one).
    3. Write natural spoken English (72-86 words) with crisp sentences (6-10 words each) like a real creator.
    4. Use standard English ASCII letters and numbers only.
    5. Closing style: {random.choice(OUTRO_ANGLES)}
    
    Return strictly valid JSON:
    {{
      "hook_line": "Exact first sentence of the script",
      "script_text": "Full spoken script (clean plain text, no emojis, no asterisks)",
      "tags": ["ai tools", "useful websites", "productivity", "tech tips"],
      "title": "Curiosity-driven YouTube Shorts title under 70 characters",
      "description": "2-sentence accurate description of the tool(s) #shorts #aitools #websites #productivity"
    }}
    """

    meta = call_gemini_json(prompt)
    for t in chosen_tools:
        t["topic_angle"] = t["real_use"]
    meta["tools"] = chosen_tools
    return meta

def generate_verified_script(active_tools, angle, winning_hooks, history):
    past_hooks = [item.get("hook_line", "") for item in history[-25:] if item.get("hook_line")]
    win_hint = f"Top performing hooks on our channel:\n{chr(10).join(winning_hooks)}" if winning_hooks else ""
    tools_brief = json.dumps([
        {
            "tool_name": t["tool_name"],
            "tool_domain": t["tool_domain"],
            "what_it_actually_does": t.get("real_use", "")
        }
        for t in active_tools
    ])
    n = len(active_tools)

    prompt = f"""
    You are a sharp, authentic tech creator making a YouTube Short.
    Write a natural spoken script (70-84 words) covering ONLY these exact {n} website(s) in exact order:
    {tools_brief}

    Hook angle: {angle['prompt']}
    {win_hint}
    FORBIDDEN OPENING HOOKS: {json.dumps(past_hooks)}

    STRICT RULES:
    1. Mention ONLY these {n} website(s) in exact order and describe ONLY what they actually do.
    2. Match singular vs plural strictly ({n} tool(s)).
    3. Sound like a real human creator (conversational, clear, energetic, zero robotic cliches).
    4. End with: "Save this before you lose it, and grab all links in my bio!"

    Return strictly valid JSON:
    {{
      "hook_line": "Exact first sentence of the script",
      "script_text": "Full spoken script (clean plain text, no emojis, no asterisks)",
      "tags": ["ai tools", "useful websites", "productivity", "tech tips"],
      "title": "Curiosity-driven YouTube Shorts title under 70 characters",
      "description": "2-sentence description of the tool(s) #shorts #aitools #websites #productivity"
    }}
    """
    try:
        return call_gemini_json(prompt)
    except Exception:
        return None

def generate_voice_and_subs(text, voice, output_wav="voice.wav", output_vtt="subs.vtt"):
    print(f"Generating natural voice ({voice}) and synced subtitles...")
    clean_speech = re.sub(r"\s+", " ", text).strip()
    raw_mp3 = "raw_voice.mp3"
    subprocess.run(
        [
            "edge-tts",
            "--voice", voice,
            "--rate=+6%",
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
Style: Default,Liberation Sans,70,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,410,1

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
                start_sec = vtt_time_to_seconds(times[0])
                end_sec = vtt_time_to_seconds(times[1].split()[0])
                duration = max(0.3, end_sec - start_sec)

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
                            rf"{{\c{accent_ass}}}{w}{{\c&H00FFFFFF&}}" if j == w_idx else w
                            for j, w in enumerate(ch)
                        ]
                        events.append(
                            f"Dialogue: 0,{seconds_to_ass_time(word_t)},{seconds_to_ass_time(w_end)},"
                            f"Default,,0,0,0,,{' '.join(styled_words)}"
                        )
                        word_t = w_end

                    curr_t = min(end_sec, curr_t + ch_dur)
                break

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return ass_path
def prepare_real_demo_photo(out_path="real_demo_photo.jpg", with_marker=True):
    try:
        req = urllib.request.Request(
            "https://picsum.photos/id/1015/960/960.jpg",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as resp, open("base_photo.jpg", "wb") as f:
            f.write(resp.read())
        try:
            from PIL import Image, ImageDraw
            img = Image.open("base_photo.jpg").convert("RGB")
            if with_marker:
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle(
                    [395, 395, 565, 565], radius=24,
                    fill=(239, 68, 68), outline=(255, 255, 255), width=5
                )
                draw.text((432, 472), "REMOVE", fill=(255, 255, 255))
            img.save(out_path, "JPEG", quality=94)
            return os.path.abspath(out_path)
        except Exception:
            vf = (
                "drawbox=x=400:y=400:w=160:h=160:color=0xef4444@0.95:t=fill,"
                "drawtext=text='REMOVE':fontcolor=white:fontsize=28:x=422:y=466"
                if with_marker else "null"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", "base_photo.jpg", "-vf", vf, "-q:v", "2", out_path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
            )
            return os.path.abspath(out_path)
    except Exception:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=960x960:rate=1",
                "-vf", "drawbox=x=400:y=400:w=160:h=160:color=0xef4444:t=fill",
                "-vframes", "1", out_path
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        return os.path.abspath(out_path)

def prepare_real_demo_pdf(out_path="sample_report_2026.pdf"):
    pdf_bytes = (
        b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
        b"2 0 obj<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>endobj\n"
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 7 0 R >> >> >>endobj\n"
        b"4 0 obj<< /Length 74 >>stream\nBT /F1 22 Tf 72 700 Td (QUARTERLY REPORT 2026 - PAGE 1 SUMMARY) Tj ET\nendstream\nendobj\n"
        b"5 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 6 0 R "
        b"/Resources << /Font << /F1 7 0 R >> >> >>endobj\n"
        b"6 0 obj<< /Length 74 >>stream\nBT /F1 22 Tf 72 700 Td (QUARTERLY REPORT 2026 - PAGE 2 DETAILS) Tj ET\nendstream\nendobj\n"
        b"7 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
        b"xref\n0 8\n"
        b"0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000121 00000 n \n"
        b"0000000247 00000 n \n0000000371 00000 n \n0000000497 00000 n \n0000000621 00000 n \n"
        b"trailer<< /Size 8 /Root 1 0 R >>\nstartxref\n691\n%%EOF"
    )
    with open(out_path, "wb") as f:
        f.write(pdf_bytes)
    return os.path.abspath(out_path)

def inject_clean_enlarged_arrow_cursor(driver):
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
        document.querySelectorAll('button, a').forEach(el => {
        const t = (el.innerText || '').trim().toLowerCase();
        if (['continue with json crack', 'got it', 'no thanks', 'dismiss', 'close'].includes(t)) el.click();
        });
        

        const old = document.getElementById('bot-cursor');
        if (old) old.remove();

        const ptr = document.createElement('div');
        ptr.id = 'bot-cursor';
        ptr.style.cssText = 'position:fixed;width:44px;height:44px;z-index:2147483647;pointer-events:none;transition:left 0.42s cubic-bezier(0.22,1,0.36,1),top 0.42s cubic-bezier(0.22,1,0.36,1),transform 0.14s ease;left:520px;top:480px;filter:drop-shadow(0 3px 6px rgba(0,0,0,0.45));';
        ptr.innerHTML = '<svg width="44" height="44" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M4 2L23 14.5L14.2 16.5L18.5 24.5L15.3 26.2L11 18.2L4 23V2Z" fill="white" stroke="#0f172a" stroke-width="2.2" stroke-linejoin="round"/></svg>';
        document.body.appendChild(ptr);

        window.moveBotCursor = (x, y) => {
            ptr.style.left = Math.max(20, Math.min(1020, Math.round(x))) + 'px';
            ptr.style.top = Math.max(120, Math.min(1780, Math.round(y))) + 'px';
        };
        window.clickBotCursor = () => {
            ptr.style.transform = 'scale(0.82)';
            setTimeout(() => { ptr.style.transform = 'scale(1)'; }, 160);
        };
    """)

def move_and_click_element(driver, el, pause_after=1.5):
    try:
        loc = el.location
        size = el.size
        cx = loc["x"] + min(size.get("width", 40) // 2, 120)
        cy = loc["y"] + min(size.get("height", 20) // 2, 40)
        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx}, {cy});")
        time.sleep(0.45)
        driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
        el.click()
        time.sleep(pause_after)
        return True
    except Exception:
        return False

def click_matching_buttons(driver, keywords, max_clicks=2, pause_after=1.6):
    from selenium.webdriver.common.by import By
    clicks = 0
    buttons = driver.find_elements(
        By.CSS_SELECTOR, "button, a[role='button'], input[type='submit'], [role='menuitem']"
    )
    for btn in buttons:
        if clicks >= max_clicks:
            break
        try:
            txt = (
                btn.text or btn.get_attribute("value") or btn.get_attribute("aria-label") or ""
            ).strip().lower()
            if btn.is_displayed() and txt and any(k in txt for k in keywords):
                if move_and_click_element(driver, btn, pause_after=pause_after):
                    clicks += 1
                    print(f"Clicked '{txt}'")
        except Exception:
            continue
    return clicks

def capture_single_tool_demo(tool, idx=0, quick_mode=False):
    url = tool.get("tool_url", "")
    action_type = tool.get("action_type", "scroll_inspect")
    demo_input = tool.get("demo_input", "Productivity Demo")

    raw_recording = f"live_raw_{idx}.mp4"
    before_photo_img = ""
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

        display_num = f":{99 + (idx % 10)}"
        xvfb_proc = subprocess.Popen(
            ["Xvfb", display_num, "-screen", "0", "1080x1920x24", "-ac"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(1.3)

        os.environ["DISPLAY"] = display_num
        env = os.environ.copy()

        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument(f"--app={url}")
        opts.add_argument("--window-size=1080,1920")
        opts.add_argument("--window-position=0,0")
        opts.add_argument("--force-device-scale-factor=1.35")
        opts.add_argument("--hide-scrollbars")
        opts.add_argument("--disable-infobars")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        )

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(22)
        print(f"Capturing live demo [{idx + 1}]: {tool['tool_name']} ({url})...")
        time.sleep(3.5)

        current_url = (driver.current_url or "").lower()
        page_title = (driver.title or "").lower()
        body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 800);").lower()
        has_password = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        has_elements = driver.execute_script(
            "return document.querySelectorAll('canvas, input, textarea, button, a').length;"
        )

        is_blocked = (
            any(k in current_url for k in ["/login", "/signin", "/auth", "accounts."])
            or has_password
            or any(err in page_title or err in body_text for err in ERROR_INDICATORS)
            or (len(body_text.strip()) < 20 and has_elements < 3)
        )

        if is_blocked:
            print(f"Skipping blocked/login page: {url}")
            return False, "", ""

        inject_clean_enlarged_arrow_cursor(driver)
        time.sleep(0.4)

        if action_type in ("photo_brush", "photo_compress", "photo_upload"):
            before_photo_img = prepare_real_demo_photo(
                f"demo_before_{idx}.jpg", with_marker=(action_type == "photo_brush")
            )

        rec_proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0",
                "-video_size", "1080x1920", "-framerate", "30", "-i", display_num,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", raw_recording
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(0.6)

        wait_scale = 0.65 if quick_mode else 1.0

        if action_type in ("photo_brush", "photo_compress", "photo_upload"):
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs and before_photo_img:
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(520, 760);")
                time.sleep(0.45)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                file_inputs[0].send_keys(before_photo_img)
                time.sleep(2.4 * wait_scale)
                click_matching_buttons(
                    driver,
                    ["continue with sd", "continue", "skip", "accept", "resize", "compress", "crop", "got it"],
                    max_clicks=2,
                    pause_after=1.4
                )

                if action_type == "photo_brush":
                    canvases = [
                        c for c in driver.find_elements(By.TAG_NAME, "canvas")
                        if c.is_displayed() and c.size.get("width", 0) > 180
                    ]
                    if canvases:
                        cv = canvases[0]
                        loc = cv.location
                        cx = loc["x"] + cv.size["width"] // 2
                        cy = loc["y"] + cv.size["height"] // 2
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx}, {cy});")
                        time.sleep(0.4)
                        actions = ActionChains(driver)
                        actions.move_to_element_with_offset(cv, 0, 0).click_and_hold()
                        for dx, dy in [(45, 0), (-90, 22), (90, 22), (-90, -44), (55, 0)]:
                            actions.move_by_offset(dx, dy)
                            driver.execute_script(
                                f"if(window.moveBotCursor) window.moveBotCursor({cx + dx}, {cy + dy});"
                            )
                        actions.release().perform()
                        time.sleep(5.0 * wait_scale)
                elif action_type == "photo_compress":
                    time.sleep(2.2 * wait_scale)
                    actions = ActionChains(driver)
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(340, 880);")
                    actions.move_by_offset(540, 880).click_and_hold().move_by_offset(-200, 0)
                    actions.move_by_offset(380, 0).move_by_offset(-180, 0).release().perform()
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(680, 880);")
                    time.sleep(3.5 * wait_scale)
                else:
                    time.sleep(4.2 * wait_scale)

        elif action_type == "pdf_upload":
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs:
                sample_pdf = prepare_real_demo_pdf(f"demo_doc_{idx}.pdf")
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(520, 740);")
                time.sleep(0.45)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                file_inputs[0].send_keys(sample_pdf)
                time.sleep(2.6 * wait_scale)
                click_matching_buttons(
                    driver, ["merge", "split", "compress", "convert", "process", "continue"],
                    max_clicks=1, pause_after=3.5 * wait_scale
                )

        elif action_type == "canvas_draw":
            canvases = [c for c in driver.find_elements(By.TAG_NAME, "canvas") if c.is_displayed()]
            if canvases:
                cv = canvases[0]
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(420, 640);")
                time.sleep(0.4)
                actions = ActionChains(driver)
                actions.move_to_element_with_offset(cv, -130, -90).click_and_hold().move_by_offset(260, 0)
                actions.move_by_offset(0, 160).move_by_offset(-260, 0).move_by_offset(0, -160).release().perform()
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(660, 800);")
                time.sleep(0.8)
                actions.move_to_element_with_offset(cv, 0, 80).click_and_hold().move_by_offset(0, 150).release().perform()
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(540, 960);")
                time.sleep(3.5 * wait_scale)

        elif action_type == "sketch_replay":
            canvases = [c for c in driver.find_elements(By.TAG_NAME, "canvas") if c.is_displayed()]
            if canvases:
                cv = canvases[0]
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(440, 620);")
                actions = ActionChains(driver)
                actions.move_to_element_with_offset(cv, -110, 40).click_and_hold().move_by_offset(110, -140)
                actions.move_by_offset(110, 140).move_by_offset(-220, 0).release().perform()
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(640, 740);")
                time.sleep(0.8)
                click_matching_buttons(driver, ["play", "replay"], max_clicks=1, pause_after=3.5 * wait_scale)

        elif action_type == "spacebar_palette":
            body = driver.find_element(By.TAG_NAME, "body")
            for step in range(4):
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({260 + step * 170}, 780);")
                body.send_keys(Keys.SPACE)
                time.sleep(1.5 * wait_scale)

        elif action_type == "diff_compare":
            textareas = [t for t in driver.find_elements(By.TAG_NAME, "textarea") if t.is_displayed()]
            if len(textareas) >= 2:
                move_and_click_element(driver, textareas[0], pause_after=0.3)
                textareas[0].send_keys("Delivery within 30 business days.\nStandard warranty: 12 months.\nFee: $49/month.")
                move_and_click_element(driver, textareas[1], pause_after=0.3)
                textareas[1].send_keys("Delivery within 5 business days.\nExtended warranty: 24 months.\nFee: $0/month.")
                click_matching_buttons(
                    driver, ["find difference", "compare", "diff"], max_clicks=1, pause_after=3.5 * wait_scale
                )

        elif action_type in ("code_card", "math_plot", "qr_generate", "text_type"):
            inputs = [
                el for el in driver.find_elements(
                    By.CSS_SELECTOR,
                    "textarea, input[type='text'], input[type='url'], input:not([type]), [contenteditable='true']"
                )
                if el.is_displayed() and el.size.get("width", 0) > 80
            ]
            if inputs:
                target = inputs[0]
                move_and_click_element(driver, target, pause_after=0.3)
                target.send_keys(Keys.CONTROL, "a")
                target.send_keys(Keys.BACKSPACE)
                for ch in demo_input[:75]:
                    target.send_keys(ch)
                    time.sleep(0.022)
                target.send_keys(Keys.RETURN)
                time.sleep(0.9)
                if action_type == "code_card":
                    click_matching_buttons(
                        driver, ["dark", "theme", "background", "padding"], max_clicks=1, pause_after=2.5 * wait_scale
                    )
                elif action_type == "qr_generate":
                    click_matching_buttons(
                        driver, ["create", "generate", "qr"], max_clicks=1, pause_after=2.5 * wait_scale
                    )
                elif action_type == "text_type":
                    click_matching_buttons(
                        driver, ["format", "validate", "check", "title case", "process", "solve"],
                        max_clicks=1, pause_after=2.5 * wait_scale
                    )
                else:
                    time.sleep(3.5 * wait_scale)

        elif action_type == "graph_explore":
            driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(540, 760);")
            time.sleep(1.1)
            actions = ActionChains(driver)
            actions.move_by_offset(540, 760).click_and_hold().move_by_offset(-140, -90)
            actions.move_by_offset(240, 120).release().perform()
            driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(640, 820);")
            time.sleep(3.2 * wait_scale)

        elif action_type == "photopea_canvas":
            click_matching_buttons(
                driver, ["start using photopea", "start using vectorpea", "new project", "create"],
                max_clicks=2, pause_after=1.4
            )
            canvases = [c for c in driver.find_elements(By.TAG_NAME, "canvas") if c.is_displayed()]
            if canvases:
                actions = ActionChains(driver)
                actions.move_to_element_with_offset(canvases[0], 0, 0).click_and_hold()
                actions.move_by_offset(140, 60).move_by_offset(-90, 110).release().perform()
            time.sleep(3.0 * wait_scale)

        elif action_type == "button_demo":
            clicked = click_matching_buttons(
                driver, ["generate", "random", "try", "preview", "start", "demo", "create", "play"],
                max_clicks=2, pause_after=1.8 * wait_scale
            )
            if not clicked:
                driver.execute_script("window.scrollBy({top: 320, behavior: 'smooth'});")
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(520, 760);")
                time.sleep(3.0 * wait_scale)
        else:
            for step in range(3):
                driver.execute_script("window.scrollBy({top: 260, behavior: 'smooth'});")
                driver.execute_script(
                    f"if(window.moveBotCursor) window.moveBotCursor({360 + step * 110}, {620 + step * 80});"
                )
                time.sleep(1.4 * wait_scale)

        time.sleep(1.1)
        rec_proc.send_signal(signal.SIGINT)
        rec_proc.wait(timeout=10)
        rec_proc = None

        if os.path.exists(raw_recording) and os.path.getsize(raw_recording) > 65000:
            success = True
            print(f"Captured crisp demo for {tool['tool_name']} ({os.path.getsize(raw_recording)} bytes).")

    except Exception as e:
        print(f"Capture error on {tool.get('tool_name')}: {e}")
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

    return success, raw_recording, before_photo_img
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
                "[0:v]scale=1080:1920,boxblur=16:2,eq=brightness=-0.30[bg];"
                "[0:v]scale=900:900[fg];"
                "[bg][fg]overlay=(W-w)/2:530,"
                "drawtext=text='BEFORE':fontcolor=white:fontsize=46:box=1:boxcolor=0xef4444@0.92:"
                "boxborderw=14:x=(w-text_w)/2:y=430,"
                "format=yuv420p[v]",
                "-map", "[v]", "-t", "2.0", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "17",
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
        t_dom = tool.get("tool_domain", "").strip().split("/")[0]
        norm_name = re.sub(r"[^a-z0-9]", "", t_name.lower())
        norm_dom = re.sub(r"[^a-z0-9]", "", t_dom.split(".")[0].lower())
        raw_label = (
            f"{prefix}{t_dom}"
            if (not t_name or norm_name == norm_dom or norm_dom in norm_name)
            else f"{prefix}{t_name} - {t_dom}"
        )
        label_txt = clean_ffmpeg_text(raw_label, 32)

        cmd_r = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", raw_vid
        ]
        rec_dur = max(2.0, float(subprocess.check_output(cmd_r).decode().strip()))
        trim_start = 0.6 if rec_dur > 4.0 else 0.0
        usable = max(1.5, rec_dur - trim_start)
        pts = round(seg_dur / usable, 4)

        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", str(trim_start), "-i", raw_vid,
                "-vf",
                f"setpts={pts}*PTS,crop=1080:1880:0:40,scale=1080:1920:flags=lanczos,"
                f"drawtext=text='{label_txt}':fontcolor={badge_bg}:fontsize=34:box=1:boxcolor=black@0.88:"
                f"boxborderw=14:x=(w-text_w)/2:y=115,"
                f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.85:fontsize=26:x=(w-text_w)/2:y=192,"
                f"fps=30,setsar=1,format=yuv420p",
                "-t", str(seg_dur), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "17",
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
        "0.042*sin(2*PI*293.66*t)*(0.6+0.4*sin(2*PI*3*t))+"
        "0.030*sin(2*PI*369.99*t)+"
        "0.030*sin(2*PI*440.00*t)*(0.5+0.5*cos(2*PI*1.5*t))"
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
            "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", output_file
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
            "description": (
                f"{metadata['description']}\n\nFeatured:\n{tools_desc}\n"
                f"All links in bio.\n#aitools #websites #shortcuts #productivity"
            ),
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
    print("Starting video creation v11.1 (76 Verified Tools + Crisp Arrow Pointer + 21-Day Rotation)...")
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
        print(f"Attempt {attempt + 1} incomplete. Retrying with another verified tool...")

    if not captured:
        raise RuntimeError("Nessun sito ha superato la registrazione interattiva: nessun video pubblicato.")

    if len(active_tools) != planned_count:
        print(f"Re-syncing voice script to match {len(active_tools)} verified tools...")
        synced_plan = generate_verified_script(active_tools, chosen_angle, winning_hooks, history)
        if synced_plan:
            plan.update(synced_plan)

    audio_file, vtt_file = generate_voice_and_subs(plan["script_text"], chosen_voice["voice"])
    cmd_dur = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_file
    ]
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
    print("Workflow v11.1 completed!")
