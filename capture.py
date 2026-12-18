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
import recipes as rcp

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

SUBJECT_DIR = "demo_assets"   # metti qui 2-3 foto libere con soggetto netto: subject_1.jpg, subject_2.jpg ...
PHOTO_IDS = [1015, 1025, 1011]
# viewer_value 1-5: 0 = solo log/salvataggio (fase di calibrazione); 2 = scarta le demo con punteggio <= 2
VIEWER_VALUE_DISCARD_AT = int(os.getenv("VIEWER_VALUE_DISCARD_AT", "0"))

def subject_photos():
    if not os.path.isdir(SUBJECT_DIR):
        return []
    return sorted(os.path.join(SUBJECT_DIR, f) for f in os.listdir(SUBJECT_DIR)
                  if f.lower().startswith("subject") and f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))

def _tool_text(tool):
    t = tool or {}
    return f"{t.get('tool_name', '')} {t.get('real_use', '')} {t.get('tool_url', '')}".lower()

def is_bg_removal_tool(tool):
    t = _tool_text(tool)
    return ("background" in t and any(k in t for k in ("remove", "erase", "cutout", "cut out", "transparent"))) or "remove.bg" in t

def is_canvas_tool(tool):
    t = _tool_text(tool)
    return any(k in t for k in ("draw", "sketch", "whiteboard", "diagram", "paint", "canvas", "flowchart", "doodle"))

def is_merge_tool(tool):
    return any(k in _tool_text(tool) for k in ("merge", "combine", "join "))

def prepare_real_demo_photo(out_path="real_demo_photo.jpg", with_marker=False, variant=0):
    marker = (
        "drawbox=x=(iw-600)/2:y=(ih-600)/2:w=600:h=600:color=0xef4444@0.95:t=fill,"
        "drawtext=text='REMOVE':fontcolor=white:fontsize=100:x=(w-text_w)/2:y=(h-text_h)/2"
    ) if with_marker else "null"
    subjects = subject_photos()
    try:
        if subjects:
            src_img = subjects[variant % len(subjects)]
        else:
            src_img = "base_photo.jpg"
            req = urllib.request.Request(f"https://picsum.photos/id/{PHOTO_IDS[variant % len(PHOTO_IDS)]}/4000/3000.jpg",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp, open(src_img, "wb") as f:
                f.write(resp.read())
        subprocess.run(["ffmpeg", "-y", "-i", src_img, "-vf", f"scale='min(3000,iw)':-2,{marker}", "-q:v", "2", out_path],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return os.path.abspath(out_path)
    except Exception:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=960x960:rate=1", "-vframes", "1", out_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        return os.path.abspath(out_path)

PDF_TITLES = [("QUARTERLY REPORT 2026 - SUMMARY", "QUARTERLY REPORT 2026 - METRICS"),
              ("PROJECT BRIEF - GOALS", "PROJECT BRIEF - TIMELINE")]

def prepare_real_demo_pdf(out_path="sample_report_2026.pdf", variant=0):
    t1, t2 = PDF_TITLES[variant % len(PDF_TITLES)]
    s1 = f"BT /F1 20 Tf 60 710 Td ({t1}) Tj ET\n".encode()
    s2 = f"BT /F1 20 Tf 60 710 Td ({t2}) Tj ET\n".encode()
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

def prepare_smart_demo_file(accept_attr, idx, tool=None, variant=0):
    """File di demo; `variant` dà un secondo file DIVERSO per i tool merge/combine."""
    acc = (accept_attr or "").lower()
    desc = _tool_text(tool)
    tag = f"{idx}_{variant}"
    if "pdf" in acc:
        return prepare_real_demo_pdf(f"demo_{tag}.pdf", variant), False
    if "svg" in acc:
        p = os.path.abspath(f"demo_{tag}.svg")
        fills = [("#38bdf8", "#facc15"), ("#f472b6", "#34d399")][variant % 2]
        with open(p, "w") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><circle cx="100" cy="100" r="80" fill="{fills[0]}"/><rect x="65" y="65" width="70" height="70" fill="{fills[1]}"/></svg>')
        return p, False
    if "csv" in acc:
        p = os.path.abspath(f"demo_{tag}.csv")
        with open(p, "w") as f:
            f.write("Month,Revenue,Users\nJan,12400,840\nFeb,15900,1120\nMar,21300,1650\n" if variant % 2 == 0
                    else "Month,Revenue,Users\nApr,22800,1710\nMay,25100,1900\nJun,27600,2240\n")
        return p, False
    if "json" in acc:
        p = os.path.abspath(f"demo_{tag}.json")
        with open(p, "w") as f:
            f.write('{"project":"DailyWebShortcuts","active":true,"items":["AI","Design","Dev"]}' if variant % 2 == 0
                    else '{"project":"Archive","active":false,"items":["Docs","Notes"]}')
        return p, False
    needs_marker = (not is_bg_removal_tool(tool)) and any(k in desc for k in ("remove", "erase", "cleanup", "object", "watermark", "blemish", "inpaint"))
    return prepare_real_demo_photo(f"demo_before_{tag}.jpg", with_marker=needs_marker, variant=variant), needs_marker

def inject_human_cursor_and_clean_ui(driver):
    return driver.execute_script("""
        const REJECT = ['reject all','reject','decline all','decline','deny','refuse','only necessary','necessary only','only essential','essential only','use necessary cookies only','allow necessary','allow essential','continue without accepting','rifiuta tutto','rifiuta tutti','rifiuta','solo necessari','solo i necessari','solo essenziali','refuser','tout refuser','nur notwendige','ablehnen'];
        const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 4 && r.height > 4 && s.visibility !== 'hidden' && s.display !== 'none'; };
        const BANNER = '[id*="cookie" i],[class*="cookie" i],[class*="cc-window" i],[id*="consent" i],[class*="consent" i],[id*="gdpr" i],[class*="gdpr" i],[id*="onetrust" i],[class*="onetrust" i],[role="dialog"][aria-label*="cookie" i],iframe[src*="consent" i]';
        const banners = [...document.querySelectorAll(BANNER)].filter(el => el !== document.body && el !== document.documentElement && vis(el) && !el.querySelector('textarea,canvas,input:not([type=checkbox]):not([type=radio])'));
        const clickBy = (root, words) => {
            for (const el of root.querySelectorAll('button,a,[role="button"],input[type="button"],input[type="submit"]')) {
                const t = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase();
                if (t && words.some(w => t === w || t.startsWith(w + ' ')) && vis(el)) { el.click(); return true; }
            }
            return false;
        };
        let status = 'none';
        for (const s of ['#onetrust-reject-all-handler','.ot-pc-refuse-all-handler','#CybotCookiebotDialogBodyButtonDecline','button[data-cookiefirst-action="reject"]','.cc-deny','.cmpboxbtnno','[data-testid="reject-all"]']) {
            const b = document.querySelector(s);
            if (b && vis(b)) { b.click(); status = 'rejected'; break; }
        }
        if (status === 'none' && banners.length) {
            for (const b of banners) { if (clickBy(b, REJECT)) { status = 'rejected'; break; } }
            if (status === 'none') {
                for (const b of banners) {
                    const x = [...b.querySelectorAll('button,a,[role="button"]')].find(e => vis(e) && (/^(×|x|✕|✖|close)$/i.test((e.innerText || '').trim()) || /close|dismiss/i.test(e.getAttribute('aria-label') || '')));
                    if (x) { x.click(); status = 'closed'; break; }
                }
            }
            if (status === 'none') { banners.forEach(b => b.remove()); status = 'removed'; }
        }
        const popups = ['continue with sd','continue with json crack','start using photopea','no thanks','not now','maybe later','skip','dismiss'];
        document.querySelectorAll('button, a, [role="button"]').forEach(el => {
            const t = (el.innerText || el.getAttribute('aria-label') || '').trim().toLowerCase();
            if (popups.includes(t)) { try { el.click(); } catch(e) {} }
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
        return status;
    """)

def human_type(driver, el, text):
    try:
        el.click()
    except Exception:
        pass
    for ch in text:
        el.send_keys(ch)
        time.sleep(random.uniform(0.6, 1.4) * min(0.055, 3.0 / max(1, len(text))))  # max ~3 s a testo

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
                multiple: !!el.multiple,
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
    If the tool merges/combines files and the file input has multiple=false, plan TWO separate upload actions (the bot will send two different files); if multiple=true one upload is enough.
    Stop planning only when the FINAL RESULT is on screen: a download button ready, a generated link, a QR code, or a clear final number. An uploaded file alone is not a result.
    For drawing/whiteboard/diagram tools: use several 'draw' actions (the bot draws a different larger shape each time) and type a short label, so at least 3 clear elements end up on the canvas. Never stop after a single shape.
    When a URL or text is needed, use a real, well-known public one (e.g. https://www.wikipedia.org) or a realistic sentence, never a made-up address.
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

FINAL_ISSUES_JS = """
const out = {errors: [], disabled: []};
const re = /(error|failed|couldn.t|could not|invalid|something went wrong|try again|unable to)/i;
document.querySelectorAll('div,span,p,li,h1,h2,h3,label,small,strong').forEach(el => {
    if (el.children.length > 2) return;
    const t = (el.innerText || '').trim();
    if (!t || t.length > 140 || !re.test(t)) return;
    const r = el.getBoundingClientRect();
    if (r.width < 10 || r.height < 8 || r.bottom < 0 || r.top > window.innerHeight) return;
    const c = (getComputedStyle(el).color.match(/\\d+/g) || [0,0,0]).map(Number);
    if (c[0] > 170 && c[1] < 90 && c[2] < 90) out.errors.push(t.slice(0, 60));
});
document.querySelectorAll('button,[role="button"],input[type="submit"]').forEach(b => {
    const r = b.getBoundingClientRect();
    if ((b.disabled || b.getAttribute('aria-disabled') === 'true') && r.width > 150 && r.height > 36 && r.bottom > 0 && r.top < window.innerHeight)
        out.disabled.push((b.innerText || b.value || '').trim().slice(0, 40));
});
return out;
"""

CONTENT_BBOX_JS = """
let l = 1e9, t = 1e9, r = 0, b = 0;
const W = window.innerWidth, H = window.innerHeight;
document.querySelectorAll('body *').forEach(el => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0 || s.position === 'fixed') return;
    const leaf = ['INPUT','TEXTAREA','BUTTON','IMG','CANVAS','svg','VIDEO','SELECT'].includes(el.tagName) ||
        [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (!leaf) return;
    const q = el.getBoundingClientRect();
    if (q.width < 4 || q.height < 4 || q.bottom <= 0 || q.top >= H) return;
    l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom);
});
if (r === 0) return null;
return {l: Math.max(0, l), t: Math.max(0, t), r: Math.min(W, r), b: Math.min(H, b)};
"""

def content_bbox(driver):
    """Riquadro del contenuto visibile, in pixel del video (1080x1920)."""
    try:
        bb = driver.execute_script(CONTENT_BBOX_JS)
        return {k: v * 2.5 for k, v in bb.items()} if bb else None
    except Exception:
        return None

def fit_zoom(bbox):
    """(zoom, cx) per riempire lo schermo quando il contenuto è stretto e corto; altrimenti None."""
    if not bbox or bbox["b"] > 0.66 * 1920:
        return None
    width = bbox["r"] - bbox["l"] + 80
    z = min(1.5, 1080 / max(width, 1), 1920 / (bbox["b"] + 80))
    return (z, (bbox["l"] + bbox["r"]) / 2) if z >= 1.12 else None

def final_state_issues(driver):
    try:
        res = driver.execute_script(FINAL_ISSUES_JS) or {}
    except Exception:
        return []
    return [f"errore rosso: {t}" for t in res.get("errors", [])[:3]] + [f"pulsante principale disabilitato: {t or '?'}" for t in res.get("disabled", [])[:3]]

def verify_success_proof(video_path, tool):
    """Prova di successo obbligatoria nei fotogrammi finali. None = impossibile verificare (Gemini)."""
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path]).decode().strip())
    frames = []
    for i, off in enumerate((2.0, 1.0, 0.25)):
        out = f"{video_path}_proof{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-ss", f"{max(0.0, dur - off):.2f}", "-i", video_path, "-frames:v", "1", "-vf", "scale=540:960", out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        frames.append(out)
    canvas_rule = (
        "EXCEPTION for drawing/whiteboard/diagram tools: the drawing counts as proof_visible=true (proof_type 'canvas') ONLY if there are at least 3 distinct, "
        "recognizable elements (e.g. shapes joined by arrows, or shapes with a text label) covering a good part of the canvas, tool UI still visible, no error. "
        "One small shape, a few scribbles or an almost empty canvas do NOT count. "
    ) if is_canvas_tool(tool) else ""
    res = _vision_json(
        f"These are the LAST frames of a demo of '{tool.get('tool_name')}' ({tool.get('real_use')}). "
        "proof_visible=true ONLY if the finished RESULT is visible: a ready download button/file name with size, a generated link, a QR code, "
        "or a real final number (e.g. size before/after, percentage saved, count, converted value) produced by the tool. "
        f"{canvas_rule}" "A value that was already on screen before the demo acted (defaults/prefilled fields) is NOT proof. Input only (just uploaded file), empty states, spinners, 'processing', or untouched default screens are NOT proof. "
        "A visible confirmation such as 'copied' or 'saved', together with the generated output, counts as proof. "
        "red_error_visible=true if any red error or failure message is on screen. main_button_disabled=true if the main action button is greyed out/disabled. "
        "blocking_popup=true if a cookie/login/paywall popup covers the tool. "
        "readable_numbers = numbers, percentages or file sizes literally readable in the frames, exactly as displayed (max 4, empty list if none). "
        "viewer_value = integer 1-5: judge as a NON-TECHNICAL viewer who sees ONLY these frames, with no voice-over. Can they understand within 2 seconds what the tool is for and what it just produced, without technical knowledge? "
        "1 = technical screen, codes or jargon, meaning unclear; 2 = a result is visible but needs expertise to interpret; 3 = understandable only after some thought; 4 = clear result, tiny effort; 5 = immediate visual result (converted file, generated image/QR/link, obvious before/after). "
        "Be strict: use 5 rarely and answer 3 or less when in doubt. "
        "Return JSON: {\"proof_visible\":bool,\"proof_type\":\"download|link|qr|number|canvas|other|none\",\"proof_text\":\"what is shown\","
        "\"red_error_visible\":bool,\"main_button_disabled\":bool,\"blocking_popup\":bool,\"readable_numbers\":[\"...\"],\"reason\":\"short\",\"viewer_value\":1}",
        frames)
    for p in frames:
        if os.path.exists(p):
            os.remove(p)
    if res is None:
        return None
    ok = bool(res.get("proof_visible")) and not res.get("red_error_visible") and not res.get("main_button_disabled") and not res.get("blocking_popup")
    nums = [str(n).strip() for n in (res.get("readable_numbers") or []) if str(n).strip()][:4]
    try:
        vv = max(1, min(5, int(res.get("viewer_value"))))
    except (TypeError, ValueError):
        vv = None
    return {"ok": ok, "type": res.get("proof_type", ""), "text": res.get("proof_text", ""), "readable_numbers": nums, "reason": res.get("reason", ""), "viewer_value": vv}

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

def make_step(kind, act, by_id, label):
    step = {"type": kind}
    el = by_id.get(act.get("target_id"))
    if el:
        step["desc"] = rcp.describe_element(el)
    if kind == "type":
        step["text"] = label
    if kind == "drag":
        step.update({"dx": act.get("dx", 80), "dy": act.get("dy", 0)})
    if kind == "scroll":
        step["dy"] = act.get("dy", 220)
    return step

def get_round_actions(driver, tool, dom_map, done, rs):
    """Se c'è una ricetta valida la riproduce; altrimenti (o se la pagina è cambiata) pianifica l'IA."""
    if rs.get("active"):
        if rs["pos"] >= len(rs["rounds"]):
            return []
        resolved = []
        for st in rs["rounds"][rs["pos"]]:
            act = {k: v for k, v in st.items() if k != "desc"}
            if st.get("desc"):
                el = rcp.find_element(dom_map, st["desc"])
                if not el:
                    resolved = None
                    break
                act["target_id"] = el["id"]
            resolved.append(act)
        if resolved:
            rs["pos"] += 1
            return resolved
        print("Ricetta non più valida su questa pagina: passo al piano dell'IA")
        rs["active"] = False
    return plan_human_demo_steps(driver, tool, dom_map, done)

def capture_single_tool_demo(tool, idx=0, recipes=None):
    """Registra la demo. Ritorna (demo, fail_kind). fail_kind: None | 'real' | 'infra' | 'skip'.
    'infra' e 'skip' non contano come fallimenti della ricetta."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.common.exceptions import TimeoutException

    if is_bg_removal_tool(tool) and not subject_photos():
        print(f"{tool.get('tool_name')}: serve una foto con soggetto in {SUBJECT_DIR}/ (subject_*.jpg). Saltato.")
        return None, "skip"

    merge = is_merge_tool(tool)
    recipe_rounds = rcp.usable_recipe(recipes, tool) if recipes is not None else None
    rs = {"rounds": recipe_rounds or [], "pos": 0, "active": bool(recipe_rounds)}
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
        if os.getenv("MOBILE_EMULATION", "1") == "1":
            try:  # viewport mobile reale: i siti usano il layout mobile e non sforano a destra
                driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                    "width": 432, "height": 768, "deviceScaleFactor": 2.5, "mobile": True,
                    "screenWidth": 432, "screenHeight": 768})
            except Exception as e:
                print(f"Emulazione mobile non disponibile: {e}")
        try:
            driver.get(url)
        except TimeoutException:
            print("Timeout di caricamento (rete): non conta come fallimento.")
            return None, "infra"
        time.sleep(3.8)
        body = driver.execute_script("return (document.body.innerText || '').slice(0, 1200);").lower()
        has_pw = driver.execute_script("return document.querySelectorAll('input[type=\"password\"]').length > 0;")
        if has_pw or len(body.strip()) < 15 or any(e in (driver.title or "").lower() or e in body for e in ERROR_INDICATORS):
            print("Pagina con errore, login o vuota.")
            return None, "real"

        inject_human_cursor_and_clean_ui(driver)
        dom_map = extract_interactive_dom_map(driver)
        actions = get_round_actions(driver, tool, dom_map, [], rs)

        rec = subprocess.Popen(["ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0", "-video_size", "1080x1920",
                                "-framerate", "30", "-i", display, "-c:v", "libx264", "-preset", "ultrafast",
                                "-crf", "0", "-pix_fmt", "yuv420p", raw],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        time.sleep(0.6)
        cuts, events, done, rec_rounds, uploaded = [], [], [], [], set()
        upload_n = 0
        draw_n = 0

        for round_num in range(3):
            if round_num:
                start = time.time() - t0
                inject_human_cursor_and_clean_ui(driver)
                dom_map = extract_interactive_dom_map(driver)
                actions = get_round_actions(driver, tool, dom_map, done, rs)
                cuts.append((start + 0.2, time.time() - t0))
            if not actions or time.time() - t0 > 60:
                break
            by_id = {e["id"]: e for e in dom_map}
            round_steps = []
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
                        accept = el.get_attribute("accept")
                        multiple = el.get_attribute("multiple") is not None
                        if merge and multiple:
                            p1, _ = prepare_smart_demo_file(accept, idx, tool=tool, variant=0)
                            p2, _ = prepare_smart_demo_file(accept, idx, tool=tool, variant=1)
                            paths, label = [p1, p2], "2 file diversi"
                        else:
                            p1, _ = prepare_smart_demo_file(accept, idx, tool=tool, variant=upload_n if merge else 0)
                            paths, label = [p1], f"file di {os.path.getsize(p1) // 1024} KB"
                        upload_n += 1
                        driver.execute_script("if(window.clickBotCursor) window.clickBotCursor();")
                        wait_from = time.time() - t0 + 0.1
                        el.send_keys("\n".join(paths))
                        uploaded.update(paths)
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
                        sx, sy = [(-100, -120), (60, 40), (-80, 170)][draw_n % 3]
                        path = [[(120, 0), (0, 90), (-120, 0), (0, -90)], [(70, -80), (70, 80), (-140, 0)], [(60, 40), (60, -40), (60, 40), (60, -40)]][draw_n % 3]
                        chain = ActionChains(driver).move_to_element(el).move_by_offset(sx, sy).click_and_hold()
                        for dx, dy in path:
                            chain = chain.move_by_offset(dx, dy).pause(0.15)
                        chain.release().perform()
                        draw_n += 1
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
                round_steps.append(make_step(kind, act, by_id, label))
                done.append(f"{kind} {label}".strip())
                inject_human_cursor_and_clean_ui(driver)
            if round_steps:
                rec_rounds.append(round_steps)

        last = events[-1] if events else {}
        copied = last.get("type") == "click" and re.search(r"cop(y|ia)", last.get("label", ""), re.I)
        time.sleep(0.6 if copied else 1.8)  # dopo Copy la conferma ("copied") dura poco: va ripresa subito
        bbox = content_bbox(driver)
        issues = final_state_issues(driver)
        try:
            iw, sw = driver.execute_script("return [window.innerWidth, document.documentElement.scrollWidth];")
            print(f"Larghezza viewport {iw}px, contenuto {sw}px" + ("  <-- CONTENUTO TAGLIATO A DESTRA" if sw > iw + 8 else ""))
        except Exception:
            pass
        rec.send_signal(signal.SIGINT)
        rec.wait(timeout=10)
        rec = None

        if any(e["type"] == "type" and re.search(r"hello\s*world|lorem ipsum|^\s*test\b", e["label"], re.I) for e in events):
            print("Demo banale scartata.")
            return None, "real"
        if len(events) < 2:
            print("Demo troppo povera: meno di 2 azioni riuscite.")
            return None, "real"
        if merge and len(uploaded) < 2:
            print("Tool merge: servono 2 file distinti, ne è stato caricato 1.")
            return None, "real"
        if issues:
            print(f"Schermata finale scartata: {issues}")
            return None, "real"

        clean = f"demo_clean_{idx}.mp4"
        drop = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in cuts) or "0"
        subprocess.run(["ffmpeg", "-y", "-i", raw, "-vf", f"select='not({drop})',setpts=N/30/TB", "-r", "30", "-an",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "14", clean], check=True)
        for ev in events:
            ev["t"] = max(0.0, ev["t"] - sum(max(0.0, min(ev["t"], b) - a) for a, b in cuts))
        length = media_duration(clean)
        if length > 42:
            print(f"Demo troppo lunga dopo i tagli ({length:.0f}s).")
            return None, "real"
        if not verify_clip_quality_with_vision(clean, tool):
            return None, "real"
        proof = verify_success_proof(clean, tool)
        if proof is None:
            print("Prova di successo non verificabile (Gemini): non conta come fallimento.")
            return None, "infra"
        if not proof["ok"]:
            print(f"Nessuna prova di successo nei fotogrammi finali: {proof.get('reason')}")
            return None, "real"
        if recipes is not None:
            rcp.record_success(recipes, tool, rec_rounds)
        vv = proof.get("viewer_value")
        mode = f"scarto se <= {VIEWER_VALUE_DISCARD_AT}" if VIEWER_VALUE_DISCARD_AT else "solo log"
        print(f"VIEWER_VALUE {tool.get('tool_domain')} = {vv} ({mode})")
        if VIEWER_VALUE_DISCARD_AT and vv is not None and vv <= VIEWER_VALUE_DISCARD_AT:
            print(f"Demo scartata per viewer_value {vv}: {proof.get('reason')}")
            return None, "quality"
        return {"video": clean, "events": events, "duration": length, "tool": tool, "proof": proof, "bbox": bbox}, None
    except Exception as e:
        kind = rcp.classify_error(e)
        print(f"Capture error on {tool.get('tool_name')} ({kind}): {e}")
        return None, kind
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

    fit = fit_zoom(demo.get("bbox"))
    if fit and len(parts) > 1:  # anteprima e finale: il contenuto riempie lo schermo invece di restare in un angolo
        parts[0] = (parts[0][0], parts[0][1], parts[0][2], fit[0], (fit[1], 0))
        parts[-1] = (parts[-1][0], parts[-1][1], parts[-1][2], fit[0], (fit[1], 0))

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
    
