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

# 2. Generazione Script + URL reale con Gemini
def generate_script():
    chosen_category = random.choice(CATEGORIES)
    print(f"Chosen category: {chosen_category}")
    prompt = f"""
    You are a viral YouTube Shorts creator specializing in helpful websites, AI tools, and digital shortcuts.
    Category for today: {chosen_category}.
    Write a punchy, fast-paced 32-to-40-second script (approx. 85-105 words) about ONE specific, genuinely useful, real free website or AI tool in this category. Avoid overly generic clichés; pick a real, active tool with a clean public homepage and explain a concrete use case.
    
    Structure:
    - Hook (first 3 seconds): A sharp pattern-interrupt hook addressing a frustrating task (e.g., "Stop wasting hours on [task]. Use this free website instead.")
    - What the tool is (name it clearly) & the exact problem it solves
    - Quick 2-step explanation of how it works
    - Call to Action: "Save this video before you lose it, and check the link in my bio for more daily tools!"
    
    Format the response strictly as a valid JSON object with:
    {{
      "tool_name": "Exact Name of the website/tool",
      "tool_url": "https://official-homepage-url.com",
      "script_text": "The full spoken voiceover script (clean plain text, no emojis, no asterisks, natural punctuation)",
      "video_keywords": ["specific visual keyword 1", "specific visual keyword 2", "laptop work"],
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

# 3. Generazione Voce Neurale (convertita in WAV pulito) e Sottotitoli
def generate_voice_and_subs(text, output_wav="voice.wav", output_vtt="subs.vtt"):
    print("Generating neural voice and subtitles...")
    raw_mp3 = "raw_voice.mp3"
    voice = "en-US-AndrewNeural"
    subprocess.run(
        [
            "edge-tts",
            "--voice", voice,
            "--rate=+10%",
            "--text", text,
            "--write-media", raw_mp3,
            "--write-subtitles", output_vtt
        ],
        check=True
    )
    # Decodifica subito in WAV 44.1kHz stereo per eliminare qualsiasi scatto MP3 nel mixaggio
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

# Converte i sottotitoli in micro-blocchi rapidi da 2-3 parole con parola chiave evidenziata
def vtt_to_ass(vtt_path, ass_path="subs.ass"):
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

                    if len(ch) > 1:
                        highlighted = " ".join(ch[:-1]) + r" {\c&H0000FFFF&}" + ch[-1] + r"{\c&H00FFFFFF&}"
                    else:
                        highlighted = r"{\c&H0000FFFF&}" + ch[0] + r"{\c&H00FFFFFF&}"

                    events.append(
                        f"Dialogue: 0,{seconds_to_ass_time(curr_t)},{seconds_to_ass_time(next_t)},Default,,0,0,0,,{highlighted}"
                    )
                    curr_t = next_t
                break

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return ass_path

# 4. Cattura Screenshot Reale del Sito con formato pixel e timescale uniformi
def capture_website_clip(url, output_clip="site_clip.mp4"):
    if not url or not url.startswith("http"):
        return None
    print(f"Capturing live screenshot of {url}...")
    screenshot_path = "site.png"
    try:
        subprocess.run(
            [
                "google-chrome",
                "--headless",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--hide-scrollbars",
                "--window-size=1080,1920",
                f"--screenshot={screenshot_path}",
                url
            ],
            timeout=25,
            check=True
        )
        if not os.path.exists(screenshot_path) or os.path.getsize(screenshot_path) < 5000:
            return None

        # Converte esplicitamente in yuv420p e timescale 30000 per combaciare con le altre clip
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", screenshot_path, "-t", "5",
                "-vf",
                "format=yuv420p,scale=1200:-1,crop=1080:1920:60:0,zoompan=z='min(zoom+0.0012,1.15)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,setsar=1,eq=brightness=-0.04:contrast=1.05,format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", output_clip
            ],
            check=True
        )
        print("Website screenshot clip created successfully!")
        return output_clip
    except Exception as e:
        print(f"Could not capture website screenshot ({e}), using stock clips only.")
        return None

# 5. Ricerca e Download Video Stock Full HD da Pixabay
def get_video_clips(keywords):
    clips = []
    headers = {"User-Agent": "Mozilla/5.0"}
    search_terms = keywords + ["coding", "typing", "workspace", "technology", "laptop"]
    
    for kw in search_terms:
        if len(clips) >= 6:
            break
        url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={kw}&video_type=film&per_page=8"
        res = requests.get(url, headers=headers).json()
        hits = res.get("hits", [])
        random.shuffle(hits)
        for hit in hits:
            videos = hit.get("videos", {})
            best_video = videos.get("large") or videos.get("medium") or videos.get("small", {})
            video_url = best_video.get("url")
            if video_url and video_url not in clips:
                clips.append(video_url)
                break
    return clips[:6]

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
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", raw_name, "-t", "2.8",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,eq=brightness=-0.08:contrast=1.10,format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", "fast", "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", clean_name
            ],
            check=True
        )
        prepared_files.append(clean_name)
    return prepared_files

# 6. Montaggio Finale 9:16 + Sottotitoli Rapidi + Audio Fluido
def render_final_video(audio_file, ass_file, clip_files, tool_name, output_file="final_short.mp4"):
    print("Rendering final Full HD 9:16 video with dynamic subtitles and clean audio...")
    cmd_dur = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_file
    ]
    duration = float(subprocess.check_output(cmd_dur).decode().strip())
    
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    safe_tool = re.sub(r"[^A-Za-z0-9 .\-]", "", tool_name).upper()[:24]

    # normalize=0 evita lo sbalzo di volume/scatto di amix; aformat forza stereo 44100Hz uniforme
    filter_complex = (
        f"[0:v]ass={ass_file},"
        f"drawtext=text='TOOL\\: {safe_tool}':fontcolor=yellow:fontsize=42:box=1:boxcolor=black@0.75:boxborderw=16:x=(w-text_w)/2:y=150:enable='lt(t,7)',"
        f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.8:fontsize=34:x=(w-text_w)/2:y=250,"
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
    print("Starting upgraded video creation v3.1...")
    data = generate_script()
    print(f"Selected tool: {data['tool_name']} ({data.get('tool_url', '')})")
    
    audio_file, vtt_file = generate_voice_and_subs(data["script_text"])
    ass_file = vtt_to_ass(vtt_file)
    
    site_clip = capture_website_clip(data.get("tool_url", ""))
    clip_urls = get_video_clips(data["video_keywords"])
    
    if clip_urls:
        stock_clips = download_and_prepare_clips(clip_urls)
        if site_clip and len(stock_clips) >= 1:
            final_clips = [stock_clips[0], site_clip] + stock_clips[1:]
        else:
            final_clips = stock_clips

        final_video = render_final_video(audio_file, ass_file, final_clips, data["tool_name"])
        upload_to_youtube(final_video, data)
        print("Workflow completed!")
    else:
        raise RuntimeError("No stock video clips found from Pixabay.")
        
