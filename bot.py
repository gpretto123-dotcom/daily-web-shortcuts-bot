import os
import requests
import subprocess
import json
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# 1. Configurazione API
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
PIXABAY_KEY = os.getenv("PIXABAY_API_KEY")
YT_CLIENT_ID = os.getenv("YT_CLIENT_ID")
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN")

client = genai.Client(api_key=GEMINI_KEY)

# 2. Generazione Script con Gemini
def generate_script():
    prompt = """
    You are a viral YouTube Shorts creator specializing in helpful websites, AI tools, and digital shortcuts.
    Write a highly engaging, fast-paced 45-second script (approx. 110-130 words) about ONE mind-blowing useful free website or AI tool that solves a real everyday or work problem (e.g., free PDF tools, background remover, automated transcription, AI design tool, smart research tool, spreadsheet automation).
    Focus on a specific, practical use case.
    
    Structure:
    - Hook (first 3 seconds): "Stop doing [problem] manually. Use this secret website instead."
    - What it does & direct value
    - Step-by-step 2-sentence guide on how to use it
    - Strong Call to Action: "Save this video so you don't forget, and follow for more daily shortcuts!"
    
    Format the response strictly as a valid JSON object with:
    {
      "tool_name": "Name of the website/tool",
      "hook": "The first engaging hook sentence",
      "script_text": "The full voiceover script (no emojis, natural speech)",
      "video_keywords": ["technology", "computer", "work"],
      "title": "Viral YouTube Shorts title with hook",
      "description": "Short engaging description with relevant hashtags #shorts #aitools #websites #productivity"
    }
    """
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )
    raw_text = response.text.strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(raw_text)

# 3. Generazione Voce con Edge-TTS
def generate_voice(text, output_audio="audio.mp3"):
    print("Generating neural voice...")
    voice = "en-US-ChristopherNeural"
    subprocess.run(
        ["edge-tts", "--voice", voice, "--text", text, "--write-media", output_audio],
        check=True
    )
    return output_audio

# 4. Ricerca e Download Video Stock da Pixabay
def get_video_clips(keywords):
    clips = []
    headers = {"User-Agent": "Mozilla/5.0"}
    search_terms = keywords + ["computer", "technology", "typing"]
    
    for kw in search_terms:
        if len(clips) >= 4:
            break
        url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={kw}&video_type=film&per_page=5"
        res = requests.get(url, headers=headers).json()
        for hit in res.get("hits", []):
            videos = hit.get("videos", {})
            best_video = videos.get("medium", videos.get("small", {}))
            video_url = best_video.get("url")
            if video_url and video_url not in clips:
                clips.append(video_url)
                break
    return clips[:4]

def download_clips(urls):
    filenames = []
    for i, url in enumerate(urls):
        fname = f"clip_{i}.mp4"
        r = requests.get(url, stream=True)
        with open(fname, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
        filenames.append(fname)
    return filenames

# 5. Montaggio Video 9:16 con FFmpeg
def render_final_video(audio_file, clip_files, output_file="final_short.mp4"):
    print("Editing video into vertical 9:16 with FFmpeg...")
    cmd_dur = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_file
    ]
    duration = float(subprocess.check_output(cmd_dur).decode().strip())
    
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")
            
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-stream_loop", "-1", "-f", "concat", "-safe", "0",
        "-i", "inputs.txt", "-i", audio_file,
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,"
        "drawtext=text='DAILY WEB SHORTCUTS':fontcolor=white:fontsize=52:box=1:boxcolor=black@0.6:boxborderw=12:x=(w-text_w)/2:y=140,"
        "drawtext=text='@DailyWebShortcuts':fontcolor=yellow:fontsize=38:x=(w-text_w)/2:y=h-180[v]",
        "-map", "[v]", "-map", "1:a", "-t", str(duration),
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", output_file
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    return output_file

# 6. Caricamento su YouTube Shorts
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
            "title": f"{metadata['title'][:90]} #shorts",
            "description": f"{metadata['description']}\n\nTool mentioned: {metadata['tool_name']}\n#aitools #websites #shortcuts #productivity",
            "categoryId": "28",
            "tags": metadata["video_keywords"] + ["shorts", "ai tools", "useful websites"]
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
    print("Starting automated video creation...")
    data = generate_script()
    print(f"Selected tool: {data['tool_name']}")
    
    audio_file = generate_voice(data["script_text"])
    clip_urls = get_video_clips(data["video_keywords"])
    
    if clip_urls:
        clips = download_clips(clip_urls)
        final_video = render_final_video(audio_file, clips)
        upload_to_youtube(final_video, data)
        print("Workflow completed!")
    else:
        raise RuntimeError("No stock video clips found from Pixabay.")
        
