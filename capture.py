import os
import re
import time
import signal
import subprocess
import urllib.request

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "403 forbidden", "502 bad gateway", "couldn't process your files",
    "damaged/corrupted file", "temporarily offline", "down for maintenance",
    "under maintenance", "codebase is aging", "service unavailable",
    "we'll be back soon"
]

def clean_ffmpeg_text(text, max_len=30):
    cleaned = re.sub(r"[^A-Za-z0-9 ?!.\-/+]", "", text).strip().upper()
    return cleaned[:max_len]

def prepare_real_demo_photo(out_path="real_demo_photo.jpg", with_marker=True):
    try:
        req = urllib.request.Request(
            "https://picsum.photos/id/1015/960/960.jpg",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as resp, open("base_photo.jpg", "wb") as f:
            f.write(resp.read())
        try:
            from PIL import Image, ImageDraw
            img = Image.open("base_photo.jpg").convert("RGB")
            if with_marker:
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle(
                    [390, 390, 570, 570], radius=24,
                    fill=(239, 68, 68), outline=(255, 255, 255), width=6
                )
                draw.text((430, 470), "REMOVE", fill=(255, 255, 255))
            img.save(out_path, "JPEG", quality=95)
            return os.path.abspath(out_path)
        except Exception:
            vf = (
                "drawbox=x=395:y=395:w=170:h=170:color=0xef4444@0.95:t=fill,"
                "drawtext=text='REMOVE':fontcolor=white:fontsize=28:x=422:y=466"
                if with_marker else "null"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", "base_photo.jpg", "-vf", vf, "-q:v", "2", out_path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
            )
            return os.path.abspath(out_path)
    except Exception:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=960x960:rate=1",
                "-vf", "drawbox=x=395:y=395:w=170:h=170:color=0xef4444:t=fill",
                "-vframes", "1", out_path
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        return os.path.abspath(out_path)

def prepare_real_demo_pdf(out_path="sample_report_2026.pdf"):
    s1 = b"BT /F1 20 Tf 60 710 Td (QUARTERLY REPORT 2026 - SUMMARY) Tj ET\n"
    s2 = b"BT /F1 20 Tf 60 710 Td (QUARTERLY REPORT 2026 - METRICS) Tj ET\n"
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 7 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(s1)).encode() + b" >>\nstream\n" + s1 + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 6 0 R /Resources << /Font << /F1 7 0 R >> >> >>\nendobj\n",
        b"6 0 obj\n<< /Length " + str(len(s2)).encode() + b" >>\nstream\n" + s2 + b"endstream\nendobj\n",
        b"7 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_start = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n".encode())
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode())
    buf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode()
    )
    with open(out_path, "wb") as f:
        f.write(buf)
    return os.path.abspath(out_path)

def inject_mobile_cursor_and_clean_ui(driver):
    driver.execute_script("""
        const selectors = [
            '[id*="cookie" i]', '[class*="cookie" i]', '[class*="cc-window" i]',
            '[id*="consent" i]', '[class*="consent" i]',
            '[id*="gdpr" i]', '[class*="gdpr" i]',
            '[id*="onetrust" i]', '[class*="onetrust" i]',
            '[class*="welcome" i]', '[id*="welcome" i]',
            'iframe[src*="consent" i]', 'iframe[src*="cookie" i]'
        ];
        selectors.forEach(sel => document.querySelectorAll(sel).forEach(el => el.remove()));
        document.body.style.overflow = 'auto';

        const dismissWords = [
            'continue with sd', 'continue with json crack', 'start using photopea',
            'start using vectorpea', 'got it', 'no thanks', 'dismiss',
            'close', 'accept all', 'accept', 'i agree', 'agree', 'skip'
        ];
        document.querySelectorAll('button, a, [role="button"]').forEach(el => {
            const t = (el.innerText || el.getAttribute('aria-label') || '').trim().toLowerCase();
            if (dismissWords.includes(t)) {
                try { el.click(); } catch (e) {}
            }
        });

        const old = document.getElementById('bot-cursor');
        if (old) old.remove();

        const ptr = document.createElement('div');
        ptr.id = 'bot-cursor';
        ptr.style.cssText = 'position:fixed;width:24px;height:24px;z-index:2147483647;pointer-events:none;transition:left 0.30s cubic-bezier(0.22,1,0.36,1),top 0.30s cubic-bezier(0.22,1,0.36,1),transform 0.14s ease;left:210px;top:310px;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.55));';
        ptr.innerHTML = '<svg width="24" height="24" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M4 2L23 14.5L14.2 16.5L18.5 24.5L15.3 26.2L11 18.2L4 23V2Z" fill="white" stroke="#0f172a" stroke-width="2.4" stroke-linejoin="round"/></svg>';
        document.body.appendChild(ptr);

        window.moveBotCursor = (x, y) => {
            ptr.style.left = Math.max(16, Math.min(390, Math.round(x))) + 'px';
            ptr.style.top = Math.max(85, Math.min(580, Math.round(y))) + 'px';
        };
        window.clickBotCursor = () => {
            ptr.style.transform = 'scale(0.80)';
            setTimeout(() => { ptr.style.transform = 'scale(1)'; }, 150);
        };
    """)

def move_and_click_element(driver, el, pause_after=0.75, click=True, scroll=True):
    try:
        if scroll:
            driver.execute_script("arguments[0].scrollIntoView({block:'center', behavior:'smooth'});", el)
            time.sleep(0.22)
        rect = driver.execute_script(
            "const r = arguments[0].getBoundingClientRect(); return {x: r.left + Math.min(24, r.width/2), y: r.top + r.height/2};",
            el
        )
        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({rect['x']}, {rect['y']});")
        time.sleep(0.30)
        if click:
            driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
            try:
                el.click()
            except Exception:
                driver.execute_script("arguments[0].click();", el)
        time.sleep(pause_after)
        return True
    except Exception:
        return False

def click_matching_buttons(driver, keywords, max_clicks=1, pause_after=0.85, scroll=True):
    from selenium.webdriver.common.by import By
    clicked = 0
    for kw in keywords:
        if clicked >= max_clicks:
            break
        candidates = driver.find_elements(By.CSS_SELECTOR, "button, a, [role='button'], input[type='submit'], label")
        for el in candidates:
            try:
                if not el.is_displayed():
                    continue
                txt = (el.text or el.get_attribute("value") or el.get_attribute("aria-label") or "").strip().lower()
                if kw in txt and 0 < len(txt) < 42:
                    if move_and_click_element(driver, el, pause_after=pause_after, click=True, scroll=scroll):
                        clicked += 1
                        break
            except Exception:
                continue
    return clicked

def is_recording_visually_valid(video_path):
    if not os.path.exists(video_path) or os.path.getsize(video_path) < 120000:
        return False
    try:
        cmd_dur = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", video_path
        ]
        dur = float(subprocess.check_output(cmd_dur).decode().strip())
        if dur < 5.0:
            return False
        probe_img = f"{video_path}_mid.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", str(round(dur * 0.5, 2)), "-i", video_path, "-vframes", "1", "-q:v", "4", probe_img],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        from PIL import Image, ImageStat
        im = Image.open(probe_img).convert("RGB")
        stat = ImageStat.Stat(im)
        avg_std = sum(stat.stddev) / 3.0
        avg_mean = sum(stat.mean) / 3.0
        if os.path.exists(probe_img):
            os.remove(probe_img)
        return avg_std > 12.0 and 12.0 < avg_mean < 248.0
    except Exception:
        return False

def resolve_effective_action(url, action_type):
    u = (url or "").lower()
    if any(k in u for k in ("realtimecolors", "coolors", "colorhunt")):
        return "spacebar_palette"
    if any(k in u for k in ("tldraw", "excalidraw", "kleki", "autodraw")):
        return "canvas_draw"
    if any(k in u for k in ("desmos", "geogebra")):
        return "math_plot"
    if any(k in u for k in ("quillbot", "convertcase", "jwt.io", "jsonformatter", "ray.so", "carbon.now", "charactercount", "languagetool", "cyberchef")):
        return "text_type"
    return action_type

def capture_single_tool_demo(tool, idx=0, quick_mode=False):
    url = tool.get("tool_url", "")
    action_type = resolve_effective_action(url, tool.get("action_type", "scroll_inspect"))
    demo_input = tool.get("demo_input", "Productivity Demo")

    raw_recording = f"live_raw_{idx}.mkv"
    before_photo_img = ""
    success = False

    xvfb_proc = None
    rec_proc = None
    driver = None

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.common.action_chains import ActionChains

        display_num = f":{99 + (idx % 10)}"
        xvfb_proc = subprocess.Popen(
            ["Xvfb", display_num, "-screen", "0", "1080x1920x24", "-ac"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(1.2)

        os.environ["DISPLAY"] = display_num
        env = os.environ.copy()

        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--kiosk")
        opts.add_argument("--window-size=432,768")
        opts.add_argument("--window-position=0,0")
        opts.add_argument("--force-device-scale-factor=2.5")
        opts.add_argument("--hide-scrollbars")
        opts.add_argument("--disable-infobars")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("prefs", {
            "profile.default_content_setting_values.clipboard": 1,
            "profile.default_content_setting_values.notifications": 2
        })
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Linux; Android 14; Pixel 8) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
        )

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(24)
        driver.get(url)
        print(f"Capturing mobile demo [{idx + 1}]: {tool['tool_name']} ({url})...")
        time.sleep(4.0)

        current_url = (driver.current_url or "").lower()
        page_title = (driver.title or "").lower()
        body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 1200);").lower()
        has_password = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        has_elements = driver.execute_script(
            "return document.querySelectorAll('canvas, input, textarea, button, a, svg').length;"
        )

        is_blocked = (
            any(k in current_url for k in ["/login", "/signin", "/auth", "accounts."])
            or has_password
            or any(err in page_title or err in body_text for err in ERROR_INDICATORS)
            or (len(body_text.strip()) < 20 and has_elements < 3)
        )
        if is_blocked:
            print(f"Skipping blocked/offline page: {url}")
            return False, "", ""

        try:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.25)
        except Exception:
            pass

        inject_mobile_cursor_and_clean_ui(driver)
        time.sleep(0.5)

        if action_type in ("photo_brush", "photo_compress", "photo_upload"):
            before_photo_img = prepare_real_demo_photo(
                f"demo_before_{idx}.jpg", with_marker=(action_type == "photo_brush")
            )

        rec_proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0",
                "-video_size", "1080x1920", "-framerate", "30", "-i", display_num,
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "0", "-pix_fmt", "yuv420p", raw_recording
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(0.6)

        target_dur = 10.8 if quick_mode else 17.5
        deadline = time.time() + target_dur
        step = 0
        u_low = url.lower()

        if action_type in ("photo_brush", "photo_compress", "photo_upload"):
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs and before_photo_img:
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(210, 320);")
                time.sleep(0.35)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                file_inputs[0].send_keys(before_photo_img)
                time.sleep(2.4)
                click_matching_buttons(
                    driver,
                    ["continue with sd", "continue", "skip", "accept", "got it", "compress", "resize"],
                    max_clicks=3, pause_after=0.9, scroll=False
                )
            while time.time() < deadline:
                if action_type == "photo_brush":
                    canvases = [
                        c for c in driver.find_elements(By.TAG_NAME, "canvas")
                        if c.is_displayed() and c.size.get("width", 0) > 120
                    ]
                    if canvases and step < 2:
                        cv = canvases[0]
                        cx = cv.location["x"] + cv.size["width"] // 2
                        cy = cv.location["y"] + cv.size["height"] // 2
                        offset = (step - 0.5) * 24
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx - 35}, {cy + offset});")
                        actions = ActionChains(driver)
                        actions.move_to_element_with_offset(cv, -35, int(offset)).click_and_hold()
                        actions.move_by_offset(70, 0).move_by_offset(-55, 16).move_by_offset(55, 0).release().perform()
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx + 35}, {cy + offset + 16});")
                        time.sleep(0.5)
                        click_matching_buttons(driver, ["clean", "erase", "remove"], max_clicks=1, pause_after=1.4, scroll=False)
                    else:
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({160 + (step % 3) * 50}, 320);")
                else:
                    if step == 1:
                        click_matching_buttons(driver, ["crop image", "compress", "resize", "download"], max_clicks=1, pause_after=1.2, scroll=False)
                    driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({140 + (step % 3) * 65}, 340);")
                step += 1
                time.sleep(0.9)

        elif action_type == "pdf_upload":
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs:
                sample_pdf = prepare_real_demo_pdf(f"demo_doc_{idx}.pdf")
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(210, 320);")
                time.sleep(0.35)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                file_inputs[0].send_keys(sample_pdf)
                time.sleep(2.4)
                click_matching_buttons(
                    driver, ["compress", "convert", "merge", "split", "process", "start"],
                    max_clicks=1, pause_after=2.6
                )
            while time.time() < deadline:
                body_now = driver.execute_script("return (document.body.innerText || '').toLowerCase();")
                if "couldn't process" in body_now or "corrupted" in body_now:
                    return False, "", ""
                dl_btns = [
                    b for b in driver.find_elements(By.CSS_SELECTOR, "a, button")
                    if b.is_displayed() and "download" in (b.text or "").lower()
                ]
                if dl_btns:
                    move_and_click_element(driver, dl_btns[0], pause_after=1.1, click=False, scroll=True)
                else:
                    driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({160 + (step % 3) * 45}, 340);")
                step += 1
                time.sleep(1.0)

        elif action_type in ("canvas_draw", "sketch_replay"):
            draw_tools = driver.find_elements(
                By.CSS_SELECTOR,
                "[aria-label*='draw' i], [aria-label*='pen' i], [aria-label*='pencil' i], "
                "[aria-label*='brush' i], [aria-label*='rectangle' i], [aria-label*='geo' i], "
                "[data-testid*='draw' i], [data-testid*='geo' i]"
            )
            activated = False
            for dt in draw_tools:
                if dt.is_displayed():
                    if move_and_click_element(driver, dt, pause_after=0.35, click=True, scroll=False):
                        activated = True
                        break
            if not activated:
                try:
                    driver.find_element(By.TAG_NAME, "body").send_keys("d")
                    time.sleep(0.3)
                except Exception:
                    pass
            canvases = [c for c in driver.find_elements(By.TAG_NAME, "canvas") if c.is_displayed()]
            while time.time() < deadline:
                if canvases:
                    cv = canvases[0]
                    dx = ((step % 4) - 1.5) * 42
                    dy = (((step // 2) % 3) - 1) * 38
                    driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({210 + dx}, {320 + dy});")
                    actions = ActionChains(driver)
                    actions.move_to_element_with_offset(cv, int(dx), int(dy)).click_and_hold()
                    actions.move_by_offset(68, 22).move_by_offset(-28, 46).move_by_offset(-48, -24).release().perform()
                else:
                    driver.execute_script("window.scrollBy({top: 120, behavior: 'smooth'});")
                step += 1
                time.sleep(0.75)

        elif action_type == "spacebar_palette":
            body = driver.find_element(By.TAG_NAME, "body")
            try:
                ActionChains(driver).move_to_element_with_offset(body, 210, 260).click().perform()
            except Exception:
                pass
            while time.time() < deadline:
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({115 + (step % 4) * 65}, 280);")
                body.send_keys(Keys.SPACE)
                time.sleep(1.15)
                step += 1

        elif action_type == "math_plot":
            math_fields = driver.find_elements(By.CSS_SELECTOR, ".dcg-math-field, .mq-editable-field, textarea, input[type='text']")
            target = next((f for f in math_fields if f.is_displayed()), None)
            if target:
                move_and_click_element(driver, target, pause_after=0.35, click=True, scroll=False)
                ActionChains(driver).send_keys("y=sin(x)*x").send_keys(Keys.ENTER).perform()
                time.sleep(1.2)
                ActionChains(driver).send_keys("y=cos(2*x)*3").send_keys(Keys.ENTER).perform()
            while time.time() < deadline:
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({240 + (step % 3) * 40}, {260 + (step % 2) * 80});")
                step += 1
                time.sleep(1.0)

        elif action_type in ("code_card", "qr_generate", "text_type"):
            if "quillbot" in u_low or "languagetool" in u_low:
                demo_input = "Me and my team uses this tool every day to fix grammar mistakes."
            elif "convertcase" in u_low:
                demo_input = "ACCIDENTALLY TYPED EVERYTHING IN ALL CAPS LOCK!"
            elif "cyberchef" in u_low:
                demo_input = "SGVsbG8gV29ybGQhIERhaWx5IFdlYiBTaG9ydGN1dHM="

            if "cyberchef" in u_low:
                click_matching_buttons(driver, ["from base64", "magic", "to hex"], max_clicks=1, pause_after=0.6, scroll=False)

            editors = [
                e for e in driver.find_elements(
                    By.CSS_SELECTOR,
                    "textarea, input[type='text'], [contenteditable='true'], .lt-textarea, #input-text"
                )
                if e.is_displayed()
            ]
            if editors:
                move_and_click_element(driver, editors[0], pause_after=0.30, scroll=False)
                try:
                    editors[0].send_keys(Keys.CONTROL, "a")
                    editors[0].send_keys(Keys.BACKSPACE)
                except Exception:
                    pass
                for chunk in [demo_input[i:i + 16] for i in range(0, len(demo_input), 16)]:
                    if time.time() >= deadline - 4.0:
                        break
                    editors[0].send_keys(chunk)
                    time.sleep(0.30)

            action_keywords = [
                "check grammar", "fix all", "fix",
                "title case", "sentence case", "lower case",
                "bake", "convert", "decode", "format", "beautify", "solve"
            ]
            click_matching_buttons(driver, action_keywords, max_clicks=2, pause_after=1.0, scroll=False)
            while time.time() < deadline:
                if "jwt.io" in u_low:
                    driver.execute_script("window.scrollBy({top: 150, behavior: 'smooth'});")
                    driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({150 + (step % 3) * 60}, 340);")
                    time.sleep(1.0)
                else:
                    clicked = click_matching_buttons(driver, action_keywords, max_clicks=1, pause_after=1.0, scroll=False)
                    if not clicked:
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({130 + (step % 3) * 75}, {280 + (step % 2) * 110});")
                        time.sleep(0.95)
                step += 1

        else:
            if "haikei" in u_low:
                driver.execute_script("window.scrollTo({top: 470, behavior: 'smooth'});")
                time.sleep(0.7)
            else:
                driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(0.4)
            while time.time() < deadline:
                toggles = [
                    el for el in driver.find_elements(
                        By.CSS_SELECTOR,
                        "input[type='checkbox'], [role='switch'], .handle, [class*='handle' i], .palette .place, .item .place"
                    )
                    if el.is_displayed()
                ]
                if toggles:
                    target_el = toggles[step % len(toggles)]
                    move_and_click_element(driver, target_el, pause_after=0.75, click=True)
                else:
                    clicked = click_matching_buttons(
                        driver,
                        ["random", "generate", "demo", "try", "preview", "start", "play", "copy", "next"],
                        max_clicks=1, pause_after=0.85, scroll=False
                    )
                    if not clicked:
                        direction = 150 if (step % 4) < 3 else -360
                        driver.execute_script(f"window.scrollBy({{top: {direction}, behavior: 'smooth'}});")
                        driver.execute_script(
                            f"if(window.moveBotCursor) window.moveBotCursor({120 + (step % 3) * 85}, {250 + (step % 3) * 95});"
                        )
                        time.sleep(1.0)
                step += 1

        rec_proc.send_signal(signal.SIGINT)
        rec_proc.wait(timeout=10)
        rec_proc = None

        if is_recording_visually_valid(raw_recording):
            success = True
            print(f"Captured lossless mobile demo for {tool['tool_name']}.")
        else:
            print(f"Discarded invalid capture for {tool['tool_name']}.")

    except Exception as e:
        print(f"Capture error on {tool.get('tool_name')}: {e}")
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

    return success, raw_recording, before_photo_img

def build_video_sequence(captured_items, style, total_duration):
    valid_items = [it for it in captured_items if it.get("success") and os.path.exists(it.get("raw_video", ""))]
    if not valid_items:
        raise RuntimeError("Nessuna registrazione reale riuscita: caricamento annullato per evitare video vuoti.")

    clips = []
    badge_bg = style.get("badge", "yellow")
    n = len(valid_items)

    used_time = 0.0
    if n == 1 and valid_items[0].get("before_photo") and os.path.exists(valid_items[0]["before_photo"]):
        before_clip = "clip_before.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", valid_items[0]["before_photo"],
                "-filter_complex",
                "[0:v]scale=1080:1920,boxblur=16:2,eq=brightness=-0.30[bg];"
                "[0:v]scale=900:900[fg];"
                "[bg][fg]overlay=(W-w)/2:530,"
                "drawtext=text='BEFORE':fontcolor=white:fontsize=46:box=1:boxcolor=0xef4444@0.92:"
                "boxborderw=14:x=(w-text_w)/2:y=430,"
                "format=yuv420p[v]",
                "-map", "[v]", "-t", "2.0", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "14",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", before_clip
            ],
            check=True
        )
        clips.append(before_clip)
        used_time += 2.0

    remaining = max(8.0, total_duration - used_time + 0.30)
    seg_dur = round(remaining / n, 3)

    for idx, item in enumerate(valid_items):
        tool = item["tool"]
        raw_vid = item["raw_video"]
        out_seg = f"seg_{idx}.mp4"
        prefix = f"#{idx + 1} " if n > 1 else ""

        t_name = tool.get("tool_name", "").strip()
        t_dom = tool.get("tool_domain", "").strip().split("/")[0]
        norm_name = re.sub(r"[^a-z0-9]", "", t_name.lower())
        norm_dom = re.sub(r"[^a-z0-9]", "", t_dom.split(".")[0].lower())
        raw_label = (
            f"{prefix}{t_dom}"
            if (not t_name or norm_name == norm_dom or norm_dom in norm_name)
            else f"{prefix}{t_name} - {t_dom}"
        )
        label_txt = clean_ffmpeg_text(raw_label, 30)

        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", "0.5", "-i", raw_vid,
                "-vf",
                f"scale=1080:1920:force_original_aspect_ratio=decrease,"
                f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x090d16,"
                f"drawtext=text='{label_txt}':fontcolor={badge_bg}:fontsize=34:box=1:boxcolor=black@0.88:"
                f"boxborderw=14:x=(w-text_w)/2:y=78,"
                f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.88:fontsize=25:x=(w-text_w)/2:y=152,"
                f"fps=30,setsar=1,format=yuv420p",
                "-t", str(seg_dur), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "14",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", out_seg
            ],
            check=True
        )
        clips.append(out_seg)

    return clips
