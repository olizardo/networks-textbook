#!/usr/bin/env python
"""Check ON-SLIDE node and label sizes against a rendered-pixel floor.

WHY RENDERED PX, NOT SOURCE SIZE
  A ggplot node `size` is an absolute physical unit: size 11 is a 32px
  circle in the 96dpi raster NO MATTER the fig-width. But Reveal scales the
  whole figure to a fixed DISPLAY width when it shows the slide, so the same
  32px source node lands at ~61px on a 3.3in figure and ~18px on an 11in one.
  What the audience actually sees is:

      on_slide_px = size * K * (display_px / (fig_width_in * 96))

  where K = 2.91 (measured: size 6->18px, 11->32, 15->44, 22->64 at 96dpi).

  The source-figure WIDTH that feeds this must be the DISPLAYED width from
  the rendered HTML, not the chunk's fig-width: wide chunks are often
  multi-panel strips, so fig-width understates each panel's true width. This
  tool reads the rendered HTML for the display width and the .qmd for the
  chunk's fig-width + node/label sizes, and matches them in order.

WHY IT MATCHES IN ORDER (AND ITS LIMIT)
  86% of node-bearing chunks render a figure in their own chunk, so a
  positional match (k-th figure <- k-th node-bearing chunk) is sound. The
  remaining ~14% assign to a saved object (`p <- ggraph(...)`) rendered
  later; those are reported as UNATTRIBUTED, never guessed.

Usage:
    python check_figure_display.py slides/subgroups.qmd   # needs slides/x.html
    python check_figure_display.py --all
    python check_figure_display.py slides/x.qmd --min-px 24 --dump out.json

Always exits 0 (warn-only, like check_figure_floors.py). This is a rendering
check; it does not fail builds.
"""
import argparse
import glob
import json
import os
import re
import sys

# Measured at 96dpi: rendered raster px per unit of ggplot node size.
PX_PER_SIZE = 2.91
# Default on-slide floor. A node smaller than this is hard to see at the back
# of a lecture room. 24px on-canvas ~= 18pt; a size-11 node at 5.5in displays
# near 40px, so 24px is a permissive floor that still catches the worst.
DEFAULT_MIN_PX = 24.0
# Labels are supplementary text and are deliberately set smaller than nodes;
# a 24px floor is right for a node circle you must see, harsh for a label.
# 16px is just under where the decks cluster (size 6 -> ~17px), so only
# genuinely tiny labels are flagged.
DEFAULT_MIN_LABEL_PX = 16.0
# Quarto's default reveal figure width when a chunk sets none, in inches.
# Measured 2026-12-04, not assumed: a bare figure renders a 1920x960 raster
# (2x retina => 960x480 css px) and displays at width=960, i.e. 1:1, so the
# authored width is 10in. (An earlier guess of 7in would have made every
# default-width figure look ~30% smaller than it renders.)
DEFAULT_FIG_WIDTH_IN = 10.0


def calls_with_args(text, fn):
    """Yield the full argument string of each `fn(...)` call, paren-balanced.

    A regex with `[^)]*` stops at the FIRST `)`, which breaks on the very
    common `geom_node_point(aes(color = x), size = 12)` (nested parens in
    aes()). This walks to the matching close paren so `size=` is found
    wherever it sits in the call."""
    out = []
    for m in re.finditer(rf"\b{fn}\s*\(", text):
        start = m.end() - 1
        depth = 0
        i = start
        while i < len(text):
            c = text[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        out.append(text[start:i + 1])
    return out


def size_in_calls(text, fn):
    """Sizes from `size = N` inside every fn(...) call in text."""
    vals = []
    for call in calls_with_args(text, fn):
        m = re.search(r"\bsize\s*=\s*([0-9]+(?:\.[0-9]+)?)\b", call)
        if m:
            vals.append(float(m.group(1)))
    return vals


def find_helper_signatures(text):
    """Map helper name -> {'node_size': float|None, 'lab': float|None} from
    its `name <- function(...)` signature. Same shape the source lint uses;
    duplicated here so this tool stays standalone (stdlib only).

    Also records 'body_node'/'body_label': the literal geom_node_point /
    geom_node_text sizes written INSIDE the helper body. Many helpers take no
    size argument at all (`function(keep, drop, hl)`) and hard-code the size,
    so the signature alone leaves them unresolved."""
    helpers = {}
    for m in re.finditer(r"(\w+)\s*<-\s*function\s*\(", text):
        name = m.group(1)
        start = m.end() - 1
        depth = 0
        i = start
        while i < len(text):
            c = text[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        sig = text[start:i + 1]
        # body: from the closing paren of the signature to the matching brace
        brace = text.find("{", i)
        body = ""
        if brace != -1:
            bdepth = 0
            j = brace
            while j < len(text):
                if text[j] == "{":
                    bdepth += 1
                elif text[j] == "}":
                    bdepth -= 1
                    if bdepth == 0:
                        break
                j += 1
            body = text[brace:j + 1]
        d = {}
        for key in ("node_size", "lab"):
            km = re.search(rf"\b{key}\s*=\s*([0-9]+(?:\.[0-9]+)?)\b", sig)
            if km:
                d[key] = float(km.group(1))
        bn = size_in_calls(body, "geom_node_point")
        bl = size_in_calls(body, "geom_node_text")
        if bn:
            d["body_node"] = bn[0]
        if bl:
            d["body_label"] = bl[0]
        helpers[name] = d
    return helpers


def resolve_sizes(body, helpers):
    """Node and label sizes a chunk actually renders.

    Prefers literal geom_node_point/size; falls back to resolving helper calls
    (a call uses the helper default unless it overrides node_size=/lab=).
    Returns (node_sizes, label_sizes, source) where source is 'literal' or a
    helper name, so the report can say how a figure was attributed."""
    node = size_in_calls(body, "geom_node_point")
    label = size_in_calls(body, "geom_node_text")
    if node or label:
        return node, label, "literal"

    used = None
    for name, d in helpers.items():
        if not d:
            continue
        m = re.search(rf"\b{name}\s*\(", body)
        if not m:
            continue
        # don't match the definition itself
        if re.search(rf"{name}\s*<-\s*function", body):
            continue
        # extract this call's arguments to catch overrides
        start = m.end() - 1
        depth = 0
        i = start
        while i < len(body):
            c = body[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        call = body[start:i + 1]
        no = re.search(r"\bnode_size\s*=\s*([0-9.]+)", call)
        lo = re.search(r"\blab\s*=\s*([0-9.]+)", call)
        if "node_size" in d:
            node.append(float(no.group(1)) if no else d["node_size"])
        elif no:
            node.append(float(no.group(1)))
        elif "body_node" in d:
            node.append(d["body_node"])
        if "lab" in d:
            label.append(float(lo.group(1)) if lo else d["lab"])
        elif lo:
            label.append(float(lo.group(1)))
        elif "body_label" in d:
            label.append(d["body_label"])
        used = used or name
    return node, label, used


def numbered_chunks(qmd_text):
    """Map chunk ordinal -> chunk body, keyed the way Quarto names figures.

    Quarto names an UNNAMED chunk's figure `unnamed-chunk-N-1.png`, where N
    counts only unnamed ```{r chunks in document order. A labeled chunk
    (````{r setup}````) is skipped entirely — it gets no `unnamed-chunk-N`
    number and, if it draws something, a named file instead. Counting every
    chunk (including labeled ones) shifts the whole mapping by one and
    attributes a figure to the wrong chunk's fig-width, which is exactly the
    bug this keying is meant to avoid."""
    out = {}
    n = 0
    for m in re.finditer(r"^```\{r([^\n]*)\n(.*?)^```", qmd_text, re.S | re.M):
        header = m.group(1)
        # a label is an identifier as the first header token (`setup`,
        # `plot-x`); bare options start with `}` or a comma/space
        label = re.match(r"\s*([A-Za-z0-9_.-]+)\s*[,}]", header)
        is_labeled = bool(label) and not header.strip().startswith(",")
        if is_labeled:
            out[("labeled", label.group(1))] = {
                "header": header, "body": m.group(2),
                "line": qmd_text.count("\n", 0, m.start()) + 1}
            continue
        n += 1
        out[n] = {"header": header, "body": m.group(2),
                  "line": qmd_text.count("\n", 0, m.start()) + 1}
    return out


def rendered_figures(html_text):
    """List of (chunk_ordinal, display_width_px, src) for reveal figures.
    chunk_ordinal is None for labeled figures we can't key."""
    out = []
    for m in re.finditer(r"<img[^>]*?figure-revealjs/([^\"']*?)-1\.png[^>]*?>",
                         html_text):
        tag = m.group(0)
        name = m.group(1)
        w = re.search(r'\bwidth="(\d+)"', tag)
        nm = re.match(r"unnamed-chunk-(\d+)$", name)
        out.append({"chunk": int(nm.group(1)) if nm else None,
                    "width": int(w.group(1)) if w else None,
                    "src": name})
    return out


def check_deck(qmd, min_px, min_label_px):
    html = qmd[:-4] + ".html"
    if not os.path.exists(html):
        print(f"{os.path.basename(qmd)}: [SKIP] no rendered HTML "
              f"(quarto render {qmd})", flush=True)
        return None
    text = open(qmd, encoding="utf-8").read()
    chunks = numbered_chunks(text)
    helpers = find_helper_signatures(text)
    figs = rendered_figures(open(html, encoding="utf-8").read())

    findings = []
    unattributed = 0
    via_helper = 0
    for fig in figs:
        c = chunks.get(fig["chunk"]) if fig["chunk"] else None
        if c is None:
            if fig["chunk"] is None:
                unattributed += 1
            continue
        disp = fig["width"]
        # Both directive spellings appear: `fig-width:` (Quarto YAML) and
        # `fig.width:` (legacy knitr header). valenced/balance use ONLY the
        # dot form, so matching one spelling silently excluded whole decks.
        wm = (re.search(r"fig[-.]width:\s*([0-9.]+)", c["header"]) or
              re.search(r"#\|\s*fig[-.]width:\s*([0-9.]+)", c["body"]))
        # A chunk with no explicit width uses Quarto's reveal default (7in).
        # Using the default here is what the render actually did, so it is a
        # faithful fallback, not a guess.
        fw = float(wm.group(1)) if wm else DEFAULT_FIG_WIDTH_IN
        if not disp:
            unattributed += 1
            continue
        node_sizes, label_sizes, source = resolve_sizes(c["body"], helpers)
        if not node_sizes and not label_sizes:
            unattributed += 1
            continue
        if source and source != "literal":
            via_helper += 1
        factor = PX_PER_SIZE * (disp / (fw * 96.0))
        for s in node_sizes:
            px = s * factor
            if px < min_px:
                findings.append(("node", s, round(px, 1), c["line"], disp, fw))
        for s in label_sizes:
            px = s * factor
            if px < min_label_px:
                findings.append(("label", s, round(px, 1), c["line"], disp, fw))

    return {"deck": os.path.basename(qmd), "findings": findings,
            "unattributed": unattributed, "via_helper": via_helper, "figures": len(figs)}


def main():
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decks", nargs="*", help="slide .qmd files (with rendered .html)")
    ap.add_argument("--all", action="store_true", help="every slides/*.qmd")
    ap.add_argument("--min-px", type=float, default=DEFAULT_MIN_PX,
                    help=f"on-slide node floor in px (default {DEFAULT_MIN_PX:g})")
    ap.add_argument("--min-label-px", type=float, default=DEFAULT_MIN_LABEL_PX,
                    help="on-slide label floor in px "
                         f"(default {DEFAULT_MIN_LABEL_PX:g})")
    ap.add_argument("--dump", metavar="PATH", help="write findings as JSON")
    args = ap.parse_args()

    files = args.decks or sorted(glob.glob(os.path.join("slides", "*.qmd")))
    if args.all:
        files = sorted(glob.glob(os.path.join("slides", "*.qmd")))

    results = []
    total = 0
    for f in files:
        if not os.path.exists(f):
            print(f"{f}: [SKIP] not found", flush=True)
            continue
        r = check_deck(f, args.min_px, args.min_label_px)
        if r is None:
            continue
        results.append(r)
        n = len(r["findings"])
        total += n
        print(f"\n{r['deck']}: {n} below floor "
              f"(node {args.min_px:g}px / label {args.min_label_px:g}px), "
              f"{r['unattributed']} unattributed, {r['via_helper']} via helper, "
              f"of {r['figures']} figure(s)",
              flush=True)
        for kind, size, px, ln, disp, fw in r["findings"]:
            print(f"    [{kind:5s}] size {size:g} -> {px:5.1f}px on slide "
                  f"(line {ln}, fig {fw:g}in shown at {disp}px)", flush=True)

    if args.dump:
        with open(args.dump, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2)

    print(f"\nTOTAL below floor (node {args.min_px:g}px / "
          f"label {args.min_label_px:g}px) on-slide: {total} across "
          f"{len(results)} deck(s).", flush=True)
    print("NOTE: warn-only. Computes on-slide px = size * 2.91 * "
          "(display_px / (fig_width_in*96)); matched in figure order, so "
          "object-rendered figures are reported unattributed, not guessed.",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
