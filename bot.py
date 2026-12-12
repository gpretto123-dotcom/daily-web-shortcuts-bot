import os
import re
import time
import random
import requests
import subprocess
import json
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# 1. Configurazione API da GitHub Secrets
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
PIXABAY_KEY = os.getenv("PIXABAY_API_KEY")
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
        "instruction": "Start with a specific frustration: 'Next time you struggle with [specific task], open this site instead of doing it manually.' Explain the 2-click fix.",
        "voice": "en-US-AndrewNeural",
        "accent_ass": "&H0000FFFF&",   # Giallo
        "badge_color": "yellow"
    }
]

BANNED_TAGS = {
    "green screen", "greenscreen", "chroma", "chroma key",
    "mockup", "template", "overlay", "abstract", "animation", "loop"
}

def clean_ffmpeg_text(text, max_len=28):
    cleaned = re.sub(r"[^A-Za-z0-9 ?!.\-]", "", text).strip().upper()
    return cleaned[:max_len]

# 2. Generazione Script + Titolo Copertina + URL reale con Gemini
def generate_script(style):
    chosen_category = random.choice(CATEGORIES)
    print(f"Category: {chosen_category} | Style: {style['name']}")
    prompt = f"""
    You are a top tech YouTube Shorts creator.
    Category: {chosen_category}.
    Narrative style: {style['instruction']}
    
    Pick ONE real, genuinely useful, active free website or AI tool in this category with a clean public homepage.
    Write a fast-paced 30-to-38-second voiceover script (approx. 80-95 words).
    
    Requirements:
    - Name the website clearly early on and explain the concrete problem it solves.
    - Give a crisp 2-step walkthrough of what the user actually clicks or uploads on the page.
    - End with: "Save this shortcut before you lose it, and check the link in my bio for more daily tools!"
    - Also provide a punchy 2-line thumbnail cover title (each line max 16 characters, uppercase, high curiosity).
    - Provide 3 visually distinct stock search terms directly tied to the real-world subject (e.g., "financial charts", "podcast microphone", "student studying books" - NEVER generic "typing keyboard").
    
    Format strictly as a valid JSON object:
    {{
      "tool_name": "Exact Tool Name",
      "tool_url": "https://official-homepage-url.com",
      "cover_line_1": "FIRST LINE",
      "cover_line_2": "SECOND LINE",
      "script_text": "Spoken voiceover script (clean plain text, no emojis, no asterisks)",
      "video_keywords": ["specific subject 1", "specific subject 2", "specific subject 3"],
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
                return json.loads(raw_text)
            except Exception as e:
                print(f"Temporary error with {model_name}: {e}")
                last_error = e
                time.sleep(10)

    raise RuntimeError(f"All Gemini models failed after retries: {last_error}")

# 3. Generazione Voce Neurale (WAV 44.1kHz stereo) e Sottotitoli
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
Style: Default,Liberation Sans,76,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,5,60,60,60,1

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
                    next_t = min(end_sec, curr_t + ch_dur)

                    # Ritarda l'apparizione dei sottotitoli dopo la scheda copertina (1.2s)
                    if next_t > 1.2:
                        disp_start = max(1.2, curr_t)
                        if len(ch) > 1:
                            highlighted = " ".join(ch[:-1]) + rf" {{\c{accent_ass}}}" + ch[-1] + r"{\c&H00FFFFFF&}"
                        else:
                            highlighted = rf"{{\c{accent_ass}}}" + ch[0] + r"{\c&H00FFFFFF&}"

                        events.append(
                            f"Dialogue: 0,{seconds_to_ass_time(disp_start)},{seconds_to_ass_time(next_t)},Default,,0,0,0,,{highlighted}"
                        )
                    curr_t = next_t
                break

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return ass_path

# 4. Cattura Screenshot Pulito + Copertina Grafica + 3 Riprese del Sito Reale
def capture_website_assets(url, data, style):
    screenshot_path = "site_tall.png"
    has_screenshot = False

    if url and url.startswith("http"):
        print(f"Capturing clean live screenshot of {url}...")
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options

            opts = Options()
            opts.add_argument("--headless=new")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--disable-dev-shm-usage")
            opts.add_argument("--hide-scrollbars")
            opts.add_argument("--window-size=1080,3600")

            driver = webdriver.Chrome(options=opts)
            driver.set_page_load_timeout(20)
            driver.get(url)
            time.sleep(3)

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
            driver.quit()
        except Exception as e:
            print(f"Selenium fallback to direct Chrome ({e})...")
            try:
                subprocess.run(
                    [
                        "google-chrome", "--headless", "--no-sandbox", "--disable-gpu",
                        "--disable-dev-shm-usage", "--hide-scrollbars",
                        "--window-size=1080,3600", f"--screenshot={screenshot_path}", url
                    ],
                    timeout=25,
                    check=True
                )
            except Exception:
                pass

    if os.path.exists(screenshot_path) and os.path.getsize(screenshot_path) > 5000:
        has_screenshot = True

    # A. Genera la Copertina Grafica Dedicata (primi 1.2s = Thumbnail ufficiale su YouTube)
    line1 = clean_ffmpeg_text(data.get("cover_line_1", "SECRET AI TOOL"), 18) or "SECRET AI TOOL"
    line2 = clean_ffmpeg_text(data.get("cover_line_2", "100% FREE"), 18) or "100% FREE"
    tool_badge = clean_ffmpeg_text(data.get("tool_name", "WEB SHORTCUT"), 22)
    badge_bg = style["badge_color"]

    cover_file = "cover_clip.mp4"
    if has_screenshot:
        subprocess.run(
            ["ffmpeg", "-y", "-i", screenshot_path, "-vf", "crop=1080:1920:0:0,scale=1080:1920", "hero_card.png"],
            check=True
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", "hero_card.png", "-t", "1.2",
                "-filter_complex",
                f"[0:v]scale=1080:1920,boxblur=14:2,eq=brightness=-0.35[bg];"
                f"[0:v]scale=880:-1[fg];"
                f"[bg][fg]overlay=(W-w)/2:640,"
                f"drawtext=text='{line1}':fontcolor={badge_bg}:fontsize=82:borderw=5:bordercolor=black:x=(w-text_w)/2:y=190,"
                f"drawtext=text='{line2}':fontcolor=white:fontsize=76:borderw=5:bordercolor=black:x=(w-text_w)/2:y=295,"
                f"drawtext=text='{tool_badge}':fontcolor=black:fontsize=42:box=1:boxcolor={badge_bg}:boxborderw=14:x=(w-text_w)/2:y=430,"
                f"format=yuv420p[v]",
                "-map", "[v]", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", cover_file
            ],
            check=True
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0d1321:s=1080x1920:r=30:d=1.2",
                "-vf",
                f"drawtext=text='{line1}':fontcolor={badge_bg}:fontsize=84:borderw=5:bordercolor=black:x=(w-text_w)/2:y=620,"
                f"drawtext=text='{line2}':fontcolor=white:fontsize=78:borderw=5:bordercolor=black:x=(w-text_w)/2:y=735,"
                f"drawtext=text='{tool_badge}':fontcolor=black:fontsize=46:box=1:boxcolor={badge_bg}:boxborderw=16:x=(w-text_w)/2:y=890,"
                f"format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000",
                "-pix_fmt", "yuv420p", cover_file
            ],
            check=True
        )

    # B. Crea 3 riprese dinamiche diverse della pagina web reale
    site_clips = []
    if has_screenshot:
        crops = [
            ("site_1.mp4", "crop=1080:1920:0:0", "min(zoom+0.0014,1.16)"),
            ("site_2.mp4", "crop=1080:1920:0:850", "max(1.16-0.0014*on,1.0)"),
            ("site_3.mp4", "crop=1080:1920:0:1650", "min(zoom+0.0014,1.16)")
        ]
        for out_name, crop_expr, zoom_expr in crops:
            try:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loop", "1", "-i", screenshot_path, "-t", "4.5",
                        "-vf",
                        f"{crop_expr},scale=1200:-1,crop=1080:1920:60:0,zoompan=z='{zoom_expr}':d=135:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,setsar=1,eq=brightness=-0.04:contrast=1.06,format=yuv420p",
                        "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000",
                        "-pix_fmt", "yuv420p", out_name
                    ],
                    check=True
                )
                site_clips.append(out_name)
            except Exception as e:
                print(f"Skipping {out_name}: {e}")

    return cover_file, site_clips

def is_green_screen_clip(video_path):
    try:
        cmd = [
            "ffmpeg", "-y", "-ss", "1", "-i", video_path, "-vframes", "1",
            "-vf", "scale=16:16", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"
        ]
        raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
        if len(raw) < 768:
            return False
        green_pixels = 0
        total_pixels = len(raw) // 3
        for idx in range(0, len(raw), 3):
            r, g, b = raw[idx], raw[idx + 1], raw[idx + 2]
            if g > 170 and r < 90 and b < 90:
                green_pixels += 1
        return (green_pixels / total_pixels) > 0.35
    except Exception:
        return False

# 5. Ricerca Clip Contestuali (solo sulle parole chiave specifiche del tema, max 3 clip)
def get_contextual_clips(keywords):
    clips = []
    headers = {"User-Agent": "Mozilla/5.0"}
    search_terms = keywords + ["digital technology", "futuristic screen"]
    
    for kw in search_terms:
        if len(clips) >= 3:
            break
        url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={kw}&video_type=film&per_page=10"
        res = requests.get(url, headers=headers).json()
        hits = res.get("hits", [])
        random.shuffle(hits)
        for hit in hits:
            tags_str = hit.get("tags", "").lower()
            if any(bad in tags_str for bad in BANNED_TAGS):
                continue
            videos = hit.get("videos", {})
            best_video = videos.get("large") or videos.get("medium") or videos.get("small", {})
            video_url = best_video.get("url")
            if video_url and video_url not in clips:
                clips.append(video_url)
                break
    return clips[:3]

def download_and_prepare_clips(urls):
    prepared_files = []
    for i, url in enumerate(urls):
        raw_name = f"raw_{i}.mp4"
        clean_name = f"clip_{i}.mp4"
        r = requests.get(url, stream=True)
        with open(raw_name, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
        if is_green_screen_clip(raw_name):
            continue
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", raw_name, "-t", "2.6",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,eq=brightness=-0.08:contrast=1.10,format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000",
                "-pix_fmt", "yuv420p", clean_name
            ],
            check=True
        )
        prepared_files.append(clean_name)
    return prepared_files

# 6. Montaggio Finale 9:16
def render_final_video(audio_file, ass_file, clip_files, tool_name, style, output_file="final_short.mp4"):
    print("Rendering final Full HD 9:16 video...")
    cmd_dur = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_file
    ]
    duration = float(subprocess.check_output(cmd_dur).decode().strip())
    
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    safe_tool = clean_ffmpeg_text(tool_name, 24)
    badge_bg = style["badge_color"]

    filter_complex = (
        f"[0:v]ass={ass_file},"
        f"drawtext=text='TOOL\\: {safe_tool}':fontcolor={badge_bg}:fontsize=40:box=1:boxcolor=black@0.85:boxborderw=14:x=(w-text_w)/2:y=150:enable='between(t,1.2,7.5)',"
        f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.85:fontsize=34:box=1:boxcolor=black@0.45:boxborderw=10:x=(w-text_w)/2:y=245:enable='gt(t,1.2)',"
        f"format=yuv420p[v];"
        f"aevalsrc='0.012*sin(2*PI*110*t)+0.008*sin(2*PI*164.81*t)+0.006*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*0.25*t))':d={duration + 1}:s=44100,"
        f"lowpass=f=300,aformat=sample_rates=44100:channel_layouts=stereo[bgm];"
        f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.15[voice];"
        f"[voice][bgm]amix=inputs=2:duration=first:normalize=0[a]"
    )

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-stream_loop", "-1", "-f", "concat", "-safe", "0",
        "-i", "inputs.txt", "-i", audio_file,
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "[a]", "-t", str(duration),
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", output_file
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    return output_file

# 7. Caricamento Automatico su YouTube Shorts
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
            "description": f"{metadata['description']}\n\nTool featured: {metadata['tool_name']}\nMore daily tools in bio.\n#aitools #websites #shortcuts #productivity",
            "categoryId": "28",
            "tags": metadata["video_keywords"] + ["shorts", "ai tools", "useful websites", "productivity"]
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
    print("Starting video creation v4.0 (Custom Cover + Multi-Style + Site Walkthrough)...")
    chosen_style = random.choice(SCRIPT_STYLES)
    data = generate_script(chosen_style)
    print(f"Selected tool: {data['tool_name']} ({data.get('tool_url', '')})")
    
    audio_file, vtt_file = generate_voice_and_subs(data["script_text"], chosen_style["voice"])
    ass_file = vtt_to_ass(vtt_file, chosen_style["accent_ass"])
    
    cover_clip, site_clips = capture_website_assets(data.get("tool_url", ""), data, chosen_style)
    clip_urls = get_contextual_clips(data["video_keywords"])
    stock_clips = download_and_prepare_clips(clip_urls) if clip_urls else []

    # Sequenza dinamica: Copertina -> Sito 1 -> Clip contestuale 1 -> Sito 2 -> Sito 3 -> Clip contestuale 2
    final_clips = [cover_clip]
    if len(site_clips) >= 1:
        final_clips.append(site_clips[0])
    if len(stock_clips) >= 1:
        final_clips.append(stock_clips[0])
    if len(site_clips) >= 2:
        final_clips.append(site_clips[1])
    if len(site_clips) >= 3:
        final_clips.append(site_clips[2])
    final_clips.extend(stock_clips[1:])

    if len(final_clips) < 2:
        raise RuntimeError("Insufficient clips generated for assembly.")

    final_video = render_final_video(audio_file, ass_file, final_clips, data["tool_name"], chosen_style)
    upload_to_youtube(final_video, data)
    print("Workflow completed!")
