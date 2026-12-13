import os
import re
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

def save_history(history_list, new_entry):
    history_list.append(new_entry)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history_list[-500:], f, indent=2, ensure_ascii=False)
    print(f"Saved '{new_entry['tool_name']}' to {HISTORY_FILE}.")

# 2. Generazione Script + Dati Reali da Inserire nel Sito
def generate_script(style, history):
    chosen_niche = random.choice(NICHES)
    past_tools = [item.get("tool_name", "") for item in history[-150:] if item.get("tool_name")]
    past_domains = [item.get("tool_domain", "") for item in history[-150:] if item.get("tool_domain")]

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
    4. Write a crisp 27-to-33-second voiceover script (75-88 words) narrating the live demo and ending with: "Save this shortcut before you lose it, and check the link in my bio for more daily tools!"
    
    Format strictly as a valid JSON object:
    {{
      "tool_name": "Exact Tool Name",
      "tool_domain": "example.com",
      "tool_url": "https://example.com",
      "topic_angle": "4-word specific use case",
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

# 4. Registrazione Video Reale in Diretta mentre il Bot Usa il Sito (Xvfb + Selenium + FFmpeg x11grab)
def record_live_browser_session(url, data, style, total_duration):
    raw_recording = "live_browser_raw.mp4"
    first_frame_img = "live_hero.png"
    demo_text = data.get("demo_text_input", "Hello World AI Productivity Demo")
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

        env = os.environ.copy()
        env["DISPLAY"] = display_num

        opts = Options()
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--window-size=1080,1920")
        opts.add_argument("--window-position=0,0")
        opts.add_argument("--start-maximized")
        opts.add_argument("--disable-infobars")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(22)
        print(f"Opening {url} in live 1080x1920 browser...")
        driver.get(url)
        time.sleep(3.5)

        current_url = (driver.current_url or "").lower()
        page_title = (driver.title or "").lower()
        body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 800);").lower()
        has_password = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")

        is_blocked = (
            any(k in current_url for k in ["/login", "/signin", "/auth", "accounts."])
            or has_password
            or any(err in page_title or err in body_text for err in ERROR_INDICATORS)
            or len(body_text.strip()) < 80
        )

        if not is_blocked:
            # Rimuove eventuali banner cookie e mostra un cursore rosso visibile per far seguire le azioni
            driver.execute_script("""
                const selectors = [
                    '[id*="cookie" i]', '[class*="cookie" i]',
                    '[id*="consent" i]', '[class*="consent" i]',
                    '[id*="gdpr" i]', '[class*="gdpr" i]',
                    '[role="dialog"]', '[aria-modal="true"]'
                ];
                selectors.forEach(sel => document.querySelectorAll(sel).forEach(el => el.remove()));
                document.body.style.overflow = 'auto';

                const ptr = document.createElement('div');
                ptr.id = 'bot-cursor';
                ptr.style.cssText = 'position:fixed;width:28px;height:28px;border-radius:50%;background:rgba(250,204,21,0.85);border:4px solid #000;z-index:999999;pointer-events:none;transition:all 0.35s ease;top:400px;left:540px;';
                document.body.appendChild(ptr);
                window.moveBotCursor = (x, y) => { ptr.style.left = x + 'px'; ptr.style.top = y + 'px'; };
            """)
            time.sleep(0.5)
            driver.save_screenshot(first_frame_img)

            # Avvia registrazione schermo reale in diretta a 30fps!
            print("Recording live browser interaction...")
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

            # Azione 1: Cerca un campo di input/textarea visibile e digita davvero lettera per lettera
            interacted = False
            inputs = driver.find_elements(By.CSS_SELECTOR, "textarea, input[type='text'], input:not([type]), [contenteditable='true']")
            for el in inputs:
                try:
                    if el.is_displayed() and el.size.get("width", 0) > 120 and el.size.get("height", 0) > 22:
                        loc = el.location
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({loc['x'] + 40}, {loc['y'] + 20});")
                        time.sleep(0.5)
                        el.click()
                        time.sleep(0.3)
                        el.send_keys(Keys.CONTROL, "a")
                        el.send_keys(Keys.BACKSPACE)
                        for ch in demo_text[:55]:
                            el.send_keys(ch)
                            time.sleep(0.045)
                        time.sleep(0.6)
                        el.send_keys(Keys.RETURN)
                        interacted = True
                        print("Successfully typed live demo input into the website!")
                        break
                except Exception:
                    continue

            # Azione 2: Se non c'è un input di testo, clicca su pulsanti demo/esempio o canvas
            if not interacted:
                buttons = driver.find_elements(By.CSS_SELECTOR, "button, a[role='button'], [class*='demo' i], [class*='try' i], [class*='sample' i]")
                for btn in buttons[:8]:
                    try:
                        txt = (btn.text or "").lower()
                        if btn.is_displayed() and any(k in txt for k in ["try", "demo", "sample", "example", "start", "generate", "create"]):
                            loc = btn.location
                            driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({loc['x'] + 30}, {loc['y'] + 15});")
                            time.sleep(0.6)
                            btn.click()
                            interacted = True
                            print(f"Clicked interactive demo button: {txt}")
                            break
                    except Exception:
                        continue

            time.sleep(2.5)

            # Azione 3: Scorrimento fluido per mostrare il risultato elaborato sulla pagina
            for step in range(4):
                driver.execute_script("window.scrollBy({top: 320, behavior: 'smooth'});")
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({320 + step * 90}, {650 + step * 60});")
                time.sleep(1.3)

            time.sleep(1.5)
            rec_proc.send_signal(signal.SIGINT)
            rec_proc.wait(timeout=10)
            rec_proc = None

            if os.path.exists(raw_recording) and os.path.getsize(raw_recording) > 100000:
                has_live_video = True
                print("Live browser video captured successfully!")
        else:
            print(f"Site blocked or login-walled ({url}).")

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

    # Costruisci Copertina Lampo 0.4s + Corpo Video Reale adattato alla durata della voce
    line1 = clean_ffmpeg_text(data.get("cover_line_1", "SECRET AI TOOL"), 18) or "SECRET AI TOOL"
    line2 = clean_ffmpeg_text(data.get("cover_line_2", "100% FREE"), 18) or "100% FREE"
    tool_badge = clean_ffmpeg_text(data.get("tool_name", "WEB SHORTCUT"), 22)
    domain_text = clean_ffmpeg_text(data.get
