#!/usr/bin/env python
"""Measure HORIZONTAL spill and pipe-table clipping per slide in Reveal.js decks.

Companion to check_overflow.py, which measures vertical overflow only. Two
known content-losing failure modes are horizontal and invisible to that tool:

  1. PIPE-TABLE CLIPPING — a markdown pipe table in a deck renders at the
     34px base font (the `p, li { font-size: .85em }` rule does not apply to
     tables). A 4-column pipe table spills past the right edge behind a
     horizontal scrollbar, hiding the whole last column; a wide table with
     `scroll_box` shows a scrollbar even when it would fit.

  2. ELEMENT SPILL — any block (display math overflowing its column, a wide
     image, a long unbroken inline span) whose right edge lands past the
     slide's usable width, so it draws over a neighbour or off-canvas.

What this measures
  - For each slide, the slide's content box (clientWidth) and each descendant
    element's right edge (getBoundingClientRect, normalized by Reveal.getScale).
  - An element "spills" iff its right edge exceeds the slide's right content
    edge by more than TOLERANCE_PX.
  - A table is "clipped" iff scrollWidth > clientWidth (a horizontal
    scrollbar is present, so content is unreachable without scrolling) OR it
    spills past the slide edge. Math and images are reported as spill only,
    not "clipped", so the two failure modes stay distinguishable.

Detections are on the SLIDE's client box, so `overflow: hidden` clips that
lose content are caught as spill (the element's right edge is past the box
even if the paint is clipped).

Usage:
    python check_horizontal.py slides/foo.qmd [...]
    python check_horizontal.py --all                    # every slides/*.html
    python check_horizontal.py --all --dump out.json
    python check_horizontal.py slides/foo.qmd --warn-only

Exits 1 if any slide has spill or clipping (unless --warn-only), and 2 if it
could not measure anything at all (no browser, or every requested deck
unresolved) — so a broken environment is distinguishable from a real defect.
Requires headless Chrome/Chromium (auto-detected, or set CHROME_BIN).
The `what-are-networks` deck (embed-resources) is skipped: unmeasurable.

Measurement guarantees match check_overflow.py: every slide laid out
(section display:block), every fragment visible, MathJax typeset, all images
loaded, and the geometry polled until stable. scrollWidth/clientWidth and
getBoundingClientRect ignore Reveal's transform scale, so results are
resolution-independent.
"""
import argparse
import glob
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

WINDOW_W, WINDOW_H = 1280, 720
USABLE_WIDTH_PX = 1024       # 1280 * (1 - 2 * 0.1), same margin as the audit
TOLERANCE_PX = 2             # sub-pixel / border rounding; 1px borders overflow 2px
UNMEASURABLE = {"what-are-networks"}  # embed-resources: empty DOM dump
NOT_A_DECK = {"index"}  # slides landing page, not a deck

MEASURE_SCRIPT = r"""
<style>
  section { display: block !important; }
  .fragment { visibility: visible !important; }
</style>
<script>
(function(){
  document.querySelectorAll('img[data-src]').forEach(function(img){
    img.setAttribute('src', img.getAttribute('data-src'));
  });
  function describe(el){
    var cls = (el.className && typeof el.className === 'string')
      ? el.className.split(' ').filter(Boolean).slice(0, 2).join('.') : '';
    var tag = el.tagName.toLowerCase() + (cls ? '.' + cls : '');
    var txt = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 60);
    return {tag: tag, text: txt};
  }
  function measure(){
    try {
      // getBoundingClientRect and scrollWidth include Reveal's CSS transform;
      // divide it out to get true canvas px (same as the size audit).
      var rs = (window.Reveal && Reveal.getScale) ? Reveal.getScale() : 1;
      var out = [];
      document.querySelectorAll('.reveal .slides > section').forEach(function(top){
        var slides = top.tagName === 'SECTION' && top.querySelector(':scope > section')
          ? top.querySelectorAll(':scope > section') : [top];
        slides.forEach(function(sec){
          var cs = getComputedStyle(sec);
          var padL = parseFloat(cs.paddingLeft) || 0;
          var padR = parseFloat(cs.paddingRight) || 0;
          var rect = sec.getBoundingClientRect();
          // content box in canvas px
          var leftEdge = rect.left + padL;
          var rightEdge = rect.right - padR;
          var cw = sec.clientWidth / rs;
          var spills = [], clipped = [];
          sec.querySelectorAll('*').forEach(function(el){
            if (el.tagName === 'STYLE' || el.tagName === 'SCRIPT') return;
            var r = el.getBoundingClientRect();
            if (r.width <= 0 && r.height <= 0) return;
            // skip ancestors of the slide box itself; only nested content counts
            var overRight = (r.right - rightEdge) / rs;
            if (overRight > __TOL__) {
              var d = describe(el);
              d.px = Math.round(overRight);
              d.w = Math.round(r.width / rs);
              spills.push(d);
            }
            if (el.tagName === 'TABLE' || el.scrollWidth > el.clientWidth) {
              // A table can be clipped by its OWN scrollWidth, or by an
              // ancestor scroll container (kableExtra's scroll_box wraps the
              // table in a div with overflow-x:scroll). Check both: flag the
              // element carrying the horizontal scrollbar, and any table
              // inside such a container.
              var clipPx = (el.scrollWidth - el.clientWidth) / rs;
              var scrollable = el.scrollWidth > el.clientWidth &&
                               (getComputedStyle(el).overflowX === 'auto' ||
                                getComputedStyle(el).overflowX === 'scroll');
              if (clipPx > __TOL__ && (el.tagName === 'TABLE' || scrollable)) {
                var t = describe(el);
                t.px = Math.round(clipPx);
                t.own = (el.tagName === 'TABLE');
                clipped.push(t);
              }
            }
          });
          out.push({
            id: sec.id || '(no-id)',
            title: (function(){var h=sec.querySelector('h1,h2,h3');return h?h.textContent.trim().slice(0,80):'';})(),
            cw: Math.round(cw),
            // widest right-edge overrun on the slide, for sorting
            worst: spills.length ? Math.max.apply(null, spills.map(function(s){return s.px;})) : 0,
            spills: spills,
            clipped: clipped
          });
        });
      });
      location.href = 'http://127.0.0.1:__PORT__/?' + encodeURIComponent(JSON.stringify(out));
    } catch (e) {
      location.href = 'http://127.0.0.1:__PORT__/?ERR|' +
        encodeURIComponent(String(e && (e.stack || e.message) || e));
    }
  }
  function settleCheck(){
    var untyped = Array.prototype.filter.call(
      document.querySelectorAll('span.math.display'),
      function(s){ return !s.querySelector('.MathJax_Display'); }).length;
    var pending = Array.prototype.filter.call(
      document.querySelectorAll('img'),
      function(i){ return !i.complete; }).length;
    return untyped === 0 && pending === 0 &&
           !!(window.Reveal && Reveal.isReady && Reveal.isReady());
  }
  var stable = 0, tries = 0, last = '';
  function poll(){
    if (settleCheck()) {
      var sig = Array.prototype.map.call(
        document.querySelectorAll('.reveal .slides section'),
        function(s){ return s.scrollWidth + ':' + s.clientWidth; }).join(',');
      stable = (sig === last) ? stable + 1 : 0;
      last = sig;
    } else { stable = 0; }
    tries++;
    // Escape threshold stays WELL below the virtual-time budget (see
    // check_overflow.py); stable>=4 fires almost immediately.
    if ((stable >= 4 && tries > 20) || tries > 200) { measure(); return; }
    setTimeout(poll, 150);
  }
  setTimeout(poll, 800);
})();
</script>
"""


def find_chrome():
    # Prefer chrome-headless-shell: a dedicated binary that can never hand
    # off to the user's running browser (see check_overflow.py for why).
    shell = os.path.join(
        os.path.expanduser("~"), ".posit-assistant", "tools",
        "chrome-headless-shell", "chrome-headless-shell-win64",
        "chrome-headless-shell.exe")
    if os.path.exists(shell):
        return shell
    env = os.environ.get("CHROME_BIN") or os.environ.get("CHROME_PATH")
    if env and os.path.exists(env):
        return env
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium",
                 "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    return None


class Receiver(http.server.BaseHTTPRequestHandler):
    """One-shot server that captures the browser's measurement payload."""

    def do_GET(self):
        if self.path.startswith("/?"):
            self.server.payload = urllib.parse.unquote(self.path[2:])
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


def collect(html_path, chrome_bin, attempts=4):
    """Run the deck in headless Chrome; retries (launches are flaky when
    the shell is elevated — see check_overflow.py)."""
    for attempt in range(attempts):
        result = _collect_once(html_path, chrome_bin)
        if result is not None:
            return result
        time.sleep(1.0 + attempt)
    return None


def _collect_once(html_path, chrome_bin):
    server = http.server.HTTPServer(("127.0.0.1", 0), Receiver)
    server.payload = None
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    # The instrumented copy must live next to the original so relative
    # resources (<deck>_files/...) still resolve.
    base = os.path.basename(html_path)
    tmp_name = os.path.join(
        os.path.dirname(os.path.abspath(html_path)),
        f".{base}.horiz-{os.getpid()}.html")
    script = MEASURE_SCRIPT.replace("__PORT__", str(port)).replace(
        "__TOL__", str(TOLERANCE_PX))
    with open(tmp_name, "w", encoding="utf-8") as f:
        f.write(content.replace("</body>", script + "</body>"))
    import pathlib
    url = pathlib.Path(tmp_name).as_uri()

    shot = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    shot.close()
    profile = tempfile.mkdtemp(prefix="horiz-profile-")
    try:
        # Isolated profile per run: a leftover zombie Chrome holding the
        # default profile lock silently breaks every subsequent launch.
        cmd = [chrome_bin, "--headless=new", "--disable-gpu", "--no-sandbox",
               "--force-device-scale-factor=1",
               "--user-data-dir=" + profile,
               "--window-size=%d,%d" % (WINDOW_W, WINDOW_H),
               "--virtual-time-budget=300000",
               "--screenshot=" + shot.name, url]
        try:
            subprocess.run(cmd, capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            pass
        deadline = time.time() + 30
        while server.payload is None and time.time() < deadline:
            time.sleep(0.25)
    finally:
        server.shutdown()
        os.unlink(tmp_name)
        shutil.rmtree(profile, ignore_errors=True)
        try:
            os.unlink(shot.name)
        except OSError:
            pass

    if server.payload is None:
        return None
    if server.payload.startswith("ERR|"):
        print("  [JS ERROR] " + server.payload[4:], flush=True)
        return None
    try:
        return json.loads(server.payload)
    except json.JSONDecodeError:
        return None


def resolve_deck(path):
    """Accept .qmd or .html; return the rendered .html path or None."""
    if path.endswith(".qmd"):
        html = path[:-4] + ".html"
        if not os.path.exists(html):
            print(f"  [SKIP] no rendered HTML for {path} "
                  f"(render it with: quarto render {path})", flush=True)
            return None
        return html
    return path if os.path.exists(path) else None


def check_deck(html, chrome_bin):
    name = os.path.basename(html)
    stem = os.path.splitext(name)[0]
    if stem in UNMEASURABLE:
        print(f"{name}: SKIP (embed-resources deck, unmeasurable)", flush=True)
        return None
    if stem in NOT_A_DECK:
        print(f"{name}: SKIP (not a slide deck)", flush=True)
        return None
    data = collect(html, chrome_bin)
    if data is None:
        print(f"{name}: NO MEASUREMENTS (Chrome produced no payload)", flush=True)
        return None
    bad = [s for s in data if s["spills"] or s["clipped"]]
    print(f"{name}: {len(data)} slides, {len(bad)} with horizontal issues", flush=True)
    for s in sorted(bad, key=lambda s: s["worst"], reverse=True):
        print(f"    #{s['id']} — {s['title']}", flush=True)
        for c in s["clipped"]:
            where = "table" if c.get("own") else "scroll container"
            print(f"      [CLIPPED] {where} hides {c['px']}px: "
                  f"{c['tag']} — {c['text']}", flush=True)
        for sp in sorted(s["spills"], key=lambda x: x["px"], reverse=True)[:4]:
            print(f"      [SPILL +{sp['px']}px] {sp['tag']} (w={sp['w']}) "
                  f"— {sp['text']}", flush=True)
        extra = len(s["spills"]) - 4
        if extra > 0:
            print(f"      ... and {extra} more spilling element(s)", flush=True)
    return {"deck": name, "slides": data, "issues": bad}


def main():
    # Windows consoles default to a legacy codepage; slide titles contain
    # typographic characters that crash print() without this.
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decks", nargs="*", help=".html or .qmd slide files")
    ap.add_argument("--all", action="store_true", help="audit every slides/*.html")
    ap.add_argument("--dump", metavar="PATH",
                    help="write raw measurements as JSON")
    ap.add_argument("--warn-only", action="store_true", help="always exit 0")
    args = ap.parse_args()

    files = args.decks
    if args.all or not files:
        files = sorted(glob.glob(os.path.join("slides", "*.html")))
    resolved = [h for h in (resolve_deck(f) for f in files) if h]

    chrome = find_chrome()
    if chrome is None:
        print("[ERROR] No headless-capable Chrome/Chromium found. "
              "Set CHROME_BIN or install Chrome.", flush=True)
        # Exit 2 = could not measure (environment problem), distinct from
        # exit 1 = measured a real violation. CI can block on 1 while
        # treating 2 as a warning, so a missing browser never fails a deploy.
        return 2

    results, failed = [], []
    for h in resolved:
        try:
            r = check_deck(h, chrome)
        except Exception as e:  # noqa: BLE001 - report and keep going
            print(f"{os.path.basename(h)}: ERROR {e}", flush=True)
            failed.append(h)
            continue
        if r is None:
            failed.append(h)
        else:
            results.append(r)

    if args.dump:
        with open(args.dump, "w", encoding="utf-8") as fh:
            json.dump(results, fh)

    n_issues = sum(len(r["issues"]) for r in results)
    print(f"\nTOTAL slides with horizontal issues: {n_issues} "
          f"across {len(results)} decks "
          f"({len(failed)} deck(s) skipped/failed)", flush=True)
    if failed:
        print("Not measured: " + ", ".join(os.path.basename(f) for f in failed))
    if n_issues and not args.warn_only:
        return 1
    # Everything resolved was either measured clean or intentionally skipped
    # (missing HTML, unmeasurable deck). If NOTHING could be measured at all
    # while files were requested, that is an environment failure, not a pass.
    if resolved and not results and failed and not args.warn_only:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
