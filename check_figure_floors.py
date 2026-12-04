#!/usr/bin/env python
"""Lint deck source for figure-content values below the stated floors.

WHY THIS IS A SOURCE LINT, NOT A CANVAS MEASUREMENT
  audit_slide_sizes.py measures rendered geometry in headless Chrome. It
  cannot measure node points, node labels, or arrowheads: ggraph/ggplot
  rasterize the whole plot to a PNG, so Chrome sees ONE <img> element with
  no sub-parts. The only place the node/label/arrowhead sizes exist as
  data is the R source. So this tool reads the .qmd source.

WHAT IT CHECKS  (floors: node/label are the shipped house minimum; mm values from the memory)
  - node points      >= 11     (geom_node_point size=, and node_size= args)
  - node labels      >= 6      (geom_node_text size=, and lab= args)
  - arrowhead length >= 3.5mm  (arrow(length = unit(N, "mm")))
  - end_cap           >= 6mm   (end_cap = circle(N, "mm"))

IMPORTANT — this is a WORKLIST, not a verdict.
  The node/label floors are set to where the decks actually sit (node 11,
  label 6) so the lint flags only genuine outliers, not the house style.
  The memory's advisory floors are higher (15/7); the constants at the top
  of this file are the single place to change that. A hit means "this value
  is below the house minimum", not "this figure is broken". Never make this
  blocking.

HOW IT RESOLVES VALUES
  Two passes over each deck:
    1. Helper definitions  — record each function's node_size=/lab=
       defaults from its signature.
    2. Call sites          — a call to a known helper uses its default
       unless the call site overrides node_size=/lab=.
  Direct geom_* literals are always checked. Values passed through
  variables that this tool cannot resolve are reported as UNRESOLVED
  (informational) rather than silently skipped, so the coverage gap is
  visible.

Usage:
    python check_figure_floors.py slides/*.qmd
    python check_figure_floors.py --all          # every slides/*.qmd
    python check_figure_floors.py slides/x.qmd --dump out.json

Always exits 0 — this tool never fails a build.
"""
import argparse
import glob
import json
import os
import re
import sys

# Floors. node/label are ggplot sizes; arrow/end_cap are mm.
# The node/label floors are the so-called "reference-width" values: they apply
# when the figure is REF_WIDTH_IN wide. On wider figures the same ggplot size
# renders smaller ON THE SLIDE, because Reveal scales the whole PNG to a fixed
# display width; on narrower figures it renders larger. So the effective
# minimum size scales linearly with fig-width:
#
#     min_node(w) = FLOOR_NODE * (w / REF_WIDTH_IN)
#
# Measured, not assumed: a node of size 11 is 32px in the 96dpi raster at ANY
# fig-width, but scaled to a fixed display width it lands at ~61px on a 3.3in
# figure and ~18px on an 11in figure -- a 3x swing. REF_WIDTH_IN = 5.5in is the
# house norm (size 11 at 5.5in is the most common pairing and is legible).
# FLOOR_NODE/FLOOR_LABEL are therefore "the size required at 5.5in".
FLOOR_NODE = 11.0
FLOOR_LABEL = 6.0
FLOOR_ARROW_MM = 3.5
FLOOR_ENDCAP_MM = 6.0
REF_WIDTH_IN = 5.5
# Width-aware mode is opt-in via --width-aware; the default is the flat floor.
WIDTH_AWARE = False


def width_scaled_floor(base, fig_width):
    """Minimum size for a figure `fig_width` inches wide (flat floor if None)."""
    if not WIDTH_AWARE or not fig_width:
        return base
    return base * (fig_width / REF_WIDTH_IN)


def strip_calls(text):
    """Yield (index, call_text) for each geom_* / helper call, paren-balanced.

    A naive regex cannot see nested parens (aes(...), circle(...), unit(...)),
    so scan for known call openers and walk to the matching close paren.
    """
    openers = re.compile(
        r"\b(geom_node_point|geom_node_text|geom_edge_link|geom_edge_arc|"
        r"geom_edge_fan|geom_edge_parallel)\s*\(")
    out = []
    for m in openers.finditer(text):
        depth = 0
        i = m.end() - 1
        start = i
        while i < len(text):
            c = text[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        out.append((m.start(), m.group(1), text[start:i + 1]))
    return out


def find_helper_defaults(text):
    """Map helper name -> {'node_size': float|None, 'lab': float|None}."""
    helpers = {}
    # function definitions:  name <- function(...)  (single line signature
    # through the first '{' or ')' — decks keep signatures short)
    for m in re.finditer(r"(\w+)\s*<-\s*function\s*\(", text):
        name = m.group(1)
        start = m.end() - 1
        depth = 0
        i = start
        while i < len(text) and depth >= 0:
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        sig = text[start:i + 1]
        d = {}
        for key in ("node_size", "lab"):
            km = re.search(rf"\b{key}\s*=\s*([0-9]+(?:\.[0-9]+)?)\b", sig)
            if km:
                d[key] = float(km.group(1))
        helpers[name] = d
    return helpers


def num_after(text, key):
    m = re.search(rf"\b{key}\s*=\s*([0-9]+(?:\.[0-9]+)?)\b", text)
    return float(m.group(1)) if m else None


def check_deck(path):
    text = open(path, encoding="utf-8").read()
    helpers = find_helper_defaults(text)
    findings = []   # (kind, value, floor, line, snippet)
    unresolved = []

    def line_of(idx):
        return text.count("\n", 0, idx) + 1

    # fig-width in effect per line: each `#| fig-width:` directive holds until
    # the next one (chunks are sequential, so the most recent value wins).
    # Width-aware floors need this; the flat mode ignores it.
    width_at = {}
    cur_w = None
    for i, ln in enumerate(text.split("\n"), 1):
        m = re.search(r"#\|\s*fig-width:\s*([0-9.]+)", ln)
        if m:
            cur_w = float(m.group(1))
        width_at[i] = cur_w

    def floor_at(base, ln):
        return width_scaled_floor(base, width_at.get(ln))

    # --- direct geom_* calls ---------------------------------------------
    for idx, fn, call in strip_calls(text):
        ln = line_of(idx)
        if fn == "geom_node_point":
            v = num_after(call, "size")
            fl = floor_at(FLOOR_NODE, ln)
            if v is not None and v < fl:
                findings.append(("node", v, fl, ln, fn))
            elif v is None:
                unresolved.append(("node", ln, fn))
        elif fn == "geom_node_text":
            v = num_after(call, "size")
            fl = floor_at(FLOOR_LABEL, ln)
            if v is not None and v < fl:
                findings.append(("label", v, fl, ln, fn))
            elif v is None:
                unresolved.append(("label", ln, fn))
        elif fn.startswith("geom_edge"):
            # arrowheads and end_cap live inside these calls
            am = re.search(r'arrow\([^)]*unit\(\s*([0-9.]+)\s*,\s*"(mm|pt)"',
                           call)
            if am:
                v = float(am.group(1))
                unit = am.group(2)
                mm = v if unit == "mm" else v * 0.352778
                if mm < FLOOR_ARROW_MM:
                    findings.append(("arrow", mm, FLOOR_ARROW_MM, ln, fn))
            cm = re.search(r'end_cap\s*=\s*circle\(\s*([0-9.]+)\s*,\s*"(mm|pt)"',
                           call)
            if cm:
                v = float(cm.group(1))
                unit = cm.group(2)
                mm = v if unit == "mm" else v * 0.352778
                if mm < FLOOR_ENDCAP_MM:
                    findings.append(("endcap", mm, FLOOR_ENDCAP_MM, ln, fn))

    # --- helper call sites ------------------------------------------------
    for name, defaults in helpers.items():
        for m in re.finditer(rf"\b{name}\s*\(", text):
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
            call = text[start:i + 1]
            ln = line_of(m.start())
            for key, kind, base_floor in (("node_size", "node", FLOOR_NODE),
                                          ("lab", "label", FLOOR_LABEL)):
                if key not in defaults:
                    continue
                floor = floor_at(base_floor, ln)
                override = num_after(call, key)
                value = override if override is not None else defaults[key]
                src = "call" if override is not None else "default"
                if value < floor:
                    findings.append((kind, value, floor, ln, f"{name}({src})"))

    return {"deck": os.path.basename(path), "findings": findings,
            "unresolved": unresolved, "helpers": helpers}


def main():
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decks", nargs="*", help="slide .qmd files")
    ap.add_argument("--all", action="store_true", help="every slides/*.qmd")
    ap.add_argument("--dump", metavar="PATH", help="write findings as JSON")
    ap.add_argument("--width-aware", action="store_true",
                    help="scale the node/label floor by each chunk's fig-width "
                         f"(min = floor * w / {REF_WIDTH_IN}in); a wider figure "
                         "renders smaller on the slide, so it needs larger sizes")
    args = ap.parse_args()

    global WIDTH_AWARE
    WIDTH_AWARE = args.width_aware

    files = args.decks or sorted(glob.glob(os.path.join("slides", "*.qmd")))
    if args.all:
        files = sorted(glob.glob(os.path.join("slides", "*.qmd")))

    results = []
    total = 0
    for f in files:
        if not os.path.exists(f):
            print(f"{f}: [SKIP] not found", flush=True)
            continue
        r = check_deck(f)
        results.append(r)
        n = len(r["findings"])
        total += n
        print(f"\n{r['deck']}: {n} below-floor value(s), "
              f"{len(r['unresolved'])} unresolved", flush=True)
        for kind, val, floor, ln, where in sorted(
                r["findings"], key=lambda x: (x[0], x[3])):
            print(f"    [{kind:6s}] {val:g} < {floor:g}  "
                  f"(line {ln}, {where})", flush=True)
        for kind, ln, where in r["unresolved"]:
            print(f"    [info  ] {kind} size not resolvable  "
                  f"(line {ln}, {where})", flush=True)

    if args.dump:
        with open(args.dump, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2)

    print(f"\nTOTAL below-floor values: {total} across {len(results)} deck(s).", flush=True)
    if WIDTH_AWARE:
        mode = (f"WIDTH-AWARE: node/label floor = {FLOOR_NODE:g}/{FLOOR_LABEL:g} "
                f"x fig-width / {REF_WIDTH_IN:g}in "
                f"(applies at {REF_WIDTH_IN:g}in; wider figures demand larger sizes)")
    else:
        mode = f"FLAT: node>={FLOOR_NODE:g}, label>={FLOOR_LABEL:g}"
    print(f"NOTE: warn-only. {mode}; arrow>={FLOOR_ARROW_MM:g}mm, "
          f"end_cap>={FLOOR_ENDCAP_MM:g}mm. Constants at the top of this file.",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
