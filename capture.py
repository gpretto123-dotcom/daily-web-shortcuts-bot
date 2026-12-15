import os
import re
import time
import signal
import subprocess
import urllib.request

ERROR_INDICATORS = [
    "404", "page not found", "not found", "hit a snag",
    "access denied", "just a moment", "attention required",
    "403 forbidden", "502 bad gateway"
]

def clean_ffmpeg_text(text, max_len=32):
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
                    [395, 395, 565, 565], radius=24,
                    fill=(239, 68, 68), outline=(255, 255, 255), width=5
                )
                draw.text((432, 472), "REMOVE", fill=(255, 255, 255))
            img.save(out_path, "JPEG", quality=94)
            return os.path.abspath(out_path)
        except Exception:
            vf = (
                "drawbox=x=400:y=400:w=160:h=160:color=0xef4444@0.95:t=fill,"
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
                "-vf", "drawbox=x=400:y=400:w=160:h=160:color=0xef4444:t=fill",
                "-vframes", "1", out_path
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        return os.path.abspath(out_path)

def prepare_real_demo_pdf(out_path="sample_report_2026.pdf"):
    pdf_bytes = (
        b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
        b"2 0 obj<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>endobj\n"
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 7 0 R >> >> >>endobj\n"
        b"4 0 obj<< /Length 74 >>stream\nBT /F1 22 Tf 72 700 Td (QUARTERLY REPORT 2026 - PAGE 1 SUMMARY) Tj ET\nendstream\nendobj\n"
        b"5 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 6 0 R "
        b"/Resources << /Font << /F1 7 0 R >> >> >>endobj\n"
        b"6 0 obj<< /Length 74 >>stream\nBT /F1 22 Tf 72 700 Td (QUARTERLY REPORT 2026 - PAGE 2 DETAILS) Tj ET\nendstream\nendobj\n"
        b"7 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
        b"xref\n0 8\n"
        b"0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000121 00000 n \n"
        b"0000000247 00000 n \n0000000371 00000 n \n0000000497 00000 n \n0000000621 00000 n \n"
        b"trailer<< /Size 8 /Root 1 0 R >>\nstartxref\n691\n%%EOF"
    )
    with open(out_path, "wb") as f:
        f.write(pdf_bytes)
    return os.path.abspath(out_path)

def inject_clean_enlarged_arrow_cursor(driver):
    driver.execute_script("""
        const selectors = [
            '[id*="cookie" i]', '[class*="cookie" i]',
            '[id*="consent" i]', '[class*="consent" i]',
            '[id*="gdpr" i]', '[class*="gdpr" i]',
            '[id*="onetrust" i]', '[class*="onetrust" i]',
            '[class*="welcome" i]', '[id*="welcome" i]',
            'iframe[src*="consent" i]', 'iframe[src*="cookie" i]'
        ];
        selectors.forEach(sel => document.querySelectorAll(sel).forEach(el => el.remove()));
        document.body.style.overflow = 'auto';

        const dismissWords = [
            'continue with json crack', 'start using photopea', 'start using vectorpea',
            'got it', 'no thanks', 'dismiss', 'close', 'accept all', 'skip'
        ];
        document.querySelectorAll('button, a, [role="button"]').forEach(el => {
            const t = (el.innerText || el.getAttribute('aria-label') || '').trim().toLowerCase();
            if (dismissWords.includes(t)) {
                try { el.click(); } catch (e) {}
            }
        });

        document.querySelectorAll('[role="dialog"], .modal, .overlay').forEach(el => {
            const rect = el.getBoundingClientRect();
            if (rect.width > 400 && rect.height > 300 && rect.width < 1050) {
                el.style.display = 'none';
            }
        });

        const old = document.getElementById('bot-cursor');
        if (old) old.remove();

        const ptr = document.createElement('div');
        ptr.id = 'bot-cursor';
        ptr.style.cssText = 'position:fixed;width:44px;height:44px;z-index:2147483647;pointer-events:none;transition:left 0.38s cubic-bezier(0.22,1,0.36,1),top 0.38s cubic-bezier(0.22,1,0.36,1),transform 0.14s ease;left:520px;top:480px;filter:drop-shadow(0 3px 6px rgba(0,0,0,0.45));';
        ptr.innerHTML = '<svg width="44" height="44" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M4 2L23 14.5L14.2 16.5L18.5 24.5L15.3 26.2L11 18.2L4 23V2Z" fill="white" stroke="#0f172a" stroke-width="2.2" stroke-linejoin="round"/></svg>';
        document.body.appendChild(ptr);

        window.moveBotCursor = (x, y) => {
            ptr.style.left = Math.max(20, Math.min(1020, Math.round(x))) + 'px';
            ptr.style.top = Math.max(120, Math.min(1780, Math.round(y))) + 'px';
        };
        window.clickBotCursor = () => {
            ptr.style.transform = 'scale(0.82)';
            setTimeout(() => { ptr.style.transform = 'scale(1)'; }, 160);
        };
    """)

def move_and_click_element(driver, el, pause_after=1.2):
    try:
        loc = el.location
        size = el.size
        cx = loc["x"] + min(max(size.get("width", 40) // 2, 12), 140)
        cy = loc["y"] + min(max(size.get("height", 20) // 2, 12), 45)
        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx}, {cy});")
        time.sleep(0.4)
        driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
        el.click()
        time.sleep(pause_after)
        return True
    except Exception:
        return False

def click_matching_buttons(driver, keywords, max_clicks=2, pause_after=1.4):
    from selenium.webdriver.common.by import By
    clicks = 0
    buttons = driver.find_elements(
        By.CSS_SELECTOR, "button, a[role='button'], input[type='submit'], [role='menuitem'], [role='tab']"
    )
    for btn in buttons:
        if clicks >= max_clicks:
            break
        try:
            txt = (
                btn.text or btn.get_attribute("value") or btn.get_attribute("aria-label") or ""
            ).strip().lower()
            if btn.is_displayed() and txt and any(k in txt for k in keywords):
                if move_and_click_element(driver, btn, pause_after=pause_after):
                    clicks += 1
                    print(f"Clicked '{txt}'")
        except Exception:
            continue
    return clicks

def drag_visible_sliders(driver, max_sliders=3, pause_after=0.9):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.action_chains import ActionChains
    moved = 0
    sliders = [s for s in driver.find_elements(By.CSS_SELECTOR, "input[type='range']") if s.is_displayed()]
    for sl in sliders[:max_sliders]:
        try:
            loc = sl.location
            w = max(60, sl.size.get("width", 140))
            cx = loc["x"] + w // 2
            cy = loc["y"] + sl.size.get("height", 20) // 2
            driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx}, {cy});")
            time.sleep(0.35)
            shift = 45 if moved % 2 == 0 else -45
            ActionChains(driver).move_to_element(sl).click_and_hold().move_by_offset(shift, 0).release().perform()
            driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx + shift}, {cy});")
            time.sleep(pause_after)
            moved += 1
        except Exception:
            continue
    return moved

def type_into_active_editor(driver, text_to_type):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains

    rich_editors = [
        el for el in driver.find_elements(
            By.CSS_SELECTOR, ".ace_editor, .CodeMirror, .monaco-editor, [contenteditable='true']"
        )
        if el.is_displayed() and el.size.get("width", 0) > 120
    ]
    if rich_editors:
        ed = rich_editors[0]
        loc = ed.location
        cx = loc["x"] + min(220, ed.size.get("width", 300) // 2)
        cy = loc["y"] + min(180, ed.size.get("height", 300) // 3)
        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx}, {cy});")
        time.sleep(0.35)
        driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
        ActionChains(driver).move_to_element_with_offset(ed, 60, 60).click().perform()
        time.sleep(0.25)
        ActionChains(driver).key_down(Keys.CONTROL).send_keys("a").key_up(Keys.CONTROL).send_keys(Keys.BACKSPACE).perform()
        time.sleep(0.2)
        for line in text_to_type.split("\\n"):
            ActionChains(driver).send_keys(line).send_keys(Keys.RETURN).perform()
            time.sleep(0.18)
        return True

    inputs = [
        el for el in driver.find_elements(
            By.CSS_SELECTOR, "textarea, input[type='text'], input[type='url'], input:not([type])"
        )
        if el.is_displayed() and el.size.get("width", 0) > 80
    ]
    if inputs:
        target = inputs[0]
        move_and_click_element(driver, target, pause_after=0.3)
        target.send_keys(Keys.CONTROL, "a")
        target.send_keys(Keys.BACKSPACE)
        clean_text = text_to_type.replace("\\n", "\n")[:95]
        for ch in clean_text:
            target.send_keys(ch)
            time.sleep(0.02)
        target.send_keys(Keys.RETURN)
        return True
    return False

def is_recording_visually_valid(video_path):
    if not os.path.exists(video_path) or os.path.getsize(video_path) < 85000:
        return False
    try:
        cmd = [
            "ffmpeg", "-v", "error", "-i", video_path,
            "-vf", "scale=180:320,signalstats",
            "-f", "null", "-"
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        if res.returncode != 0:
            return False
        cmd_dur = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", video_path
        ]
        dur = float(subprocess.check_output(cmd_dur).decode().strip())
        return dur >= 3.2
    except Exception:
        return False

  def capture_single_tool_demo(tool, idx=0, quick_mode=False):
    url = tool.get("tool_url", "")
    action_type = tool.get("action_type", "scroll_inspect")
    demo_input = tool.get("demo_input", "Productivity Demo")

    raw_recording = f"live_raw_{idx}.mp4"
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
        time.sleep(1.3)

        os.environ["DISPLAY"] = display_num
        env = os.environ.copy()

        opts = Options()
        if os.path.exists("/usr/bin/google-chrome"):
            opts.binary_location = "/usr/bin/google-chrome"
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument(f"--app={url}")
        opts.add_argument("--window-size=1080,1920")
        opts.add_argument("--window-position=0,0")
        opts.add_argument("--force-device-scale-factor=1.35")
        opts.add_argument("--hide-scrollbars")
        opts.add_argument("--disable-infobars")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        )

        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(24)
        print(f"Capturing live demo [{idx + 1}]: {tool['tool_name']} ({url})...")
        time.sleep(4.2)

        current_url = (driver.current_url or "").lower()
        page_title = (driver.title or "").lower()
        body_text = driver.execute_script("return (document.body.innerText || '').slice(0, 800);").lower()
        has_password = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        has_elements = driver.execute_script(
            "return document.querySelectorAll('canvas, input, textarea, button, a').length;"
        )

        is_blocked = (
            any(k in current_url for k in ["/login", "/signin", "/auth", "accounts."])
            or has_password
            or any(err in page_title or err in body_text for err in ERROR_INDICATORS)
            or (len(body_text.strip()) < 20 and has_elements < 3)
        )

        if is_blocked:
            print(f"Skipping blocked/login page: {url}")
            return False, "", ""

        try:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.3)
        except Exception:
            pass

        inject_clean_enlarged_arrow_cursor(driver)
        time.sleep(0.5)

        if action_type in ("photo_brush", "photo_compress", "photo_upload"):
            before_photo_img = prepare_real_demo_photo(
                f"demo_before_{idx}.jpg", with_marker=(action_type == "photo_brush")
            )

        rec_proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0",
                "-video_size", "1080x1920", "-framerate", "30", "-i", display_num,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", raw_recording
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(0.8)

        wait_scale = 0.65 if quick_mode else 1.15

        if action_type in ("photo_brush", "photo_compress", "photo_upload"):
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs and before_photo_img:
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(520, 760);")
                time.sleep(0.45)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                file_inputs[0].send_keys(before_photo_img)
                time.sleep(2.6 * wait_scale)
                click_matching_buttons(
                    driver,
                    ["continue with sd", "continue", "skip", "accept", "resize", "compress", "crop", "got it"],
                    max_clicks=2, pause_after=1.4
                )
                if action_type == "photo_brush":
                    canvases = [
                        c for c in driver.find_elements(By.TAG_NAME, "canvas")
                        if c.is_displayed() and c.size.get("width", 0) > 180
                    ]
                    if canvases:
                        cv = canvases[0]
                        loc = cv.location
                        cx = loc["x"] + cv.size["width"] // 2
                        cy = loc["y"] + cv.size["height"] // 2
                        driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({cx}, {cy});")
                        time.sleep(0.4)
                        actions = ActionChains(driver)
                        actions.move_to_element_with_offset(cv, 0, 0).click_and_hold()
                        for dx, dy in [(50, 0), (-95, 24), (95, 24), (-95, -45), (60, 0)]:
                            actions.move_by_offset(dx, dy)
                            driver.execute_script(
                                f"if(window.moveBotCursor) window.moveBotCursor({cx + dx}, {cy + dy});"
                            )
                        actions.release().perform()
                        time.sleep(4.8 * wait_scale)
                elif action_type == "photo_compress":
                    time.sleep(2.0 * wait_scale)
                    actions = ActionChains(driver)
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(340, 880);")
                    actions.move_by_offset(540, 880).click_and_hold().move_by_offset(-200, 0)
                    actions.move_by_offset(380, 0).move_by_offset(-180, 0).release().perform()
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(680, 880);")
                    time.sleep(3.5 * wait_scale)
                else:
                    drag_visible_sliders(driver, max_sliders=2, pause_after=1.1 * wait_scale)
                    time.sleep(3.5 * wait_scale)

        elif action_type == "pdf_upload":
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            if file_inputs:
                sample_pdf = prepare_real_demo_pdf(f"demo_doc_{idx}.pdf")
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(520, 740);")
                time.sleep(0.45)
                driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                file_inputs[0].send_keys(sample_pdf)
                time.sleep(2.6 * wait_scale)
                click_matching_buttons(
                    driver, ["merge", "split", "compress", "convert", "process", "continue"],
                    max_clicks=1, pause_after=3.5 * wait_scale
                )

        elif action_type in ("canvas_draw", "sketch_replay"):
            canvases = [c for c in driver.find_elements(By.TAG_NAME, "canvas") if c.is_displayed()]
            if canvases:
                cv = canvases[0]
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(420, 640);")
                time.sleep(0.4)
                actions = ActionChains(driver)
                actions.move_to_element_with_offset(cv, -130, -90).click_and_hold().move_by_offset(260, 0)
                actions.move_by_offset(0, 160).move_by_offset(-260, 0).move_by_offset(0, -160).release().perform()
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(660, 800);")
                time.sleep(0.7)
                actions.move_to_element_with_offset(cv, 0, 80).click_and_hold().move_by_offset(0, 150).release().perform()
                driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(540, 960);")
                if action_type == "sketch_replay":
                    click_matching_buttons(driver, ["play", "replay"], max_clicks=1, pause_after=3.2 * wait_scale)
                else:
                    time.sleep(3.5 * wait_scale)

        elif action_type == "spacebar_palette":
            body = driver.find_element(By.TAG_NAME, "body")
            for step in range(5):
                driver.execute_script(f"if(window.moveBotCursor) window.moveBotCursor({240 + step * 150}, 780);")
                body.send_keys(Keys.SPACE)
                time.sleep(1.4 * wait_scale)

        elif action_type == "diff_compare":
            textareas = [t for t in driver.find_elements(By.TAG_NAME, "textarea") if t.is_displayed()]
            if len(textareas) >= 2:
                move_and_click_element(driver, textareas[0], pause_after=0.3)
                textareas[0].send_keys("Delivery within 30 business days.\nStandard warranty: 12 months.\nFee: $49/month.")
                move_and_click_element(driver, textareas[1], pause_after=0.3)
                textareas[1].send_keys("Delivery within 5 business days.\nExtended warranty: 24 months.\nFee: $0/month.")
                click_matching_buttons(
                    driver, ["find difference", "compare", "diff"], max_clicks=1, pause_after=3.5 * wait_scale
                )

        elif action_type in ("code_card", "math_plot", "qr_generate", "text_type"):
            typed = type_into_active_editor(driver, demo_input)
            time.sleep(0.9 * wait_scale)
            if action_type == "code_card":
                click_matching_buttons(
                    driver, ["dark", "theme", "background", "padding"], max_clicks=1, pause_after=2.6 * wait_scale
                )
            elif action_type == "qr_generate":
                click_matching_buttons(
                    driver, ["create", "generate", "qr"], max_clicks=1, pause_after=2.6 * wait_scale
                )
            else:
                clicked = click_matching_buttons(
                    driver, ["export", "format", "validate", "check", "title case", "process", "solve"],
                    max_clicks=1, pause_after=2.4 * wait_scale
                )
                if not clicked or not typed:
                    driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(740, 680);")
                    time.sleep(2.4 * wait_scale)

        elif action_type == "graph_explore":
            driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(540, 760);")
            time.sleep(0.9)
            actions = ActionChains(driver)
            actions.move_by_offset(540, 760).click_and_hold().move_by_offset(-140, -90)
            actions.move_by_offset(240, 120).release().perform()
            driver.execute_script("if(window.moveBotCursor) window.moveBotCursor(640, 820);")
            time.sleep(3.2 * wait_scale)

        elif action_type == "photopea_canvas":
            click_matching_buttons(
                driver, ["new project", "create"], max_clicks=2, pause_after=1.3
            )
            canvases = [c for c in driver.find_elements(By.TAG_NAME, "canvas") if c.is_displayed()]
            if canvases:
                actions = ActionChains(driver)
                actions.move_to_element_with_offset(canvases[0], 0, 0).click_and_hold()
                actions.move_by_offset(140, 60).move_by_offset(-90, 110).release().perform()
            time.sleep(2.8 * wait_scale)

        else:
            sliders_moved = drag_visible_sliders(driver, max_sliders=3, pause_after=1.0 * wait_scale)
            clicked = click_matching_buttons(
                driver, ["generate", "random", "try", "preview", "start", "demo", "create", "play", "copy"],
                max_clicks=2, pause_after=1.4 * wait_scale
            )
            if sliders_moved == 0 and clicked == 0:
                for step in range(3):
                    driver.execute_script("window.scrollBy({top: 280, behavior: 'smooth'});")
                    driver.execute_script(
                        f"if(window.moveBotCursor) window.moveBotCursor({340 + step * 140}, {600 + step * 90});"
                    )
                    time.sleep(1.4 * wait_scale)

        time.sleep(1.3)
        rec_proc.send_signal(signal.SIGINT)
        rec_proc.wait(timeout=10)
        rec_proc = None

        if is_recording_visually_valid(raw_recording):
            success = True
            print(f"Captured crisp demo for {tool['tool_name']} ({os.path.getsize(raw_recording)} bytes).")
        else:
            print(f"Discarded invalid/short capture for {tool['tool_name']}.")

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
                "-map", "[v]", "-t", "2.0", "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", before_clip
            ],
            check=True
        )
        clips.append(before_clip)
        used_time += 2.0

    remaining = max(8.0, total_duration - used_time + 0.35)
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
        label_txt = clean_ffmpeg_text(raw_label, 32)

        cmd_r = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", raw_vid
        ]
        rec_dur = max(3.2, float(subprocess.check_output(cmd_r).decode().strip()))
        trim_start = 1.3 if rec_dur > 5.0 else 0.4
        usable = max(2.0, rec_dur - trim_start)
        pts = round(min(1.65, max(0.85, seg_dur / usable)), 4)

        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", str(trim_start), "-i", raw_vid,
                "-vf",
                f"setpts={pts}*PTS,crop=1080:1880:0:40,scale=1080:1920:flags=lanczos,"
                f"drawtext=text='{label_txt}':fontcolor={badge_bg}:fontsize=34:box=1:boxcolor=black@0.88:"
                f"boxborderw=14:x=(w-text_w)/2:y=62,"
                f"drawtext=text='@DailyWebShortcuts':fontcolor=white@0.85:fontsize=25:x=(w-text_w)/2:y=136,"
                f"tpad=stop_mode=clone:stop_duration=4,fps=30,setsar=1,format=yuv420p",
                "-t", str(seg_dur), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                "-video_track_timescale", "30000", "-pix_fmt", "yuv420p", out_seg
            ],
            check=True
        )
        clips.append(out_seg)

    return clips
          
