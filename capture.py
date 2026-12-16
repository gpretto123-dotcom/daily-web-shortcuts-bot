import os
import re
import json
import time
import signal
import subprocess
import urllib.request
from google import genai
from google.genai import types

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "403 forbidden", "502 bad gateway", "couldn't process your files",
    "damaged/corrupted file", "temporarily offline", "under maintenance",
    "service unavailable", "we'll be back soon"
]

def _vision_json(prompt, image_paths=None):
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    client = genai.Client(api_key=api_key)
    contents = [prompt]
    for p in (image_paths or []):
        if os.path.exists(p):
            with open(p, "rb") as f:
                contents.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))
    for model_name in ["gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
            )
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", (resp.text or "").strip(), flags=re.I).strip()
            return json.loads(raw)
        except Exception as e:
            print(f"Vision model {model_name} warning: {e}")
            time.sleep(1.5)
    return None

def prepare_real_demo_photo(out_path="real_demo_photo.jpg", with_marker=True):
    try:
        req = urllib.request.Request("https://picsum.photos/id/1015/960/960.jpg", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp, open("base_photo.jpg", "wb") as f:
            f.write(resp.read())
        vf = (
            "drawbox=x=395:y=395:w=170:h=170:color=0xef4444@0.95:t=fill,"
            "drawtext=text='REMOVE':fontcolor=white:fontsize=28:x=422:y=466"
            if with_marker else "null"
        )
        subprocess.run(["ffmpeg", "-y", "-i", "base_photo.jpg", "-vf", vf, "-q:v", "2", out_path],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return os.path.abspath(out_path)
    except Exception:
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=960x960:rate=1",
                        "-vf", "drawbox=x=395:y=395:w=170:h=170:color=0xef4444:t=fill", "-vframes", "1", out_path],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return os.path.abspath(out_path)

def prepare_real_demo_pdf(out_path="sample_report_2026.pdf"):
    s1 = b"BT /F1 20 Tf 60 710 Td (QUARTERLY REPORT 2026 - SUMMARY) Tj ET\n"
    s2 = b"BT /F1 20 Tf 60 710 Td (QUARTERLY REPORT 2026 - METRICS) Tj ET\n"
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 7 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(s1)).encode() + b" >>\nstream\n" + s1 + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 6 0 R /Resources << /Font << /F1 7 0 R >> >> >>\nendobj\n",
        b"6 0 obj\n<< /Length " + str(len(s2)).encode() + b" >>\nstream\n" + s2 + b"endstream\nendobj\n",
        b"7 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offs = [0]
    for o in objs:
        offs.append(len(buf))
        buf.extend(o)
    xref = len(buf)
    buf.extend(f"xref\n0 {len(offs)}\n0000000000 65535 f \n".encode())
    for off in offs[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode())
    buf.extend(f"trailer\n<< /Size {len(offs)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    with open(out_path, "wb") as f:
        f.write(buf)
    return os.path.abspath(out_path)

def prepare_smart_demo_file(accept_attr, idx):
    acc = (accept_attr or "").lower()
    if "pdf" in acc:
        return prepare_real_demo_pdf(f"demo_{idx}.pdf"), False
    if "svg" in acc:
        p = os.path.abspath(f"demo_{idx}.svg")
        with open(p, "w") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><circle cx="100" cy="100" r="80" fill="#38bdf8"/><rect x="65" y="65" width="70" height="70" fill="#facc15"/></svg>')
        return p, False
    if "csv" in acc:
        p = os.path.abspath(f"demo_{idx}.csv")
        with open(p, "w") as f:
            f.write("Month,Revenue,Users\nJan,12400,840\nFeb,15900,1120\nMar,21300,1650\n")
        return p, False
    if "json" in acc:
        p = os.path.abspath(f"demo_{idx}.json")
        with open(p, "w") as f:
            f.write('{"project":"DailyWebShortcuts","active":true,"items":["AI","Design","Dev"]}')
        return p, False
    return prepare_real_demo_photo(f"demo_before_{idx}.jpg", with_marker=False), True

def inject_mobile_cursor_and_clean_ui(driver):
    driver.execute_script("""
        ['[id*="cookie" i]','[class*="cookie" i]','[class*="cc-window" i]','[id*="consent" i]','[class*="consent" i]','[id*="gdpr" i]','[class*="gdpr" i]','[id*="onetrust" i]','iframe[src*="consent" i]']
        .forEach(s => document.querySelectorAll(s).forEach(el => el.remove()));
        const dismiss = ['continue with sd','continue with json crack','start using photopea','got it','no thanks','dismiss','close','accept all','accept','i agree','agree','skip'];
        document.querySelectorAll('button, a, [role="button"]').forEach(el => {
            const t = (el.innerText || el.getAttribute('aria-label') || '').trim().toLowerCase();
            if (dismiss.includes(t)) { try { el.click(); } catch(e) {} }
        });
        const old = document.getElementById('bot-cursor'); if (old) old.remove();
        const ptr = document.createElement('div');
        ptr.id = 'bot-cursor';
        ptr.style.cssText = 'position:fixed;width:24px;height:24px;z-index:2147483647;pointer-events:none;transition:left 0.28s ease,top 0.28s ease,transform 0.14s ease;left:210px;top:310px;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.55));';
        ptr.innerHTML = '<svg width="24" height="24" viewBox="0 0 28 28" fill="none"><path d="M4 2L23 14.5L14.2 16.5L18.5 24.5L15.3 26.2L11 18.2L4 23V2Z" fill="white" stroke="#0f172a" stroke-width="2.4" stroke-linejoin="round"/></svg>';
        document.body.appendChild(ptr);
        window.moveBotCursor = (x, y) => {
            ptr.style.left = Math.max(16, Math.min(390, Math.round(x))) + 'px';
            ptr.style.top = Math.max(85, Math.min(580, Math.round(y))) + 'px';
        };
        window.clickBotCursor = () => { ptr.style.transform = 'scale(0.8)'; setTimeout(() => ptr.style.transform = 'scale(1)', 150); };
    """)

def extract_interactive_dom_map(driver):
    return driver.execute_script("""
        const els = Array.from(document.querySelectorAll('input, textarea, select, canvas, button, a, [role="button"], [contenteditable="true"], .dcg-math-field'));
        const items = [];
        let id = 1;
        for (const el of els) {
            const r = el.getBoundingClientRect();
            const isFile = el.tagName === 'INPUT' && el.type === 'file';
            if (!isFile && (r.width < 18 || r.height < 14 || r.bottom < 0 || r.top > 760)) continue;
            el.setAttribute('data-bot-id', String(id));
            items.push({
                id: id++,
                tag: el.tagName.toLowerCase(),
                type: el.type || el.getAttribute('role') || '',
                text: (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').trim().slice(0, 45),
                accept: el.getAttribute('accept') || '',
                x: Math.round(r.left + r.width / 2),
                y: Math.round(r.top + r.height / 2),
                w: Math.round(r.width),
                h: Math.round(r.height)
            });
            if (items.length >= 28) break;
        }
        return items;
    """)

def plan_universal_actions(driver, tool, dom_map):
    snap = "vision_dom_probe.jpg"
    driver.save_screenshot(snap)
    prompt = f"""
    You are controlling a mobile browser (432x768) to demonstrate '{tool.get("tool_name")}' ({tool.get("real_use")}).
    Visible interactive elements: {json.dumps(dom_map)}
    Return a JSON list of 3 to 5 sequential actions to visibly demonstrate the core feature right away.
    Allowed action types:
    - {{"type":"upload","target_id":N}} (if file input exists)
    - {{"type":"type","target_id":N,"text":"realistic short demo input"}}
    - {{"type":"click","target_id":N}}
    - {{"type":"draw","target_id":N}} (for canvas)
    - {{"type":"spacebar"}} (for generators triggered by spacebar)
    - {{"type":"scroll","dy":250}}
    Return strictly JSON: {{"actions":[...]}}
    """
    res = _vision_json(prompt, [snap])
    if os.path.exists(snap):
        os.remove(snap)
    if res and isinstance(res.get("actions"), list) and res["actions"]:
        return res["actions"]

    fallback = []
    for el in dom_map:
        if el["type"] == "file":
            fallback.append({"type": "upload", "target_id": el["id"]})
        elif el["tag"] in ("textarea", "input") and el["type"] in ("", "text", "search", "url"):
            fallback.append({"type": "type", "target_id": el["id"], "text": tool.get("demo_input", "Hello World 2026")})
        elif el["tag"] == "canvas":
            fallback.append({"type": "draw", "target_id": el["id"]})
    for el in dom_map:
        if el["tag"] in ("button", "a") and any(k in el["text"].lower() for k in ["generate", "convert", "compress", "check", "start", "try", "demo", "create", "bake", "clean", "crop"]):
            fallback.append({"type": "click", "target_id": el["id"]})
            break
    return fallback or [{"type": "scroll", "dy": 260}]

def verify_clip_quality_with_vision(video_path, tool):
    if not os.path.exists(video_path) or os.path.getsize(video_path) < 120000:
        return False
    try:
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path]).decode().strip())
        if dur < 5.0:
            return False
        f1, f2 = f"{video_path}_q1.jpg", f"{video_path}_q2.jpg"
        subprocess.run(["ffmpeg", "-y", "-ss", str(round(dur * 0.35, 2)), "-i", video_path, "-vframes", "1", "-vf", "scale=540:960", f1], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        subprocess.run(["ffmpeg", "-y", "-ss", str(round(dur * 0.80, 2)), "-i", video_path, "-vframes", "1", "-vf", "scale=540:960", f2], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        verdict = _vision_json(
            f"Inspect these 2 frames from a demo of '{tool.get('tool_name')}' ({tool.get('real_use')}). "
            "Set valid=true ONLY if the tool interface is actually shown in action without login walls, 404/error messages, or giant cookie modals blocking the screen. Return JSON: {\"valid\": true/false}",
            [f1, f2]
        )
        for p in (f1, f2):
            if os.path.exists(p):
                os.remove(p)
        if verdict is not None:
            return bool(verdict.get("valid", True))
        return True
    except Exception:
        return False

def capture_single_tool_demo(tool, idx=0, quick_mode=False):
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains

    url = tool.get("tool_url", "")
    raw_recording = f"live_raw_{idx}.mkv"
    before_photo_img = ""
    success = False
    xvfb_proc = rec_proc = driver = None

    try:
        display_num = f":{99 + (idx % 10)}"
        xvfb_proc = subprocess.Popen(["Xvfb", display_num, "-screen", "0", "1080x1920x24", "-ac"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.2)
        os.environ["DISPLAY"] = display_num
        env = os.environ.copy()

        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        for arg in ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--kiosk", "--window-size=432,768", "--window-position=0,0", "--force-device-scale-factor=2.5", "--hide-scrollbars", "--disable-infobars"]:
            opts.add_argument(arg)
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("prefs", {"profile.default_content_setting_values.clipboard": 1, "profile.default_content_setting_values.notifications": 2})
        opts.add_argument("user-agent=Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36")

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(24)
        driver.get(url)
        print(f"Universal Agent [{idx + 1}]: {tool['tool_name']} ({url})...")
        time.sleep(4.0)

        body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 1200);").lower()
        has_pw = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        if has_pw or any(e in (driver.title or "").lower() or e in body_text for e in ERROR_INDICATORS) or len(body_text.strip()) < 15:
            return False, "", ""

        inject_mobile_cursor_and_clean_ui(driver)
        dom_map = extract_interactive_dom_map(driver)
        plan_actions = plan_universal_actions(driver, tool, dom_map)

        rec_proc = subprocess.Popen(
            ["ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0", "-video_size", "1080x1920", "-framerate", "30", "-i", display_num,
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "0", "-pix_fmt", "yuv420p", raw_recording],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        time.sleep(0.5)

        deadline = time.time() + (10.8 if quick_mode else 30.0)
        for act in plan_actions:
            if time.time() >= deadline - 1.5:
                break
            atype = act.get("type")
            tid = act.get("target_id")
            el = None
            if tid:
                found = driver.find_elements(By.CSS_SELECTOR, f"[data-bot-id='{tid}']")
                el = found[0] if found else None

            if atype == "upload" and el:
                demo_path, is_img = prepare_smart_demo_file(el.get_attribute("accept"), idx)
                if is_img:
                    before_photo_img = demo_path
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(210, 320);")
                time.sleep(0.3)
                el.send_keys(demo_path)
                time.sleep(2.4)
                inject_mobile_cursor_and_clean_ui(driver)
            elif atype == "type" and el:
                r = driver.execute_script("const b=arguments[0].getBoundingClientRect();return {x:b.left+b.width/2,y:b.top+b.height/2};", el)
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({r['x']}, {r['y']});")
                time.sleep(0.3)
                try:
                    el.click()
                except Exception:
                    pass
                ActionChains(driver).send_keys(act.get("text", tool.get("demo_input", "Demo 2026"))).perform()
                time.sleep(0.9)
            elif atype == "click" and el and el.is_displayed():
                r = driver.execute_script("const b=arguments[0].getBoundingClientRect();return {x:b.left+b.width/2,y:b.top+b.height/2};", el)
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({r['x']}, {r['y']});")
                time.sleep(0.3)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                try:
                    el.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", el)
                time.sleep(1.3)
            elif atype == "draw" and el and el.is_displayed():
                for s in range(3):
                    driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({170 + s*35}, {300 + s*25});")
                    ActionChains(driver).move_to_element_with_offset(el, -30 + s*25, -20 + s*20).click_and_hold().move_by_offset(65, 25).move_by_offset(-25, 40).release().perform()
                    time.sleep(0.6)
            elif atype == "spacebar":
                body = driver.find_element(By.TAG_NAME, "body")
                for s in range(4):
                    driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({120 + s*60}, 300);")
                    body.send_keys(Keys.SPACE)
                    time.sleep(1.0)
            elif atype == "scroll":
                driver.execute_script(f"window.scrollBy({{top: {int(act.get('dy', 240))}, behavior: 'smooth'}});")
                time.sleep(1.0)

        step = 0
        while time.time() < deadline:
            driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({130 + (step % 3) * 80}, {260 + (step % 2) * 110});")
            driver.execute_script(f"window.scrollBy({{top: {110 if step % 3 < 2 else -220}, behavior: 'smooth'}});")
            step += 1
            time.sleep(1.1)

        rec_proc.send_signal(signal.SIGINT)
        rec_proc.wait(timeout=10)
        rec_proc = None

        if verify_clip_quality_with_vision(raw_recording, tool):
            success = True
            print(f"Verified visual demo for {tool['tool_name']}.")
        else:
            print(f"Vision Gate rejected {tool['tool_name']}.")

    except Exception as e:
        print(f"Capture error on {tool.get('tool_name')}: {e}")
    finally:
        for p in (rec_proc, xvfb_proc):
            if p:
                try:
                    p.terminate()
                except Exception:
                    pass
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

    return success, raw_recording, before_photo_img

def build_video_sequence(captured_items, style, total_duration):
    valid_items = [it for it in captured_items if it.get("success") and os.path.exists(it.get("raw_video", ""))]
    if not valid_items:
        raise RuntimeError("Nessuna registrazione ha superato il controllo qualità.")

    clips = []
    badge_bg = style.get("badge", "yellow")
    n = len(valid_items)
    used_time = 0.0

    if n == 1 and valid_items[0].get("before_photo") and os.path.exists(valid_items[0]["before_photo"]):
        before_clip = "clip_before.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", valid_items[0]["before_photo"],
            "-filter_complex", "[0:v]scale=1080:1920,boxblur=16:2,eq=brightness=-0.30[bg];[0:v]scale=900:900[fg];[bg][fg]overlay=(W-w)/2:530,drawtext=text='BEFORE':fontcolor=white:fontsize=46:box=1:boxcolor=0xef4444@0.92:boxborderw=14:x=(w-text_w)/2:y=430,format=yuv420p[v]",
            "-map", "[v]", "-t", "2.0", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", before_clip
        ], check=True)
        clips.append(before_clip)
        used_time += 2.0

    seg_dur = round(max(8.0, total_duration - used_time + 0.30) / n, 3)
    for idx, item in enumerate(valid_items):
        tool = item["tool"]
        out_seg = f"seg_{idx}.mp4"
        prefix = f"#{idx + 1} " if n > 1 else ""
        t_dom = tool.get("tool_domain", "").strip().split("/")[0]
        label_txt = re.sub(r"[^A-Za-z0-9 ?!.\-/+]", "", f"{prefix}{tool.get('tool_name', '')} - {t_dom}").strip().upper()[:30]
        # Se la registrazione è più corta del segmento, rallentala invece di lasciare un fermo immagine
        raw_dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", item["raw_video"]
        ]).decode().strip())
        usable = max(0.1, raw_dur - 0.5)
        stretch = max(1.0, seg_dur / usable)
        if stretch > 1.5:
            raise RuntimeError(f"Registrazione troppo corta: {usable:.1f}s per un segmento di {seg_dur:.1f}s")
        subprocess.run([
            "ffmpeg", "-y", "-ss", "0.5", "-i", item["raw_video"],
            "-vf", f"setpts={stretch:.4f}*(PTS-STARTPTS),scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x090d16,drawtext=text='{label_txt}':fontcolor={badge_bg}:fontsize=34:box=1:boxcolor=black@0.88:boxborderw=14:x=(w-text_w)/2:y=78,drawtext=text='@DailyWebShortcuts':fontcolor=white@0.88:fontsize=25:x=(w-text_w)/2:y=152,fps=30,setsar=1,format=yuv420p",
            "-t", str(seg_dur), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", out_seg
        ], check=True)
        clips.append(out_seg)
    return clips
