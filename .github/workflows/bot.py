import os
import random
import requests
import subprocess
import json
import google.generativeai as genai
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# 1. Configurazione API
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
PIXABAY_KEY = os.getenv("PIXABAY_API_KEY")
YT_CLIENT_ID = os.getenv("YT_CLIENT_ID")
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET")

genai.configure(api_key=GEMINI_KEY)

# 2. Generazione Script con Gemini
def generate_script():
    model = genai.GenerativeModel("gemini-1.5-flash")
    prompt = """
    You are a viral YouTube Shorts creator specializing in helpful websites, AI tools, and digital shortcuts.
    Write a highly engaging, fast-paced 45-second script (approx. 110-130 words) about ONE mind-blowing useful free website or AI tool that solves a real problem (e.g., free PDF editor, background remover, automated transcription, AI design tool, smart research tool, excel automation).
    Focus on a real, high-value problem people face.
    
    Structure:
    - Hook (first 3 seconds): "Stop doing [problem] manually. Use this secret website instead."
    - What it does & direct value
    - Step-by-step 2-sentence guide on how to use it
    - Strong Call to Action: "Save this video so you don't forget, and follow for more daily shortcuts!"
    
    Format the response strictly as a JSON object with:
    {
      "tool_name": "Name of the website/tool",
      "hook": "The first engaging hook sentence",
      "script_text": "The full voiceover script (no emojis, natural speech)",
      "video_keywords": ["keyword1", "keyword2", "keyword3"],
      "title": "Viral YouTube Shorts title with hook",
      "description": "Short engaging description with relevant hashtags #shorts #aitools #websites #productivity"
    }
    """
    response = model.generate_content(prompt)
    data = json.loads(response.text.strip().replace("```json", "").replace("```", ""))
    return data

# 3. Generazione Voce con Edge-TTS (Microsoft Neural Voice)
def generate_voice(text, output_audio="audio.mp3"):
    print("Generating neural voice...")
    voice = "en-US-ChristopherNeural"  # Voce maschile professionale americana
    cmd = f'edge-tts --voice {voice} --text "{text}" --write-media {output_audio}'
    subprocess.run(cmd, shell=True, check=True)
    return output_audio

# 4. Ricerca e Download Video Stock da Pixabay
def get_video_clips(keywords):
    clips = []
    headers = {"User-Agent": "Mozilla/5.0"}
    
    for kw in keywords:
        url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={kw}&video_type=film&per_page=5"
        res = requests.get(url, headers=headers).json()
        hits = res.get("hits", [])
        for hit in hits:
            # Cerchiamo clip in verticale o comunque di alta qualità
            videos = hit.get("videos", {})
            best_video = videos.get("medium", videos.get("small", {}))
            if best_video.get("url"):
                clips.append(best_video["url"])
                break
    return list(set(clips))[:4] # Prendiamo fino a 4 clip diverse

def download_clips(urls):
    filenames = []
    for i, url in enumerate(urls):
        fname = f"clip_{i}.mp4"
        r = requests.get(url, stream=True)
        with open(fname, 'wb') as f:
            for chunk in r.iter_content(chunk_size=1024*1024):
                if chunk: f.write(chunk)
        filenames.append(fname)
    return filenames

# 5. Montaggio Video 9:16 + Sottotitoli con FFmpeg
def render_final_video(audio_file, clip_files, output_file="final_short.mp4"):
    print("Editing video into vertical 9:16 with FFmpeg...")
    # Ottieni la durata dell'audio
    cmd_dur = f"ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 {audio_file}"
    duration = float(subprocess.check_output(cmd_dur, shell=True).decode().strip())
    
    # Crea un file di testo con i video da unire
    with open("inputs.txt", "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")
            
    # Combina, ritaglia in 9:16 verticale, aggiungi sottotitoli integrati
    ffmpeg_cmd = (
        f"ffmpeg -y -f concat -safe 0 -i inputs.txt -i {audio_file} "
        f"-filter_complex \"[0:v]scale=ih*9/16:ih:force_original_aspect_ratio=increase,crop=ih*9/16:ih,setsar=1,"
        f"drawtext=text='DAILY WEB SHORTCUTS':fontcolor=white:fontsize=48:box=1:boxcolor=black@0.6:boxborderw=10:x=(w-text_w)/2:y=120,"
        f"drawtext=text='@DailyWebShortcuts':fontcolor=yellow:fontsize=36:x=(w-text_w)/2:y=h-150[v]\" "
        f"-map \"[v]\" -map 1:a -t {duration} -c:v libx264 -preset fast -pix_fmt yuv420p -c:a aac {output_file}"
    )
    subprocess.run(ffmpeg_cmd, shell=True, check=True)
    return output_file

# 6. Caricamento su YouTube Shorts
def upload_to_youtube(video_path, metadata):
    client_config = {
        "installed": {
            "client_id": YT_CLIENT_ID,
            "client_secret": YT_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs"
        }
    }
    
    # Nota: la prima volta richiede l'autenticazione. GitHub Actions salverà il token per i giorni successivi.
    flow = InstalledAppFlow.from_client_config(client_config, scopes=["https://www.googleapis.com/auth/youtube.upload"])
    
    # Se abbiamo un token salvato, usalo
    token_file = "yt_token.json"
    if os.path.exists(token_file):
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file(token_file)
    else:
        # In locale/GitHub Actions, se non c'è token, esegui il flow
        creds = flow.run_local_server(port=8080, open_browser=False)
        with open(token_file, "w") as f:
            f.write(creds.to_json())

    youtube = build("youtube", "v3", credentials=creds)
    
    body = {
        "snippet": {
            "title": f"{metadata['title']} #shorts",
            "description": f"{metadata['description']}\n\nCheck out the tool: {metadata['tool_name']}\n#aitools #websites #shortcuts #productivity",
            "categoryId": "28", # Scienza & Tecnologia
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
    
    audio_file = generate_voice(data['script_text'])
    clip_urls = get_video_clips(data['video_keywords'])
    
    if clip_urls:
        clips = download_clips(clip_urls)
        final_video = render_final_video(audio_file, clips)
        upload_to_youtube(final_video, data)
        print("Workflow completed!")
    else:
        print("No stock video clips found.")
      
