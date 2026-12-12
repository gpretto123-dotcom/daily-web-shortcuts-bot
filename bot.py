import os
import re
import time
import random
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

CATEGORIES = [
    "Excel and Google Sheets AI formula automation",
    "Free PDF editing, merging, and AI summarization tools",
    "AI audio cleanup and background noise removal websites",
    "Free browser-based image upscalers and background removers",
    "Academic research and instant article summarizer tools",
    "Free screen recording and instant video trimming websites",
    "AI email writing and inbox organization shortcuts",
    "Free graphic design, mockup, and color palette generators",
    "Temporary email, privacy protection, and file transfer tools",
    "AI presentation and slide deck builders from text",
    "Keyboard shortcuts and hidden browser productivity features",
    "Free OCR tools to extract text from images and videos",
    "AI mind-mapping and visual note-taking websites",
    "Free audio transcription and subtitle generator tools",
    "Website builders and no-code landing page tools",
    "AI resume optimization and job interview prep tools",
    "Free file format converters for video, audio, and docs",
    "Focus timers, habit trackers, and distraction blockers",
    "AI language learning and pronunciation coach websites",
    "Data visualization and instant chart maker websites"
]

SCRIPT_STYLES = [
    {
        "name": "Hidden Gem",
        "instruction": "Start with a direct curiosity hook like 'Almost nobody knows this free website exists, but it saves hours every week.' Keep it punchy and practical.",
        "voice": "en-US-AndrewNeural",
        "accent_ass": "&H0000FFFF&",   # Giallo
        "badge_color": "yellow"
    },
    {
        "name": "Paid vs Free Alternative",
        "instruction": "Start by calling out expensive subscriptions: 'Stop paying $30 a month for software when this free website does it in seconds.' Contrast the problem with the free solution.",
        "voice": "en-US-BrianNeural",
        "accent_ass": "&H00FFFF00&",   # Ciano
        "badge_color": "cyan"
    },
    {
        "name": "Unfair Advantage",
        "instruction": "Start with a bold work/study hook: 'If you work on a computer all day, this website feels like an unfair advantage.' Show how fast the workflow is.",
        "voice": "en-US-EmmaNeural",
        "accent_ass": "&H0066FF66&",   # Verde lime
        "badge_color": "0x66FF66"
    },
    {
        "name": "3-Second Fix",
        "instruction": "Start with a specific frustration: 'Next time you struggle with a repetitive task, open this site instead of doing it manually.' Explain the 2-click fix.",
        "voice": "en-US-AndrewNeural",
        "accent_ass": "&H0000FFFF&",   # Giallo
        "badge_color": "yellow"
    }
]

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "enable cookies", "403 forbidden", "502 bad gateway"
]

def clean_ffmpeg_text(text, max_len=28):
    cleaned = re.sub(r"[^A-Za-z0-9 ?!.\-/]", "", text).strip().upper()
    return cleaned[:max_len]

# 2. Generazione Script + Schede Visive Sintetiche + Homepage Ufficiale con Gemini
def generate_script(style):
    chosen_category = random.choice(CATEGORIES)
    print(f"Category: {chosen_category} | Style: {style['name']}")
    prompt = f"""
    You are a top tech YouTube Shorts creator known for ultra-clear, zero-fluff tutorials.
    Category: {chosen_category}.
    Narrative style: {style['instruction']}
    
    Pick ONE real, genuinely useful, active free website or AI tool in this category.
    CRITICAL URL RULE: "tool_url" MUST be the exact root homepage URL ONLY (e.g., "https://www.photopea.com" or "https://tinywow.com"), NEVER a deep subpath like "/tools/..." that might 404.
    Write a crystal-clear, fast-paced 28-to-35-second voiceover script (approx. 75-90 words).
    
    Requirements:
    - Name the website and its exact domain early so the viewer remembers it.
    - Explain the single concrete problem it solves in plain words.
    - Give a crisp 2-step walkthrough of what the user actually does on the site.
    - End with: "Save this shortcut before you lose it, and check the link in my bio for more daily tools!"
    - Provide ultra-short visual anchor labels (max 24 chars each) to display on screen:
      - cover_line_1 & cover_line_2: 2-line thumbnail hook (max 15 chars per line)
      - step_1_label: short summary of Step 1 (e.g. "1. UPLOAD YOUR PDF")
      - step_2_label: short summary of Step 2 (e.g. "2. ASK ANY QUESTION")
    
    Format strictly as a valid JSON object:
    {{
      "tool_name": "Exact Tool Name",
      "tool_domain": "example.com",
      "tool_url": "https://example.com",
      "cover_line_1": "FIRST LINE",
      "cover_line_2": "SECOND LINE",
      "step_1_label": "1. SHORT ACTION",
      "step_2_label": "2. SHORT RESULT",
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
                # Forza comunque il dominio radice se Gemini inserisce un percorso lungo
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
            "--rate=+8%",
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

# Sottotitoli karaoke attivi fin da 0.0s con evidenziazione dinamica parola per parola
def vtt_to_ass(vtt_path, accent_ass, ass_path="subs.ass"):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Liberation Sans,74,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,5,60,60,60,1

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

# 4. Cattura Pagina Intera Reale del Sito (copertina lampo 0.4s + anti-404 + scorrimento continuo)
def build_focused_website_clips(url, data, style, total_duration):
    screenshot_path = "site_full.png"
    has_valid_screenshot = False

    if url and url.startswith("http"):
        print(f"Capturing verified full-page screenshot of {url}...")
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options

            opts = Options()
            opts.add_argument("--headless=new")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--disable-dev-shm-usage")
            opts.add_argument("--hide-scrollbars")
            opts.add_argument("--window-size=1080,3800")
            opts.add_argument(
                "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )

            driver = webdriver.Chrome(options=opts)
            driver.set_page_load_timeout(20)
            driver.get(url)
            time.sleep(3.5)

            page_title = (driver.title or "").lower()
            body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 600);").lower()

            if any(err in page_title or err in body_text for err in ERROR_INDICATORS) or len(body_text.strip()) < 40:
                print(f"Detected error/404 or blocked page for {url} (title: '{page_title}'). Using clean card fallback.")
            else:
                driver.execute_script("""
                    const selectors = [
                        '[id*="cookie" i]', '[class*="cookie" i]',
                        '[id*="consent" i]', '[class*="consent" i]',
                        '[id*="gdpr" i]', '[class*="gdpr" i]',
                        '[role="dialog"]', '[aria-modal="true"]'
                    ];
                    selectors.forEach(sel => {
                        document.querySelectorAll(sel).forEach(el => el.remove());
                    });
                    document.querySelectorAll('*').forEach(el => {
                        const st = window.getComputedStyle(el);
                        if ((st.position === 'fixed' || st.position === 'sticky') && el.offsetHeight > 110) {
                            el.remove();
                        }
                    });
                    document.body.style.overflow = 'auto';
                """)
                time.sleep(0.5)
                driver.save_screenshot(screenshot_path)
                if os.path.exists(screenshot_path) and os.path.getsize(screenshot_path) > 15000:
                    has_valid_screenshot = True
            driver.quit()
        except Exception as e:
            print(f"Screenshot skipped due to error ({e}). Using clean card fallback.")

    line1 = clean_ffmpeg_text(data.get("cover_line_1", "SECRET AI TOOL"), 16) or "SECRET AI TOOL"
    line2 = clean_ffmpeg_text(data.get("cover_line_2", "100% FREE"), 16) or "100% FREE"
    tool_badge = clean_ffmpeg_text(data.get("tool_name", "WEB SHORTCUT"), 22)
    domain_text = clean_ffmpeg_text(data.get("tool_domain", ""), 26)
    badge_bg = style["badge_color"]

    # A. Copertina Grafica Lampo (0.4s -> valida come thumbnail nella griglia del canale)
    cover_file = "cover_clip.mp4"
    if has_valid_screenshot:
        subprocess.run(
            ["ffmpeg", "-y", "-i", screenshot_path, "-vf", "crop=1080:1920:0:0,scale=1080:1920", "hero_card.png"],
            check=True
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", "hero_card.png",
                "-filter_complex",
                f"[0:v]scale=1080:1920,boxblur=14:2,eq=brightness=-0.35[bg];"
                f"[0:v]scale=880:-1[fg];"
                f"[bg][fg]overlay=(W-w)/2:640,"
                f"drawtext=text='{line1}':fontcolor={badge_bg}:fontsize=82:borderw=5:bordercolor=black:x=(w-text_w)/2:y=190,"
                f"drawtext=text='{line2}':fontcolor=white:fontsize=76:borderw=5:bordercolor=black:x=(w-text_w)/2:y=295,"
                f"drawtext=text='{tool_badge}':fontcolor=black:fontsize=42:box=1:boxcolor={badge_bg}:boxborderw=14:x=(w-text_w)/2:y=430,"
                f"format=yuv420p[v]",
                "-map", "[v]", "-t", "0.4", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", cover_file
            ],
            check=True
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0f172a:s=1080x1920:r=30:d=0.4",
                "-vf",
                f"drawbox=x=90:y=520:w=900:h=540:color=0x1e293b@0.95:t=fill,"
                f"drawtext=text='{line1}':fontcolor={badge_bg}:fontsize=84:borderw=5:bordercolor=black:x=(w-text_w)/2:y=600,"
                f"drawtext=text='{line2}':fontcolor=white:fontsize=78:borderw=5:bordercolor=black:x=(w-text_w)/2:y=715,"
                f"drawtext=text='{tool_badge}':fontcolor=black:fontsize=46:box=1:boxcolor={badge_bg}:boxborderw=16:x=(w-text_w)/2:y=880,"
                f"format=yuv420p",
                "-t", "0.4", "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000",
                "-pix_fmt", "yuv420p", cover_file
            ],
            check=True
        )

    # B. Scorrimento Verticale sulla Pagina Reale subito dopo 0.4s
    body_duration = max(10.0, total_duration - 0.3)
    body_file = "website_walkthrough.mp4"

    if has_valid_screenshot:
        scroll_expr = f"min(1880, (t/{body_duration})*1880)"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", screenshot_path,
                "-vf",
                f"crop=1080:1920:0:'{scroll_expr}',eq=brightness=-0.12:contrast=1.08,fps=30,setsar=1,format=yuv420p",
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
                f"drawbox=x=70:y=380:w=940:h=1120:color=0x1e293b@0.95:t=fill,"
                f"drawbox=x=70:y=380:w=940:h=85:color=0x334155@1.0:t=fill,"
                f"drawtext=text='https\\://{domain_text.lower()}':fontcolor=white@0.9:fontsize=32:x=(w-text_w)/2:y=408,"
                f"drawtext=text='{tool_badge}':fontcolor={badge_bg}:fontsize=64:x=(w-text_w)/2:y=560,"
                f"format=yuv420p",
                "-t", str(body_duration), "-an", "-c:v", "libx264", "-preset", "fast",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", body_file
            ],
            check=True
        )

    return [cover_file, body_file]

# 5. Montaggio Finale 9:16 con Schede Riassuntive Fisse + Musica Lo-Fi Udibile
def render_final_video(audio_file, ass_file, clip_files, data, style, duration, output_file="final_short.mp4"):
    print("Rendering final Full HD 9:16 focused tutorial video...")
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    safe_tool = clean_ffmpeg_text(data.get("tool_name", "AI TOOL"), 22)
    safe_domain = clean_ffmpeg_text(data.get("tool_domain", ""), 26)
    step1 = clean_ffmpeg_text(data.get("step_1_label", "1. OPEN THE WEBSITE"), 28)
    step2 = clean_ffmpeg_text(data.get("step_2_label", "2. GET INSTANT RESULTS"), 28)
    badge_bg = style["badge_color"]

    t_step1_start = round(duration * 0.34, 2)
    t_step2_start = round(duration * 0.58, 2)
    t_cta_start = round(duration * 0.82, 2)

    bgm_expr = (
        "0.042*sin(2*PI*261.63*t)*(0.6+0.4*sin(2*PI*2*t))+"
        "0.032*sin(2*PI*329.63*t)+"
        "0.032*sin(2*PI*392.00*t)*(0.5+0.5*cos(2*PI*1*t))+"
        "0.022*sin(2*PI*493.88*t)*(0.5+0.5*sin(2*PI*0.5*t))"
    )

    filter_complex = (
        f"[0:v]ass={ass_file},"
        f"drawtext=text='{safe_tool}  ({safe_domain})':fontcolor={badge_bg}:fontsize=36:box=1:boxcolor=black@0.88:boxborderw=14:x=(w-text_w)/2:y=135:enable='gt(t,0.4)',"
        f"drawtext=text='{step1}':fontcolor=white:fontsize=38:box=1:boxcolor=0x1e293b@0.92:boxborderw=14:x=(w-text_w)/2:y=235:enable='between(t,{t_step1_start},{t_step2_start})',"
        f"drawtext=text='{step2}':fontcolor=white:fontsize=38:box=1:boxcolor=0x1e293b@0.92:boxborderw=14:x=(w-text_w)/2:y=235:enable='between(t,{t_step2_start},{t_cta_start})',"
        f"drawtext=text='LINK IN BIO  @DailyWebShortcuts':fontcolor=black:fontsize=36:box=1:boxcolor={badge_bg}@0.95:boxborderw=14:x=(w-text_w)/2:y=235:enable='gt(t,{t_cta_start})',"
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

if __name__ == "__main__":
    print("Starting video creation v5.2 (0.4s Cover + Instant Karaoke + Anti-404 + Real Site Scroll)...")
    chosen_style = random.choice(SCRIPT_STYLES)
    data = generate_script(chosen_style)
    print(f"Selected tool: {data['tool_name']} ({data.get('tool_url', '')})")
    
    audio_file, vtt_file = generate_voice_and_subs(data["script_text"], chosen_style["voice"])
    cmd_dur = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_file
    ]
    duration = float(subprocess.check_output(cmd_dur).decode().strip())
    ass_file = vtt_to_ass(vtt_file, chosen_style["accent_ass"])
    
    focused_clips = build_focused_website_clips(data.get("tool_url", ""), data, chosen_style, duration)
    final_video = render_final_video(audio_file, ass_file, focused_clips, data, chosen_style, duration)
    upload_to_youtube(final_video, data)
    print("Workflow completed!")
