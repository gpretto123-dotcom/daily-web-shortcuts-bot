import os
import re
import html
import time
import random
import datetime
import subprocess
import json
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
YT_CLIENT_ID = os.getenv("YT_CLIENT_ID")
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN")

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
    "End with a crisp punchline on cost: 'Zero downloads, zero subscriptions, right inside your browser.'",
    "End with a short follow prompt: 'Follow for a new free browser shortcut every single day.'",
    "End by repeating the exact website name clearly so viewers can type it straight into their browser.",
    "End with a clean utility wrap-up: 'Bookmark this one, because you will definitely need it sooner than you think.'"
]

VOICES = [
    {"voice": "en-US-AndrewMultilingualNeural", "accent_ass": "&H0000FFFF&", "badge": "yellow"},
    {"voice": "en-US-BrianMultilingualNeural", "accent_ass": "&H00FFFF00&", "badge": "cyan"},
    {"voice": "en-US-EmmaMultilingualNeural", "accent_ass": "&H0066FF66&", "badge": "0x66FF66"}
]

BGM_TRACKS = [
    "0.045*sin(2*PI*(220*lt(mod(t,8),2)+174.61*between(mod(t,8),2,4)+261.63*between(mod(t,8),4,6)+196.00*gte(mod(t,8),6))*t)*(0.65+0.35*sin(2*PI*2*t))+0.028*sin(2*PI*523.25*t)*(0.5+0.5*cos(2*PI*4*t))",
    "0.045*sin(2*PI*(261.63*lt(mod(t,8),2)+220.00*between(mod(t,8),2,4)+174.61*between(mod(t,8),4,6)+196.00*gte(mod(t,8),6))*t)*(0.6+0.4*sin(2*PI*2.5*t))+0.026*sin(2*PI*659.25*t)*(0.5+0.5*sin(2*PI*5*t))",
    "0.045*sin(2*PI*(293.66*lt(mod(t,8),2)+220.00*between(mod(t,8),2,4)+246.94*between(mod(t,8),4,6)+196.00*gte(mod(t,8),6))*t)*(0.65+0.35*cos(2*PI*2*t))+0.026*sin(2*PI*587.33*t)*(0.5+0.5*sin(2*PI*3*t))",
    "0.045*sin(2*PI*(164.81*lt(mod(t,8),2)+130.81*between(mod(t,8),2,4)+196.00*between(mod(t,8),4,6)+146.83*gte(mod(t,8),6))*t)*(0.7+0.3*sin(2*PI*3*t))+0.028*sin(2*PI*493.88*t)*(0.5+0.5*cos(2*PI*6*t))",
    "0.045*sin(2*PI*(246.94*lt(mod(t,8),2)+196.00*between(mod(t,8),2,4)+220.00*between(mod(t,8),4,6)+164.81*gte(mod(t,8),6))*t)*(0.6+0.4*sin(2*PI*2*t))+0.026*sin(2*PI*739.99*t)*(0.5+0.5*sin(2*PI*4*t))",
    "0.045*sin(2*PI*(196.00*lt(mod(t,8),2)+164.81*between(mod(t,8),2,4)+146.83*between(mod(t,8),4,6)+174.61*gte(mod(t,8),6))*t)*(0.65+0.35*sin(2*PI*1.8*t))+0.026*sin(2*PI*587.33*t)*(0.5+0.5*cos(2*PI*3.6*t))"
]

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

    discovered = []
    try:
        res = call_gemini_json(
            f"Suggest {count_needed + 2} real, genuinely useful, 100% free web apps/tools that work IMMEDIATELY in a mobile browser WITHOUT signup or login walls. "
            f"FORBIDDEN DOMAINS: {json.dumps(list(used_domains)[-120:])}. "
            "Return strictly valid JSON: {\"tools\": [{\"tool_name\": \"...\", \"tool_domain\": \"example.com\", \"tool_url\": \"https://example.com\", \"real_use\": \"short accurate description\", \"demo_input\": \"sample text if needed\"}]}"
        )
        for t in res.get("tools", []):
            dom = (t.get("tool_domain") or "").lower().strip()
            url = (t.get("tool_url") or "").strip()
            if dom and url.startswith("http") and dom not in used_domains:
                discovered.append(t)
    except Exception as e:
        print(f"Discovery fallback: {e}")

    if len(discovered) >= count_needed:
        return discovered[:count_needed]
    candidates = [t for t in VERIFIED_TOOLS if t["tool_domain"].lower() not in used_domains] or VERIFIED_TOOLS
    needed = count_needed - len(discovered)
    if candidates:
        discovered.extend(dict(t) for t in random.sample(candidates, min(needed, len(candidates))))
    return discovered[:count_needed]

def generate_content_plan(format_type, angle, winning_hooks, history, extra_banned=None):
    count_needed = 3 if format_type == "top3" else 1
    chosen_tools = select_fresh_verified_tools(history, count_needed, extra_banned=extra_banned)
    past_hooks = [item.get("hook_line", "") for item in history[-25:] if item.get("hook_line")]
    win_hint = f"Top performing hooks:\n{chr(10).join(winning_hooks)}" if winning_hooks else ""
    tools_brief = json.dumps([{"tool_name": t["tool_name"], "tool_domain": t["tool_domain"], "what_it_actually_does": t["real_use"]} for t in chosen_tools])
    mode_desc = "TOP 3 USEFUL WEBSITES (cover all 3 rapidly in exact order)" if len(chosen_tools) > 1 else "SINGLE LIVE SCREEN DEMO"

    prompt = f"""
    You are an authentic tech creator making a YouTube Short showing real screen demos of free websites.
    Format: {mode_desc}. Website(s): {tools_brief}.
    Hook angle: {angle['prompt']}
    {win_hint}
    FORBIDDEN OPENING HOOKS: {json.dumps(past_hooks)}
    RULES:
    1. Cover ONLY the {len(chosen_tools)} website(s) above in exact order, describing ONLY their true function.
    2. Write natural spoken English (72-85 words) with crisp short sentences (6-10 words each) like a real creator.
    3. Say clean spoken brand names (e.g. "Small PDF", "World Time Buddy") instead of URLs with slashes or underscores.
    4. Closing style: {random.choice(OUTRO_ANGLES)}
    Return strictly JSON: {{"hook_line":"...","script_text":"...","tags":["ai tools","useful websites","productivity"],"title":"...","description":"..."}}
    """
    meta = call_gemini_json(prompt)
    for t in chosen_tools:
        t["topic_angle"] = t["real_use"]
    meta["tools"] = chosen_tools
    return meta

def generate_verified_script(active_tools, angle, winning_hooks, history):
    past_hooks = [item.get("hook_line", "") for item in history[-25:] if item.get("hook_line")]
    tools_brief = json.dumps([{"tool_name": t["tool_name"], "tool_domain": t["tool_domain"], "what_it_actually_does": t.get("real_use", "")} for t in active_tools])
    n = len(active_tools)
    prompt = f"""
    Write a natural spoken YouTube Short script (70-82 words) covering ONLY these {n} website(s) in exact order: {tools_brief}.
    Hook angle: {angle['prompt']}. FORBIDDEN HOOKS: {json.dumps(past_hooks)}.
    Say clean spoken brand names (never raw URLs with slashes/underscores) and end with: "Save this before you lose it, and grab all links in my bio!"
    Return strictly JSON: {{"hook_line":"...","script_text":"...","tags":["ai tools","useful websites","productivity"],"title":"...","description":"..."}}
    """
    try:
        return call_gemini_json(prompt)
    except Exception:
        return None

def generate_voice_and_subs(text, voice, output_wav="voice.wav", output_vtt="subs.vtt"):
    clean_speech = re.sub(r"\s+", " ", text).strip()
    raw_mp3 = "raw_voice.mp3"
    subprocess.run(["edge-tts", "--voice", voice, "--rate=+7%", "--text", clean_speech, "--write-media", raw_mp3, "--write-subtitles", output_vtt], check=True)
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

from capture import capture_single_tool_demo, build_video_sequence

def render_final_video(audio_file, ass_file, clip_files, duration, output_file="final_short.mp4"):
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    bgm_expr = random.choice(BGM_TRACKS)
    filter_complex = (
        f"[0:v]ass={ass_file},format=yuv420p[v];"
        f"aevalsrc='{bgm_expr}':d={duration + 1}:s=44100,"
        f"highpass=f=140,lowpass=f=1800,aformat=sample_rates=44100:channel_layouts=stereo[bgm];"
        f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.20[voice];"
        f"[voice][bgm]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "inputs.txt", "-i", audio_file,
        "-filter_complex", filter_complex, "-map", "[v]", "-map", "[a]", "-t", str(duration),
        "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", output_file
    ], check=True)

    video_dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", output_file
    ]).decode().strip())
    if video_dur < duration - 0.5:
        raise RuntimeError(f"Video troncato: {video_dur:.1f}s contro {duration:.1f}s di audio")
    return output_file

def upload_to_youtube(video_path, metadata, tools_list):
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
            "privacyStatus": "unlisted",
            "selfDeclaredMadeForKids": False
        }
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    print(f"Uploaded Short! Video ID: {response['id']}")
    return response["id"]

if __name__ == "__main__":
    print("Starting video creation v13.0 (Human-Editor Engine + Unlisted Test Mode)...")
    history = load_history()
    chosen_format, chosen_angle, winning_hooks = analyze_performance_and_pick_strategy(history)
    chosen_voice = random.choice(VOICES)

    banned_domains = []
    plan, captured, active_tools, planned_count = None, [], [], 1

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
        print(f"Attempt {attempt + 1} incomplete. Retrying...")

    if not captured:
        raise RuntimeError("Nessun sito ha superato la registrazione interattiva.")

    if len(active_tools) != planned_count:
        synced_plan = generate_verified_script(active_tools, chosen_angle, winning_hooks, history)
        if synced_plan:
            plan.update(synced_plan)

    audio_file, vtt_file = generate_voice_and_subs(plan["script_text"], chosen_voice["voice"])
    duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_file]).decode().strip())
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
    print("Workflow v13.0 completed!")
