import os
import re
import html
import time
import random
import signal
import datetime
import subprocess
import json
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# 1. Configurazione API da GitHub Secrets
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
YT_CLIENT_ID = os.getenv("YT_CLIENT_ID")
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN")

client = genai.Client(api_key=GEMINI_KEY)
HISTORY_FILE = "history.json"
BEACONS_FILE = "beacons_links.md"
HTML_PAGE_FILE = "index.html"

NICHES = [
    "Browser-based image compression and format conversion tools (like Squoosh.app)",
    "Free online photo editors and object removers (like Photopea, Cleanup.pictures)",
    "Interactive code snippet image generators (like Carbon.now.sh, Ray.so)",
    "Online text comparison and diff checker tools (like Diffchecker.com)",
    "AI paraphrasing and writing clarity tools with instant public editor (like QuillBot)",
    "Interactive JSON, CSV, and data tree visualizers (like JSONCrack.com)",
    "Free online whiteboard and diagramming tools with zero login (like Excalidraw.com)",
    "Instant color palette generators with live interactive preview (like Coolors.co)",
    "Browser-based QR code generators with instant live customization",
    "Free PDF merging, splitting, and compression web tools (like PDF24.org, iLovePDF)",
    "Online regex testers and SQL/code formatters with live output",
    "Browser-based audio trimmers, vocal removers, and sound generators",
    "Free online OCR and text-to-speech sandboxes",
    "Interactive math, graphing, and unit conversion calculators (like Desmos.com)",
    "Website speed, responsive viewport, and SEO meta preview tools",
    "Markdown editors, resume builders, and instant invoice generators"
]

SCRIPT_STYLES = [
    {
        "name": "Live Demo First",
        "instruction": "Open immediately with what happens on screen: 'Watch how this free website transforms your work in three seconds.' Keep it punchy and visual.",
        "voice": "en-US-AndrewNeural",
        "accent_ass": "&H0000FFFF&",
        "badge_color": "yellow"
    },
    {
        "name": "Subscription Killer",
        "instruction": "Open with: 'Stop paying monthly fees when this free website does it right in your browser.' Walk through the live demo.",
        "voice": "en-US-BrianNeural",
        "accent_ass": "&H00FFFF00&",
        "badge_color": "cyan"
    },
    {
        "name": "Unfair Advantage",
        "instruction": "Open with: 'If you work on a computer every day, bookmark this free site immediately.' Explain what the viewer is seeing on screen.",
        "voice": "en-US-EmmaNeural",
        "accent_ass": "&H0066FF66&",
        "badge_color": "0x66FF66"
    }
]

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "403 forbidden", "502 bad gateway"
]

def clean_ffmpeg_text(text, max_len=30):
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
    md_lines = [
        "# 🔗 DailyWebShortcuts — All Tools",
        ""
    ]
    cards_html = []

    for item in reversed(history_list[-200:]):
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

    final_html = page_template.replace("__CARDS_HTML__", "\n".join(cards_html))
    with open(HTML_PAGE_FILE, "w", encoding="utf-8") as f:
        f.write(final_html)
    print(f"Updated {BEACONS_FILE} and {HTML_PAGE_FILE} with {len(history_list)} tools.")

def save_history(history_list, new_entry):
    history_list.append(new_entry)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history_list[-500:], f, indent=2, ensure_ascii=False)
    print(f"Saved '{new_entry['tool_name']}' to {HISTORY_FILE}.")
    update_public_pages(history_list)
# 2. Generazione Script + Dati Reali + Pulsante Link-in-Bio
def generate_script(style, history, extra_banned=None):
    chosen_niche = random.choice(NICHES)
    past_tools = [item.get("tool_name", "") for item in history[-150:] if item.get("tool_name")]
    past_domains = [item.get("tool_domain", "") for item in history[-150:] if item.get("tool_domain")]
    if extra_banned:
        past_domains.extend(extra_banned)

    print(f"Niche: {chosen_niche} | Style: {style['name']} | Tracked history: {len(past_tools)}")

    prompt = f"""
    You are a top tech YouTube Shorts creator filming live screen-recorded demos of useful websites.
    Target niche: {chosen_niche}.
    Narrative style: {style['instruction']}
    
    FORBIDDEN ALREADY-COVERED TOOLS:
    {json.dumps(past_tools)}
    
    FORBIDDEN ALREADY-COVERED DOMAINS:
    {json.dumps(past_domains)}
    
    Task:
    Pick ONE real, genuinely useful free web tool in the target niche NOT in the forbidden lists.
    CRITICAL RULES:
    1. The website MUST work directly on its public homepage WITHOUT forcing a login/signup wall first (e.g., an interactive editor, calculator, converter, generator, or live sandbox).
    2. "tool_url" MUST be the exact root homepage URL ONLY (e.g., "https://squoosh.app", "https://excalidraw.com", "https://diffchecker.com").
    3. Provide "demo_text_input": a realistic, concise string or code/data snippet (max 60 chars) that our browser bot will actually type into the site's visible input box or search bar during the live screen recording!
    4. Provide "beacons_label": a clean button title with 1 relevant emoji for our link-in-bio page (e.g. "🎨 Coolors — Instant Color Palette Generator").
    5. Write a crisp 27-to-33-second voiceover script (75-88 words) narrating the live demo and ending with: "Save this shortcut before you lose it, and check the link in my bio for more daily tools!"
    
    Format strictly as a valid JSON object:
    {{
      "tool_name": "Exact Tool Name",
      "tool_domain": "example.com",
      "tool_url": "https://example.com",
      "topic_angle": "4-word specific use case",
      "beacons_label": "⚡ Tool Name — Short Clear Benefit",
      "cover_line_1": "FIRST LINE MAX 15 CHARS",
      "cover_line_2": "SECOND LINE MAX 15 CHARS",
      "demo_text_input": "Realistic text/formula/URL to type into the site",
      "script_text": "Spoken voiceover script (clean plain text, no emojis, no asterisks)",
      "tags": ["tag1", "tag2", "tag3"],
      "title": "Curiosity-driven YouTube Shorts title under 75 characters",
      "description": "2-sentence description explaining the tool and its benefit #shorts #aitools #websites #productivity"
    }}
    """
    models_to_try = [
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-2.5-flash-lite"
    ]
    last_error = None

    for model_name in models_to_try:
        for attempt in range(2):
            try:
                print(f"Trying model {model_name} (attempt {attempt + 1})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config={"response_mime_type": "application/json"}
                )
                raw_text = response.text.strip()
                if raw_text.startswith("```"):
                    raw_text = raw_text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
                data = json.loads(raw_text)
                raw_url = data.get("tool_url", "").strip()
                match = re.match(r"^(https?://[^/]+)", raw_url)
                if match:
                    data["tool_url"] = match.group(1)
                return data
            except Exception as e:
                print(f"Temporary error with {model_name}: {e}")
                last_error = e
                time.sleep(10)

    raise RuntimeError(f"All Gemini models failed after retries: {last_error}")

# 3. Generazione Voce Neurale (WAV 44.1kHz stereo) e Sottotitoli Karaoke
def generate_voice_and_subs(text, voice, output_wav="voice.wav", output_vtt="subs.vtt"):
    print(f"Generating voice ({voice}) and subtitles...")
    clean_speech = re.sub(r"\s+", " ", text).strip()
    raw_mp3 = "raw_voice.mp3"
    subprocess.run(
        [
            "edge-tts",
            "--voice", voice,
            "--rate=+9%",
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
Style: Default,Liberation Sans,72,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,420,1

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

                        styled_words = []
                        for j, w in enumerate(ch):
                            if j == w_idx:
                                styled_words.append(rf"{{\c{accent_ass}}}{w}{{\c&H00FFFFFF&}}")
                            else:
                                styled_words.append(w)

                        events.append(
                            f"Dialogue: 0,{seconds_to_ass_time(word_t)},{seconds_to_ass_time(w_end)},Default,,0,0,0,,{' '.join(styled_words)}"
                        )
                        word_t = w_end

                    curr_t = min(end_sec, curr_t + ch_dur)
                break

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return ass_path
        # 4. Registrazione Video Reale in Diretta mentre il Bot Usa il Sito (Xvfb + Google Chrome + FFmpeg x11grab)
def attempt_live_browser_capture(url, demo_text):
    raw_recording = "live_browser_raw.mp4"
    first_frame_img = "live_hero.png"
    has_live_video = False

    xvfb_proc = None
    rec_proc = None
    driver = None

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.common.action_chains import ActionChains

        display_num = ":99"
        xvfb_proc = subprocess.Popen(
            ["Xvfb", display_num, "-screen", "0", "1080x1920x24", "-ac"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(1.5)

        os.environ["DISPLAY"] = display_num
        env = os.environ.copy()

        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--window-size=1080,1920")
        opts.add_argument("--window-position=0,0")
        opts.add_argument("--disable-infobars")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(22)
        print(f"Opening {url} in live 1080x1920 Chrome window...")
        driver.get(url)
        time.sleep(3.5)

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
                    'iframe[src*="consent" i]', 'iframe[src*="cookie" i]',
                    '[role="dialog"]', '[aria-modal="true"]'
                ];
                selectors.forEach(sel => document.querySelectorAll(sel).forEach(el => el.remove()));
                document.body.style.overflow = 'auto';

                const ptr = document.createElement('div');
                ptr.id = 'bot-cursor';
                ptr.style.cssText = 'position:fixed;width:30px;height:30px;border-radius:50%;background:rgba(250,204,21,0.9);border:4px solid #000;z-index:999999;pointer-events:none;transition:all 0.35s ease;top:420px;left:540px;';
                document.body.appendChild(ptr);
                window.moveBotCursor = (x, y) => { ptr.style.left = x + 'px'; ptr.style.top = y + 'px'; };
            """)
            time.sleep(0.5)
            driver.save_screenshot(first_frame_img)

            print("Recording live browser interaction via x11grab...")
            rec_proc = subprocess.Popen(
                [
                    "ffmpeg", "-y", "-f", "x11grab", "-video_size", "1080x1920",
                    "-framerate", "30", "-i", display_num,
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", raw_recording
                ],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            time.sleep(1.2)

            interacted = False

            # Azione 0: Upload file intelligente nel formato esatto accettato dal sito (PDF, JPG o PNG con testo reale)
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs:
                try:
                    accept_attr = (file_inputs[0].get_attribute("accept") or "").lower()
                    if "pdf" in accept_attr and "image" not in accept_attr and "jpg" not in accept_attr and "png" not in accept_attr:
                        sample_file = os.path.abspath("invoice_sample_2026.pdf")
                        pdf_bytes = (
                            b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
                            b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
                            b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
                            b"4 0 obj<< /Length 68 >>stream\nBT /F1 24 Tf 72 700 Td (INVOICE #2026-089 - TOTAL $1,450.00) Tj ET\nendstream\nendobj\n"
                            b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
                            b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000241 00000 n \n0000000359 00000 n \n"
                            b"trailer<< /Size 6 /Root 1 0 R >>\nstartxref\n429\n%%EOF"
                        )
                        with open(sample_file, "wb") as pf:
                            pf.write(pdf_bytes)
                    else:
                        sample_file = os.path.abspath("document_scan_sample.jpg")
                        subprocess.run(
                            [
                                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=white:s=1280x720:rate=1",
                                "-vf", "drawtext=text='INVOICE #2026 - QUARTERLY REPORT SUMMARY':fontcolor=black:fontsize=44:x=120:y=320",
                                "-vframes", "1", sample_file
                            ],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            check=True
                        )

                    file_inputs[0].send_keys(sample_file)
                    interacted = True
                    print(f"Uploaded matching sample file ({os.path.basename(sample_file)}) into the website!")
                    time.sleep(4.0)
                except Exception as e:
                    print(f"File upload skipped: {e}")

            # Azione 1: Se non c'è upload file, cerca un campo di testo/textarea visibile e digita davvero
            if not interacted:
                inputs = driver.find_elements(By.CSS_SELECTOR, "textarea, input[type='text'], input:not([type]), [contenteditable='true']")
                for el in inputs:
                    try:
                        if el.is_displayed() and el.size.get("width", 0) > 100 and el.size.get("height", 0) > 20:
                            loc = el.location
                            driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({loc['x'] + 40}, {loc['y'] + 20});")
                            time.sleep(0.5)
                            el.click()
                            time.sleep(0.3)
                            el.send_keys(Keys.CONTROL, "a")
                            el.send_keys(Keys.BACKSPACE)
                            for ch in demo_text[:55]:
                                el.send_keys(ch)
                                time.sleep(0.04)
                            time.sleep(0.6)
                            el.send_keys(Keys.RETURN)
                            interacted = True
                            print("Successfully typed live demo input into the website!")
                            break
                    except Exception:
                        continue

            # Azione 2: Clicca su eventuali pulsanti Convert / Process / Start / Demo
            buttons = driver.find_elements(By.CSS_SELECTOR, "button, a[role='button'], input[type='submit']")
            for btn in buttons[:12]:
                try:
                    txt = (btn.text or btn.get_attribute("value") or "").lower()
                    if btn.is_displayed() and any(k in txt for k in ["convert", "extract", "process", "try", "demo", "start", "generate", "create"]):
                        loc = btn.location
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({loc['x'] + 30}, {loc['y'] + 15});")
                        time.sleep(0.6)
                        btn.click()
                        print(f"Clicked action button: {txt}")
                        time.sleep(2.5)
                        break
                except Exception:
                    continue

            # Azione 3: Interazione su canvas se presente
            canvases = driver.find_elements(By.TAG_NAME, "canvas")
            if canvases and canvases[0].is_displayed():
                try:
                    actions = ActionChains(driver)
                    actions.move_to_element_with_offset(canvases[0], 180, 260).click_and_hold().move_by_offset(220, 90).move_by_offset(-110, 140).release().perform()
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(480, 720);")
                    print("Interacted directly with live HTML5 canvas!")
                except Exception:
                    pass

            time.sleep(2.0)

            # Azione 4: Scorrimento fluido per mostrare il risultato
            for step in range(4):
                driver.execute_script("window.scrollBy({top: 280, behavior: 'smooth'});")
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({300 + step * 95}, {620 + step * 55});")
                time.sleep(1.2)

            time.sleep(1.5)
            rec_proc.send_signal(signal.SIGINT)
            rec_proc.wait(timeout=10)
            rec_proc = None

            if os.path.exists(raw_recording) and os.path.getsize(raw_recording) > 80000:
                has_live_video = True
                print(f"Live browser video captured successfully ({os.path.getsize(raw_recording)} bytes)!")
        else:
            print(f"Site blocked or login-walled ({url}): title='{page_title}', url='{current_url}'.")

    except Exception as e:
        print(f"Live browser capture error ({e}).")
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

    return has_live_video, raw_recording, first_frame_img

def build_final_clips(has_live_video, raw_recording, first_frame_img, data, style, total_duration):
    line1 = clean_ffmpeg_text(data.get("cover_line_1", "SECRET AI TOOL"), 18) or "SECRET AI TOOL"
    line2 = clean_ffmpeg_text(data.get("cover_line_2", "100% FREE"), 18) or "100% FREE"
    tool_badge = clean_ffmpeg_text(data.get("tool_name", "WEB SHORTCUT"), 22)
    domain_text = clean_ffmpeg_text(data.get("tool_domain", ""), 26).lower()
    badge_bg = style["badge_color"]

    cover_file = "scene_1_cover.mp4"
    if os.path.exists(first_frame_img) and os.path.getsize(first_frame_img) > 15000:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", first_frame_img,
                "-filter_complex",
                f"[0:v]scale=1080:1920,boxblur=14:2,eq=brightness=-0.35[bg];"
                f"[0:v]scale=880:-1[fg];"
                f"[bg][fg]overlay=(W-w)/2:640,"
                f"drawtext=text='{line1}':fontcolor={badge_bg}:fontsize=66:borderw=5:bordercolor=black:x=(w-text_w)/2:y=195,"
                f"drawtext=text='{line2}':fontcolor=white:fontsize=64:borderw=5:bordercolor=black:x=(w-text_w)/2:y=285,"
                f"drawtext=text='{tool_badge}':fontcolor=black:fontsize=42:box=1:boxcolor={badge_bg}:boxborderw=14:x=(w-text_w)/2:y=415,"
                f"format=yuv420p[v]",
                "-map", "[v]", "-t", "1.8", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", cover_file
            ],
            check=True
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0f172a:s=1080x1920:r=30:d=1.8",
                "-vf",
                f"drawbox=x=80:y=500:w=920:h=560:color=0x1e293b@0.95:t=fill,"
                f"drawtext=text='{line1}':fontcolor={badge_bg}:fontsize=68:borderw=5:bordercolor=black:x=(w-text_w)/2:y=590,"
                f"drawtext=text='{line2}':fontcolor=white:fontsize=66:borderw=5:bordercolor=black:x=(w-text_w)/2:y=690,"
                f"drawtext=text='{tool_badge}':fontcolor=black:fontsize=44:box=1:boxcolor={badge_bg}:boxborderw=16:x=(w-text_w)/2:y=850,"
                f"format=yuv420p",
                "-t", "1.8", "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000",
                "-pix_fmt", "yuv420p", cover_file
            ],
            check=True
        )

    body_duration = max(12.0, total_duration - 1.7)
    body_file = "scene_2_live_demo.mp4"

    if has_live_video:
        cmd_r = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", raw_recording
        ]
        rec_dur = max(2.0, float(subprocess.check_output(cmd_r).decode().strip()))
        pts_factor = round(body_duration / rec_dur, 4)

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", raw_recording,
                "-vf", f"setpts={pts_factor}*PTS,scale=1080:1920,eq=brightness=-0.06:contrast=1.06,fps=30,setsar=1,format=yuv420p",
                "-t", str(body_duration), "-an", "-c:v", "libx264", "-preset", "fast",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", body_file
            ],
            check=True
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x0b1120:s=1080x1920:r=30:d={body_duration}",
                "-vf",
                f"drawbox=x=80:y=440:w=920:h=380:color=0x1e293b@0.96:t=fill,"
                f"drawtext=text='https\\://{domain_text}':fontcolor=white:fontsize=34:x=(w-text_w)/2:y=510,"
                f"drawtext=text='{tool_badge}':fontcolor={badge_bg}:fontsize=62:x=(w-text_w)/2:y=610,"
                f"format=yuv420p",
                "-t", str(body_duration), "-an", "-c:v", "libx264", "-preset", "fast",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", body_file
            ],
            check=True
        )

    return [cover_file, body_file]

# 5. Montaggio Finale 9:16 + Sottotitoli Karaoke + Musica Lo-Fi Udibile
def render_final_video(audio_file, ass_file, clip_files, data, style, duration, output_file="final_short.mp4"):
    print("Rendering final Full HD 9:16 live-demo video...")
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    safe_tool = clean_ffmpeg_text(data.get("tool_name", "AI TOOL"), 22)
    safe_domain = clean_ffmpeg_text(data.get("tool_domain", ""), 26)
    badge_bg = style["badge_color"]

    bgm_expr = (
        "0.042*sin(2*PI*261.63*t)*(0.6+0.4*sin(2*PI*2*t))+"
        "0.032*sin(2*PI*329.63*t)+"
        "0.032*sin(2*PI*392.00*t)*(0.5+0.5*cos(2*PI*1*t))+"
        "0.022*sin(2*PI*493.88*t)*(0.5+0.5*sin(2*PI*0.5*t))"
    )

    filter_complex = (
        f"[0:v]ass={ass_file},"
        f"drawtext=text='LIVE DEMO\\: {safe_tool} ({safe_domain})':fontcolor={badge_bg}:fontsize=32:box=1:boxcolor=black@0.88:boxborderw=12:x=(w-text_w)/2:y=135:enable='gt(t,1.8)',"
        f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.80:fontsize=28:x=(w-text_w)/2:y=220:enable='gt(t,1.8)',"
        f"format=yuv420p[v];"
        f"aevalsrc='{bgm_expr}':d={duration + 1}:s=44100,"
        f"highpass=f=180,lowpass=f=1800,aformat=sample_rates=44100:channel_layouts=stereo[bgm];"
        f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.15[voice];"
        f"[voice][bgm]amix=inputs=2:duration=first:normalize=0[a]"
    )

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", "inputs.txt", "-i", audio_file,
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "[a]", "-t", str(duration),
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", output_file
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    return output_file

# 6. Caricamento Automatico su YouTube Shorts
def upload_to_youtube(video_path, metadata):
    creds = Credentials(
        token=None,
        refresh_token=YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YT_CLIENT_ID,
        client_secret=YT_CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )

    youtube = build("youtube", "v3", credentials=creds)
    
    body = {
        "snippet": {
            "title": f"{metadata['title'][:88]} #shorts",
            "description": f"{metadata['description']}\n\nTool featured: {metadata['tool_name']} ({metadata.get('tool_domain', '')})\nMore daily tools in bio.\n#aitools #websites #shortcuts #productivity",
            "categoryId": "28",
            "tags": metadata.get("tags", []) + ["shorts", "ai tools", "useful websites", "productivity"]
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }
    
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploading... {int(status.progress() * 100)}%")
    print(f"Video uploaded successfully! Video ID: {response['id']}")
    return response["id"]

if __name__ == "__main__":
    print("Starting video creation v7.5 (Auto-Updating GitHub Pages + Smart Upload + Live Browser)...")
    history = load_history()
    chosen_style = random.choice(SCRIPT_STYLES)
    
    extra_banned = []
    data = None
    has_live_video = False
    raw_recording = "live_browser_raw.mp4"
    first_frame_img = "live_hero.png"

    for site_try in range(2):
        data = generate_script(chosen_style, history, extra_banned=extra_banned)
        print(f"Attempt {site_try + 1} - Selected interactive tool: {data['tool_name']} ({data.get('tool_url', '')})")
        has_live_video, raw_recording, first_frame_img = attempt_live_browser_capture(
            data.get("tool_url", ""), data.get("demo_text_input", "Productivity Demo")
        )
        if has_live_video:
            break
        extra_banned.append(data.get("tool_domain", ""))
        print("Retrying with a different interactive tool...")

    audio_file, vtt_file = generate_voice_and_subs(data["script_text"], chosen_style["voice"])
    cmd_dur = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_file
    ]
   duration = float(subprocess.check_output(cmd_dur).decode().strip())
    ass_file = vtt_to_ass(vtt_file, chosen_style["accent_ass"])
    
    live_clips = build_final_clips(has_live_video, raw_recording, first_frame_img, data, chosen_style, duration)
    final_video = render_final_video(audio_file, ass_file, live_clips, data, chosen_style, duration)
    video_id = upload_to_youtube(final_video, data)

    save_history(history, {
        "date": datetime.datetime.utcnow().strftime("%Y-%m-%d"),
        "video_id": video_id,
        "tool_name": data.get("tool_name", ""),
        "tool_domain": data.get("tool_domain", ""),
        "tool_url": data.get("tool_url", ""),
        "topic_angle": data.get("topic_angle", ""),
        "beacons_label": data.get("beacons_label", "")
    })
    print("Workflow completed!")
