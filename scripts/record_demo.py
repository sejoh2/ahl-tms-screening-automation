"""Record the demo video (no audio, burned-in subtitles) with Playwright.

Usage, local stack (docker compose up -d):
    python scripts/record_demo.py
Usage, hosted copy on Render:
    DEMO_APP_URL=https://ahl-tms-engine.onrender.com DEMO_N8N_URL=https://ahl-tms-n8n.onrender.com
    DEMO_LIVE_RUN=<run id> DEMO_LIVE_TEXT="..." python scripts/record_demo.py
Writes docs/video/AHL_TMS_demo.mp4 and AHL_TMS_demo.srt. Page loads are cut out of the video.
n8n is signed in before recording starts (login read from .env), so the sign-in page is never filmed.
"""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "video"
APP = os.environ.get("DEMO_APP_URL", "http://localhost:8000").rstrip("/")
N8N = os.environ.get("DEMO_N8N_URL", "http://localhost:5678").rstrip("/")
RUN = "20261126T082426Z-14e1636a"
LIVE_RUN = os.environ.get("DEMO_LIVE_RUN", "20261126T085901Z-14e1636a")
LIVE_TEXT = os.environ.get("DEMO_LIVE_TEXT", "This one went end to end in about 2 minutes.")
W, H = 1440, 900
FPS = 25


def env():
    vals = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip()
    return vals


CAPTION_JS = """(t) => {
  let el = document.getElementById('__cap');
  if (!el) {
    el = document.createElement('div');
    el.id = '__cap';
    el.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);max-width:1100px;' +
      'background:rgba(20,28,24,.88);color:#fff;font:500 21px/1.4 "Public Sans",Segoe UI,Arial,sans-serif;' +
      'padding:10px 18px;border-radius:6px;z-index:2147483647;text-align:center;pointer-events:none';
    document.body.appendChild(el);
  }
  el.textContent = t;
  el.style.display = t ? 'block' : 'none';
}"""

APP_READY = "document.querySelector('h1') && !document.querySelector('.skeleton')"


class Recorder:
    def __init__(self, page):
        self.page = page
        self.t0 = time.monotonic()
        self.cues = []   # (start, end, text) in raw video time
        self.cuts = []   # (start, end) raw spans removed from the video

    def now(self):
        return time.monotonic() - self.t0

    def _end_cue(self):
        if self.cues and self.cues[-1][1] is None:
            self.cues[-1] = (self.cues[-1][0], self.now(), self.cues[-1][2])

    def say(self, text):
        self._end_cue()
        self.cues.append((self.now(), None, text))
        self.page.evaluate(CAPTION_JS, text)

    def goto(self, url, ready=APP_READY, settle=0.5):
        """Load a page with the load itself cut out of the final video."""
        self._end_cue()
        a = self.now()
        self.page.goto(url, wait_until="domcontentloaded", timeout=90000)
        self.page.wait_for_function(ready, timeout=90000)
        self.page.wait_for_timeout(int(settle * 1000))
        self.cuts.append((a, self.now()))

    def cut(self, fn):
        """Run an action whose frames should not appear (e.g. closing a popup)."""
        self._end_cue()
        a = self.now()
        fn()
        self.cuts.append((a, self.now()))

    def wait(self, s):
        self.page.wait_for_timeout(int(s * 1000))

    def out_time(self, t):
        removed = sum(min(b, t) - a for a, b in self.cuts if a < t)
        return t - removed

    def srt(self):
        def ts(x):
            ms = int(round(max(x, 0) * 1000))
            return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
        cues = [(self.out_time(a), self.out_time(b), t) for a, b, t in self.cues if t]
        return "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(cues, 1))


def smooth_scroll(page, y, steps=25):
    page.evaluate("""([y, steps]) => new Promise(r => { const s = scrollY, d = (y - s) / steps; let i = 0;
      const f = () => { scrollTo(0, s + d * ++i); i < steps ? requestAnimationFrame(f) : r(); }; f(); })""", [y, steps])


def jump_to(page, selector, offset=90):
    page.evaluate("([s, o]) => { const e = document.querySelector(s); if (e) scrollTo(0, e.getBoundingClientRect().top + scrollY - o) }",
                  [selector, offset])


def n8n_sign_in(browser, e):
    ctx = browser.new_context(viewport={"width": W, "height": H})
    pg = ctx.new_page()
    pg.goto(N8N + "/signin", wait_until="domcontentloaded")
    pg.wait_for_selector("input[type=password]", timeout=30000)
    pg.locator("input[type=email], input[name=emailOrLdapLoginId], input[name=email]").first.fill(e["N8N_OWNER_EMAIL"])
    pg.fill("input[type=password]", e["N8N_OWNER_PASSWORD"])
    pg.keyboard.press("Enter")
    pg.wait_for_url(lambda u: "signin" not in u, timeout=20000)
    state = ctx.storage_state()
    ctx.close()
    return state


def tidy_n8n(page):
    """Close n8n's onboarding checklist so it doesn't cover the workflow."""
    page.wait_for_timeout(1500)
    page.evaluate("""() => {
      const label = [...document.querySelectorAll('*')].find(e => e.children.length === 0 && e.textContent.trim() === 'Production Checklist');
      if (!label) return;
      let box = label;
      for (let i = 0; i < 6 && box; i++) {
        const btn = box.querySelector('button, [role=button], [class*=close]');
        if (btn) { btn.click(); return; }
        box = box.parentElement;
      }
    }""")
    page.wait_for_timeout(600)
    page.evaluate("""() => {
      const label = [...document.querySelectorAll('*')].find(e => e.children.length === 0 && e.textContent.trim() === 'Production Checklist');
      if (!label) return;
      let box = label; for (let i = 0; i < 4 && box.parentElement; i++) box = box.parentElement;
      box.style.display = 'none';
    }""")


def main():
    e = env()
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "_raw"
    shutil.rmtree(tmp, ignore_errors=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        state = n8n_sign_in(b, e)
        ctx = b.new_context(viewport={"width": W, "height": H}, storage_state=state,
                            record_video_dir=str(tmp), record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        r = Recorder(page)

        r.goto(APP)
        r.say("AHL TMS screening: reads an investment memo and audited financials, checks them, and fills AHL's TMS template.")
        r.wait(6)
        page.get_by_role("button", name="Needs review").first.click()
        r.say("Every screening is listed with its status, draft score, High findings and how much was verified against the source.")
        r.wait(6)

        r.goto(APP + "/new")
        r.say("To screen a deal, the analyst uploads two PDFs here: the investment memo and the financial statements.")
        r.wait(5.5)
        r.say("That is all they do. No n8n screens, no terminal. The page lists what happens next.")
        r.wait(5)

        r.goto(N8N + "/workflow/ahlTmsScreening1", ready="document.querySelectorAll('[data-test-id=canvas-node], .vue-flow__node').length > 5")
        r.cut(lambda: tidy_n8n(page))
        r.say("The upload starts this n8n workflow. Gemini reads both PDFs in two calls at once: facts and claims, and financial tables.")
        r.wait(6.5)
        r.say("Each Gemini call retries three times; if it still fails, the engine tries the other models. A failed run can be resumed.")
        r.wait(6.5)
        r.say("A Python engine checks every quote and number against the PDF, runs 142 checks, scores the rule-based rows and writes the template.")
        r.wait(6.5)

        r.goto(f"{APP}/runs/{LIVE_RUN}")
        jump_to(page, ".wf-node", 260)
        r.say(f"In the web app, each run shows the same workflow live. {LIVE_TEXT} Hover a step to see what it did.")
        nodes = page.locator(".wf-node")
        for i in [0, 2, 4, 6, 8]:
            if nodes.count() > i:
                nodes.nth(i).hover()
                r.wait(2.4)
        page.mouse.move(5, 5)

        r.goto(f"{APP}/runs/{RUN}")
        r.say("AgriWave Ltd: draft score 81.7%, 'actively cultivate relationship'.")
        r.wait(5.5)
        r.say("94 of 94 quotes and 360 of 360 numbers were found on the page they cite. Judgement scores are drafts for the analyst.")
        r.wait(6.5)
        r.say("Flagged for review: 17 High findings, and the score falls to 59.9% if every judgement call is one point lower.")
        r.wait(6.5)

        r.cut(lambda: jump_to(page, ".area", 140))
        r.say("Audited figures beat the memo: capital efficiency is 21.8%, not the 32% claimed, and reported EBITDA leaves out other income.")
        r.wait(6.5)
        page.locator(".area").nth(2).click()
        r.say("Cash flow: it does not reconcile to cash in any year. The 2025 budget does not balance, and the funding ask differs between p.1 and p.3.")
        r.wait(7)

        for tab, text, hold in [
            ("matrix", "Risk matrix: rule-based rows are scored by code from AHL's thresholds. Judgement rows are drafts, capped when evidence is thin.", 7.5),
            ("fields", "Template fields: every value written to the TMS sheet, with the reason and the source page.", 6),
            ("dd", "Due diligence: questions for the management call, built from the failed checks.", 6),
            ("financials", "Financials as entered in the template: three audited years and the 2025 budget, hatched.", 6.5),
            ("sources", "Sources: each extracted fact with its page and quote, and whether the quote was found.", 6),
            ("record", "Run record: each step's timing, which Gemini model answered, the document hashes and the template check.", 6.5),
        ]:
            r.goto(f"{APP}/runs/{RUN}?tab={tab}")
            jump_to(page, "[role=tablist]", 20)
            r.say(text)
            if tab == "financials" and page.locator(".bar").count() > 6:
                page.locator(".bar").nth(6).hover()
            r.wait(hold)
            page.mouse.move(5, 5)

        r.goto(APP + "/system")
        r.say("System: whether the engine, n8n and Gemini are reachable, and which models are configured.")
        r.wait(5.5)

        r.goto(f"{APP}/runs/{RUN}")
        r.say("Output: AHL's own template, filled without breaking it, plus an Exceptions & Sources sheet. The analyst reviews and confirms.")
        r.wait(6.5)
        r._end_cue()
        end = r.now()
        video = page.video.path()
        ctx.close()
        b.close()

    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    # The recording starts a little after the clock does; line the two up before cutting.
    probe = subprocess.run([ff, "-i", str(video), "-f", "null", "-"], capture_output=True, text=True).stderr
    raw = max(float(h) * 3600 + float(m) * 60 + float(x) for h, m, x in re.findall(r"time=(\d+):(\d+):([\d.]+)", probe))
    shift = end - raw
    r.cuts = [(a - shift, b - shift) for a, b in r.cuts]
    r.cues = [(a - shift, b - shift, t) for a, b, t in r.cues]
    (OUT / "AHL_TMS_demo.srt").write_text(r.srt(), encoding="utf-8")
    print(f"clock {end:.1f}s, video {raw:.1f}s")
    drop = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in r.cuts) or "0"
    mp4 = OUT / "AHL_TMS_demo.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(video), "-an",
                    "-vf", f"fps={FPS},select='not({drop})',setpts=N/{FPS}/TB",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(mp4)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("written", mp4, f"about {r.out_time(raw):.0f}s")


if __name__ == "__main__":
    main()
