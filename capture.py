import os
import re
import json
import time
import random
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
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.35),
            )
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", (resp.text or "").strip(), flags=re.I).strip()
            return json.loads(raw)
        except Exception as e:
            print(f"Vision {model_name} warning: {e}")
            time.sleep(1.2)
    return None

def prepare_real_demo_photo(out_path="real_demo_photo.jpg", with_marker=False):
    try:
        req = urllib.request.Request("https://picsum.photos/id/1015/4000/3000.jpg", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp, open("base_photo.jpg", "wb") as f:
            f.write(resp.read())
        vf = (
            "drawbox=x=(iw-600)/2:y=(ih-600)/2:w=600:h=600:color=0xef4444@0.95:t=fill,"
            "drawtext=text='REMOVE':fontcolor=white:fontsize=100:x=(w-text_w)/2:y=(h-text_h)/2"
            if with_marker else "null"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", "base_photo.jpg", "-vf", vf, "-q:v", "2", out_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        return os.path.abspath(out_path)
    except Exception:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=960x960:rate=1", "-vframes", "1", out_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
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

def prepare_smart_demo_file(accept_attr, idx, tool=None):
    acc = (accept_attr or "").lower()
    desc = f"{(tool or {}).get('tool_name', '')} {(tool or {}).get('real_use', '')}".lower()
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
    needs_marker = any(k in desc for k in ("remove", "erase", "cleanup", "object", "watermark", "blemish", "inpaint"))
    return prepare_real_demo_photo(f"demo_before_{idx}.jpg", with_marker=needs_marker), needs_marker

def inject_human_cursor_and_clean_ui(driver):
    driver.execute_script("""
        ['[id*="cookie" i]','[class*="cookie" i]','[class*="cc-window" i]','[id*="consent" i]','[class*="consent" i]','[id*="gdpr" i]','[class*="gdpr" i]','[id*="onetrust" i]','iframe[src*="consent" i]']
        .forEach(s => document.querySelectorAll(s).forEach(el => el.remove()));
        const dismiss = ['continue with sd','continue with json crack','start using photopea','got it','no thanks','dismiss','close','accept all','accept','i agree','agree','skip'];
        document.querySelectorAll('button, a, [role="button"]').forEach(el => {
            const t = (el.innerText || el.getAttribute('aria-label') || '').trim().toLowerCase();
            if (dismiss.includes(t)) { try { el.click(); } catch(e) {} }
        });
        if (!document.getElementById('bot-cursor')) {
            const ptr = document.createElement('div');
            ptr.id = 'bot-cursor';
            ptr.style.cssText = 'position:fixed;width:26px;height:26px;z-index:2147483647;pointer-events:none;transition:left 0.34s cubic-bezier(0.22,1,0.36,1),top 0.34s cubic-bezier(0.22,1,0.36,1),transform 0.14s ease;left:210px;top:320px;filter:drop-shadow(0 3px 6px rgba(0,0,0,0.6));';
            ptr.innerHTML = '<svg width="26" height="26" viewBox="0 0 28 28" fill="none"><path d="M4 2L23 14.5L14.2 16.5L18.5 24.5L15.3 26.2L11 18.2L4 23V2Z" fill="white" stroke="#0f172a" stroke-width="2.4" stroke-linejoin="round"/></svg>';
            document.body.appendChild(ptr);
        }
        window.moveBotCursor = (x, y) => {
            const ptr = document.getElementById('bot-cursor');
            if (!ptr) return;
            ptr.style.left = Math.max(16, Math.min(390, Math.round(x))) + 'px';
            ptr.style.top = Math.max(85, Math.min(585, Math.round(y))) + 'px';
        };
        window.clickBotCursor = () => {
            const ptr = document.getElementById('bot-cursor');
            if (!ptr) return;
            ptr.style.transform = 'scale(0.76)';
            const ring = document.createElement('div');
            ring.style.cssText = 'position:fixed;width:30px;height:30px;border-radius:50%;border:3px solid #38bdf8;z-index:2147483646;pointer-events:none;left:' + ptr.style.left + ';top:' + ptr.style.top + ';transform:translate(-4px,-4px) scale(0.6);opacity:0.95;transition:all 0.35s ease-out;';
            document.body.appendChild(ring);
            requestAnimationFrame(() => { ring.style.transform = 'translate(-4px,-4px) scale(1.7)'; ring.style.opacity = '0'; });
            setTimeout(() => { ptr.style.transform = 'scale(1)'; ring.remove(); }, 360);
        };
    """)

def human_type(driver, el, text):
    try:
        el.click()
    except Exception:
        pass
    for ch in text:
        el.send_keys(ch)
        time.sleep(random.uniform(0.03, 0.08))

def extract_interactive_dom_map(driver):
    return driver.execute_script("""
        document.querySelectorAll('[data-bot-id]').forEach(e => e.removeAttribute('data-bot-id'));
        const els = Array.from(document.querySelectorAll('input, textarea, select, canvas, button, a, [role="button"], [role="slider"], [role="switch"], [contenteditable="true"], .dcg-math-field'));
        const items = [];
        let id = 1;
        for (const el of els) {
            const r = el.getBoundingClientRect();
            const isFile = el.tagName === 'INPUT' && el.type === 'file';
            if (!isFile && (r.width < 16 || r.height < 14 || r.bottom < 0 || r.top > 760)) continue;
            el.setAttribute('data-bot-id', String(id));
            items.push({
                id: id++,
                tag: el.tagName.toLowerCase(),
                type: el.type || el.getAttribute('role') || '',
                text: (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').trim().slice(0, 42),
                accept: el.getAttribute('accept') || '',
                x: Math.round(r.left + r.width / 2),
                y: Math.round(r.top + r.height / 2)
            });
            if (items.length >= 30) break;
        }
        return items;
    """)

def plan_human_demo_steps(driver, tool, dom_map, done=None):
    snap = "vision_step_probe.jpg"
    driver.save_screenshot(snap)
    prompt = f"""
    You are a human tech creator recording a live screen demo of '{tool.get("tool_name")}' ({tool.get("real_use")}) on mobile (432x768).
    Visible elements: {json.dumps(dom_map)}
    Give only the 1 to 4 NEXT actions that move towards a visible final result. Never repeat a completed action. Return an empty list once the result is on screen.
    Already done: {json.dumps(done or [])}
    When typing, use a realistic sentence from study or work (30 to 80 characters), never "Hello world" or "test". For text comparison, the two versions must differ in a meaningful detail such as a date or an amount.
    Allowed actions:
    - {{"type":"upload","target_id":N}}
    - {{"type":"type","target_id":N,"text":"natural short demo text"}}
    - {{"type":"click","target_id":N}}
    - {{"type":"drag","target_id":N,"dx":85,"dy":0}} (for sliders, splitters, handles)
    - {{"type":"draw","target_id":N}} (for canvas)
    - {{"type":"spacebar"}}
    - {{"type":"scroll","dy":220}}
    Return strictly JSON: {{"actions":[...]}}
    """
    res = _vision_json(prompt, [snap])
    if os.path.exists(snap):
        os.remove(snap)
    if res and isinstance(res.get("actions"), list) and res["actions"]:
        return res["actions"]

    if done or (res and res.get("actions") == []):
        return []
    fallback = []
    for el in dom_map:
        if el["type"] == "file":
            fallback.append({"type": "upload", "target_id": el["id"]})
        elif el["tag"] in ("textarea", "input") and el["type"] in ("", "text", "search", "url"):
            fallback.append({"type": "type", "target_id": el["id"], "text": tool.get("demo_input", "Hello World 2026")})
        elif el["tag"] == "canvas":
            fallback.append({"type": "draw", "target_id": el["id"]})
        elif el["type"] in ("slider", "range"):
            fallback.append({"type": "drag", "target_id": el["id"], "dx": 80, "dy": 0})
    for el in dom_map:
        if el["tag"] in ("button", "a") and any(k in el["text"].lower() for k in ["generate", "convert", "compress", "check", "start", "try", "demo", "create", "bake", "clean", "crop", "random"]):
            fallback.append({"type": "click", "target_id": el["id"]})
            break
    return fallback or [{"type": "scroll", "dy": 220}]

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
            f"Check these 2 frames from a demo of '{tool.get('tool_name')}' ({tool.get('real_use')}). "
            "Set valid=true ONLY if the tool interface is actually shown in action without login walls, 404/error messages, or blocking cookie popups. Return JSON: {\"valid\": true/false}",
            [f1, f2]
        )
        for p in (f1, f2):
            if os.path.exists(p):
                os.remove(p)
        return bool(verdict.get("valid", True)) if verdict is not None else True
    except Exception:
        return False

def wait_until_settled(driver, timeout=10.0):
    """Aspetta che lo schermo smetta di cambiare (fine caricamento). False se non si stabilizza."""
    end = time.time() + timeout
    time.sleep(0.5)
    previous, same = None, 0
    while time.time() < end:
        current = driver.get_screenshot_as_base64()
        same = same + 1 if current == previous else 0
        if same >= 2:
            return True
        previous = current
        time.sleep(0.35)
    return False

UI_AROUND_JS = """
const x = arguments[0], y = arguments[1];
return [...document.querySelectorAll('button,input,textarea,select,a,label,p,li,h1,h2,h3,td,[role="button"]')].filter(e => {
    const r = e.getBoundingClientRect();
    return r.width > 4 && r.height > 4 && r.left < x + 120 && r.right > x - 120 && r.top < y + 200 && r.bottom > y - 200;
}).length;
"""

def capture_single_tool_demo(tool, idx=0):
    """Registra la demo. I tempi in cui l'IA pensa vengono tagliati. Ritorna un dict oppure None."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains

    url = tool.get("tool_url", "")
    raw = f"live_raw_{idx}.mkv"
    xvfb = rec = driver = None
    try:
        display = f":{99 + (idx % 10)}"
        xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1080x1920x24", "-ac"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.2)
        os.environ["DISPLAY"] = display
        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        for arg in ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--kiosk", "--window-size=432,768",
                    "--window-position=0,0", "--force-device-scale-factor=2.5", "--hide-scrollbars", "--disable-infobars"]:
            opts.add_argument(arg)
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument("user-agent=Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36")
        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(24)
        driver.get(url)
        time.sleep(3.8)
        body = driver.execute_script("return (document.body.innerText || '').slice(0, 1200);").lower()
        has_pw = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        if has_pw or len(body.strip()) < 15 or any(e in (driver.title or "").lower() or e in body for e in ERROR_INDICATORS):
            return None

        inject_human_cursor_and_clean_ui(driver)
        # Il primo piano d'azione viene preparato PRIMA di registrare
        actions = plan_human_demo_steps(driver, tool, extract_interactive_dom_map(driver))

        rec = subprocess.Popen(["ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0", "-video_size", "1080x1920",
                                "-framerate", "30", "-i", display, "-c:v", "libx264", "-preset", "ultrafast",
                                "-crf", "0", "-pix_fmt", "yuv420p", raw],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        time.sleep(0.6)
        cuts, events, done = [], [], []

        for round_num in range(3):
            if round_num:
                start = time.time() - t0
                inject_human_cursor_and_clean_ui(driver)
                actions = plan_human_demo_steps(driver, tool, extract_interactive_dom_map(driver), done)
                cuts.append((start + 0.2, time.time() - t0))
            if not actions or time.time() - t0 > 60:
                break
            for act in actions[:5]:
                kind = act.get("type")
                found = driver.find_elements(By.CSS_SELECTOR, f"[data-bot-id='{act.get('target_id')}']")
                el = found[0] if found else None
                if kind in ("upload", "type", "click", "drag", "draw") and el is None:
                    continue
                x, y, label = 216, 384, ""
                try:
                    if el is not None:
                        if kind in ("click", "type", "drag", "draw"):
                            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                            time.sleep(0.35)
                        r = driver.execute_script("const b=arguments[0].getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2,(arguments[0].innerText||arguments[0].getAttribute('aria-label')||'').trim().slice(0,30)];", el)
                        x, y, label = r
                        if kind == "upload" and (x <= 0 or y <= 0):
                            x, y = 216, 320
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(arguments[0], arguments[1]);", x, y)
                    time.sleep(0.4)
                    when = time.time() - t0
                    ui = driver.execute_script(UI_AROUND_JS, x, y) if kind == "click" else 0
                    wait_from = None
                    if kind == "upload":
                        path, _ = prepare_smart_demo_file(el.get_attribute("accept"), idx, tool=tool)
                        label = f"file di {os.path.getsize(path) // 1024} KB"
                        driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                        wait_from = time.time() - t0 + 0.1
                        el.send_keys(path)
                    elif kind == "type":
                        label = act.get("text") or tool.get("demo_input") or "Weekly study plan"
                        human_type(driver, el, label)
                        time.sleep(0.6)
                    elif kind == "click":
                        driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                        wait_from = time.time() - t0 + 0.15
                        try:
                            el.click()
                        except Exception:
                            driver.execute_script("arguments[0].click();", el)
                    elif kind == "drag":
                        ActionChains(driver).click_and_hold(el).move_by_offset(int(act.get("dx", 80)), int(act.get("dy", 0))).release().perform()
                        time.sleep(1.0)
                    elif kind == "draw":
                        ActionChains(driver).move_to_element(el).click_and_hold().move_by_offset(60, 30).move_by_offset(-20, 40).release().perform()
                        time.sleep(0.8)
                    elif kind == "spacebar":
                        for _ in range(3):
                            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.SPACE)
                            time.sleep(0.8)
                    elif kind == "scroll":
                        driver.execute_script(f"window.scrollBy({{top: {int(act.get('dy', 220))}, behavior: 'smooth'}});")
                        time.sleep(0.9)
                    else:
                        continue
                except Exception as e:
                    print(f"Azione fallita ({kind}): {e}")
                    continue
                if wait_from is not None:
                    if wait_until_settled(driver):
                        ready = time.time() - t0
                        if ready > wait_from:
                            cuts.append((wait_from, ready))
                    time.sleep(0.8)  # il risultato resta visibile
                events.append({"t": when, "type": kind, "label": label, "x": x, "y": y, "ui": ui})
                done.append(f"{kind} {label}".strip())
                inject_human_cursor_and_clean_ui(driver)

        time.sleep(1.8)  # il risultato resta visibile
        if any(e["type"] == "type" and re.search(r"hello\s*world|lorem ipsum|^\s*test\b", e["label"], re.I) for e in events):
            print("Demo banale scartata.")
            return None
        rec.send_signal(signal.SIGINT)
        rec.wait(timeout=10)
        rec = None
        if len(events) < 2:
            print("Demo troppo povera: meno di 2 azioni riuscite.")
            return None

        clean = f"demo_clean_{idx}.mp4"
        drop = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in cuts) or "0"
        subprocess.run(["ffmpeg", "-y", "-i", raw, "-vf", f"select='not({drop})',setpts=N/30/TB", "-r", "30", "-an",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "14", clean], check=True)
        for ev in events:
            ev["t"] = max(0.0, ev["t"] - sum(max(0.0, min(ev["t"], b) - a) for a, b in cuts))
        if not verify_clip_quality_with_vision(clean, tool):
            return None
        return {"video": clean, "events": events, "duration": media_duration(clean), "tool": tool}
    except Exception as e:
        print(f"Capture error on {tool.get('tool_name')}: {e}")
        return None
    finally:
        for proc in (rec, xvfb):
            if proc:
                proc.terminate()
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

def media_duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "default=noprint_wrappers=1:nokey=1", path]).decode().strip())

def extract_keyframes(demo):
    frames = []
    for i, frac in enumerate((0.15, 0.55, 0.97)):
        out = f"key_{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-ss", f"{demo['duration'] * frac:.2f}", "-i", demo["video"],
                        "-frames:v", "1", "-vf", "scale=540:960", out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        frames.append(out)
    return frames

def build_video_sequence(demo, target):
    """Anteprima del risultato, poi la demo con stacchi e zoom sul punto dell'azione."""
    dur = demo["duration"]
    teaser = 1.2
    speed = min(1.8, max(0.8, dur / max(1.0, target - teaser)))  # >1 accelera
    marks = [0.0]
    for ev in demo["events"]:
        t = ev["t"] - 0.3
        if t - marks[-1] >= 1.2 and dur - t >= 1.2:
            marks.append(t)
    marks.append(dur)

    def crop_for(a):
        near = [e for e in demo["events"] if a <= e["t"] <= a + 1.0 and e.get("type") == "click" and e.get("ui", 0) >= 3]
        return (near[0]["x"] * 2.5, near[0]["y"] * 2.5) if near else None

    parts = [(max(0.0, dur - teaser), dur, 1.0, 1.0, (540, 960))]
    for i, (a, b) in enumerate(zip(marks, marks[1:])):
        zoom = 1.12 if crop_for(a) else 1.0  # il risultato finale si vede sempre intero
        if i == len(marks) - 2:
            zoom = 1.0
        parts.append((a, b, speed, zoom, crop_for(a) or (540, 960)))

    graph = [f"[0:v]split={len(parts)}" + "".join(f"[s{i}]" for i in range(len(parts)))]
    for i, (a, b, spd, z, (cx, cy)) in enumerate(parts):
        w, h = int(1080 / z) // 2 * 2, int(1920 / z) // 2 * 2
        x, y = int(min(max(cx - w / 2, 0), 1080 - w)), int(min(max(cy - h / 2, 0), 1920 - h))
        graph.append(f"[s{i}]trim={a:.3f}:{b:.3f},setpts=(PTS-STARTPTS)/{spd:.4f},crop={w}:{h}:{x}:{y},scale=968:1720,pad=1080:1920:56:200:color=0x090d16,setsar=1[p{i}]")
    total = teaser + dur / speed
    pad = max(0.0, target - total) + 0.3  # al massimo un breve fermo sul risultato
    if pad > 2.5:
        raise RuntimeError(f"Demo troppo corta ({total:.1f}s) per la voce ({target:.1f}s)")
    graph.append("".join(f"[p{i}]" for i in range(len(parts))) +
                 f"concat=n={len(parts)}:v=1:a=0,tpad=stop_mode=clone:stop_duration={pad:.2f},fps=30,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-y", "-i", demo["video"], "-filter_complex", ";".join(graph), "-map", "[v]",
                    "-t", f"{target:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "sequence.mp4"], check=True)
    return "sequence.mp4"
