# Social Networks Textbook Agent Memory

This file holds durable rules and workflows only. Dated history (QA session narratives, deck fix histories, resolved open items, incident details) lives in `INCIDENT_LOG.md`. Read it on demand only.

## Project Overview
This repository contains the source code for an introductory textbook on social network analysis titled **"Social Networks: An Introduction"** by Omar Lizardo and Isaac Jilbert. It is structured and built as a Quarto book.

## Tech Stack
- **Framework:** Quarto (Book project type)
- **Language:** R
- **Environment Management:** `renv` (R environment)
- **Build Output:** The public book site renders to `_sites/`
- **CI/CD:** GitHub Actions (`.github/workflows/publish.yml`) on `ubuntu-latest` deploying to GitHub Pages

## Project Structure
- `*.qmd`: Quarto markdown files containing the lessons, named `NN-<topic>-<slug>.qmd` where `NN` is the book order and `<topic>` is one of `theory`, `graphs`, `matrix`, `sna` (see the Chapter Inventory below).
- `_quarto.yml`: Quarto configuration, detailing the book structure and chapters. Only chapters listed in `book: chapters:` are built into the textbook.
- `networks.bib`: Bibliography file containing references/citations for the textbook.
- `renv.lock` / `renv/`: R environment lockfile and project library.
- `slides/`: Reveal.js slide decks for course lectures. Rendered into `_sites/slides/` during publishing.
- `homeworks/`: legacy fallback copies of homework sources. Primary sources live in `../SOCIOL 111/homeworks/`. Homeworks and answer keys are excluded from public publishing.
- `scraps/`: Drafts, retired chapters, and working fragments excluded from the book build.

## Chapter Inventory
Chapter order lives in `_quarto.yml` (`book: chapters:`); titles come from each file's first `#` heading or YAML `title:`. Do not maintain a separate table here.

## Slide Deck Inventory
Slide decks in `slides/` are standalone Reveal.js decks (not ordered by `_quarto.yml`), each roughly paired with one or more chapters above.

| File | Title |
|---|---|
| `slides/what-are-networks.qmd` | What are Networks? |
| `slides/ties-motifs.qmd` | Ties, Dyads, and Triads |
| `slides/graph-theory.qmd` | Graph Theory |
| `slides/graph-metrics-undirected.qmd` | Undirected Graph Metrics |
| `slides/graph-metrics-directed.qmd` | Directed Graph Metrics |
| `slides/graph-paths-walks.qmd` | Graph Theory: Paths, Walks & Directed Connections |
| `slides/graph-cutsets-directed.qmd` | Graph Theory: Cutsets, Bridges & Directed Connectivity |
| `slides/graph-trees.qmd` | Graph Theory: Trees, Forests & Efficiency |
| `slides/matrix-intro.qmd` | Networks, Graphs, and Matrices |
| `slides/matrix-operations.qmd` | Matrix Algebra in Social Networks: Part I (Basic Operations, Transpose, Dyad Census) |
| `slides/matrix-multiplication.qmd` | Matrix Algebra in Social Networks: Part II (Multiplication, Conformability, Applications) |
| `slides/matrix-advanced.qmd` | Advanced Network Matrices |
| `slides/ego-metrics.qmd` | Measuring Ego Networks |
| `slides/ego-homogeneity.qmd` | Theories of Ego Network Homogeneity and Diversity |
| `slides/ego-collect.qmd` | Collecting Ego-Network Data |
| `slides/cognitive-social-structures.qmd` | Cognitive Social Structures |
| `slides/affiliation-networks.qmd` | Affiliation Networks |
| `slides/centrality.qmd` | Centrality in Networks |
| `slides/subgroups.qmd` | Graph Theory: Sub-Groups & Cliques |
| `slides/positional-equivalence.qmd` | Graph Theory: Equivalence & Similarity (includes the blockmodeling/CONCOR material as an "Optional Extra" section; the standalone `blockmodeling.qmd` deck was retired to `scraps/` on 2026-12-03) |
| `slides/dunbar-theory.qmd` | Dunbar's Theory of Social Circles |
| `slides/strength-weak-ties.qmd` | The Strength of Weak Ties |
| `slides/structural-holes.qmd` | Burt's Theory of Structural Holes |
| `slides/chains-of-affection.qmd` | Chains of Affection |
| `slides/balance-signed-graphs.qmd` | Balance Theory and Signed Graphs |
| `slides/valenced-interactions.qmd` | Theories of Valenced Interactions (Karma, Status, Solidarity, and Dominance in Sentiment Networks) |
| `slides/small-world.qmd` | The Small World Phenomenon |
| `slides/diffusion-of-innovations.qmd` | Diffusion of Innovations (draft; not yet pushed) |

## Core Workflows

### 1. Rendering the Textbook
- `quarto render`; only chapters under `book: chapters:` render, to `_sites/`.
- **Slide preview (added 2026-11-12):** `slides/_quarto.yml` is a minimal nested project (`project: type: website`) so `quarto preview slides/<deck>.qmd` works. Without it, preview inside the book project fails with "No output created by quarto render" (decks are project resources, not chapters; `preview` has no `--no-project` flag). Keep the file. Verified side effects: plain `quarto render slides/<deck>.qmd` (used by CI) still works, and the parent book render does NOT render the slides subproject — its log only shows chapter files (stray "slides/.quarto/... not found" WARN lines are harmless temp-file leftovers from canceled preview sessions; `slides/.quarto/` is disposable).

### 2. Homework and Canvas Work
Homework authoring, Canvas sync, quizzes, and course glue are owned by `../SOCIOL 111/AGENTS.md`. Rule for this repo: homeworks and answer keys never reach `_sites/` or the public site.

### 3. CI/CD (`.github/workflows/publish.yml`, on push to `main`, `ubuntu-latest`)
1. Pre-render validation: `python check_book_refs.py` (cross-refs in active chapters) and `python check_book_citations.py` (bib keys exist in `networks.bib`); both fail the build.
2. R deps via `r-lib/actions/setup-r@v2` with P3M binaries (`use-public-rspm: true`).
3. Book build → `_sites/`. 4. Changed `slides/*.qmd` → `_sites/slides/` (**change detection, 2026-11-13:** diffs against the last *successfully deployed* SHA, recorded in `_sites/.deploy-marker` → committed to `gh-pages` by the deploy step (`keep_files` preserves/refreshes it). The old `github.event.before` diff silently dropped decks from runs cancelled by the concurrency guard — a cancelled deploy never lands, and the next run's diff no longer listed those decks, shipping stale HTML. Marker seeding/repair: commit a `.deploy-marker` file with the deployed SHA directly to `gh-pages`.)
5. Slide size audit `python audit_slide_sizes.py --no-render` on changed decks — `continue-on-error: true` (decide whether to enforce with `false`).
6. **Horizontal spill / pipe-table check** `python check_horizontal.py` on changed decks — **blocking** (added 2026-12-04). Exit 1 = real spill/clipping → fails the deploy; exit 2 = could not measure (no browser) → warning, so an environment problem never blocks a deploy. The checker never renders (resolves `.qmd` → `.html`, skips missing).
7. Deploy `_sites/` to GitHub Pages.
- **File-list subshell bug (fixed 2026-12-04):** both audit steps must build their file list with a herestring (`while ... done <<< "$FILES"`), NOT `echo "$FILES" | while`. A pipeline runs the loop in a subshell, so the variable never reaches the outer shell and the script (called with no args) silently globs **all** rendered decks instead of the changed ones. The size-audit step had this bug; masked by `continue-on-error: true`. If you add another file-list step, copy the herestring pattern.
- **Python scripts run as `python` (not `python3`) in CI** — `actions/setup-python` provides it.
- **Reading CI status correctly:** a run concluding **"cancelled"** is the concurrency guard doing its job (expected). A run concluding **"failure"** means *nothing deployed* — the live site keeps serving the pre-failure build. The ground truth for what is live is `git show origin/gh-pages:.deploy-marker`, not a green check. Check `git merge-base --is-ancestor <sha> origin/main` before believing any "unpushed/unverified" note.
- **Changed-slides diff must exclude deletions.** `git diff --name-only` lists deleted files, so a retired deck's `.qmd` gets passed to `quarto render`, which aborts the whole run (`ERROR: No valid input files passed to render`) — and since the marker only advances on success, every later run re-hits it. Use `--diff-filter=d` plus a `[ ! -f "$f" ]` guard in the render loop (fixed 2026-12-03 in `b1470563`).
- **Concurrency guard:** `concurrency: { group: gh-pages-deploy, cancel-in-progress: true }` — the peaceiris deploy pushes `gh-pages` non-forced, so two quick pushes to `main` used to race. Superseded runs show as **"cancelled", not "failure"** — expected.

### 3b. Retiring a Deck (remove it from the *published* site too)
Moving a deck out of `slides/` (to `scraps/`) stops it being **rebuilt** — CI globs `slides/*.qmd`, and the publish step does `cp -r slides/* _sites/slides/` — but it does **not** remove the already-deployed output. The peaceiris deploy uses `keep_files: true`, which preserves prior `gh-pages` content, so the old deck's URL keeps serving stale HTML indefinitely.
To actually retire the URL (done 2026-12-03 for `blockmodeling`):
1. Do **not** check out `gh-pages` in the main working tree (it's a deploy branch, never a working branch). Use a temp worktree: `git worktree add --detach "$PA_SCRATCH_DIR/ghp" origin/gh-pages`, then `cd` in and `git checkout -B <tmp>`. The first checkout is large (5000+ files) but fast.
2. `git rm -r --ignore-unmatch slides/<deck>.html slides/<deck>.qmd slides/<deck>_files _freeze/slides/<deck>` (the deck HTML is what serves the URL; the `.qmd`/`_files`/`_freeze` copies are deploy inputs/cache, removed for tidiness).
3. **Check for a same-named textbook chapter.** `35-sna-blockmodeling.*` is the book chapter, a different file — `git rm` patterns must be anchored to `slides/` so the chapter survives. Verify with `git diff --cached --name-only | grep -vE '<your patterns>'` (must be empty).
4. Commit and `git push origin HEAD:gh-pages` (direct push to the deploy branch; the next CI deploy preserves the deletion via `keep_files` since the deck is no longer in `slides/`).
5. `git worktree remove --force <path>` when done.
- Confirm with `git ls-tree -r --name-only origin/gh-pages | grep -c '^slides/<deck>'` (expect 0) and that any same-named chapter still returns files.

### 4. Slide Deck Size Floor
**CSS floor** (end of `slides/ucla-theme.css`):
- `.reveal .math.display { font-size: max(1em, 34px) }` — display math never below the 34px base font.
- `.reveal .math-dense .math.display { font-size: max(1em, 20.8px) }` — inside an explicit dense wrapper `<div class="math-dense" style="font-size: NN%;">`, math follows the wrapper but never below 20.8px (72% of 28.9px prose). **Any deliberate font-size shrink div must carry `class="math-dense"`**, or the 34px floor inflates its equations and re-overflows the slide.
- **Table floor:** kableExtra writes `font-size` inline on `<table>`, so floor the cells in em: `.reveal td, .reveal th { font-size: max(1em, 18px) }` (≥18px authored tables untouched). `.table-dense` wrapper floors at 16px (secondary-table convention).
- **scroll_box fixes:** `overflow-x: auto !important` on `div[style*="overflow-x: scroll"]` (kableExtra hardcodes `scroll`, showing a scrollbar even when the table fits) and `box-sizing: border-box !important` on the bordered 100%-width box (its 1px border otherwise overflows 2px). Only centrality currently uses `scroll_box`.

**Audit** (`audit_slide_sizes.py`, repo root) renders in headless Chrome (waits for MathJax + images), measures on-canvas sizes, flags: display math below 34px (20.8px in `.math-dense`), wider than 1024px usable width, or never typeset; figures below 75% of **intended** size (knitr `width` attr = fig-width in CSS px; rasters are 2× retina — never compare displayed px to raw raster) or authored below 3.3in; table cell text below 18px (16px in `.table-dense`; nested tables skipped).
- Usage: `python audit_slide_sizes.py slides/<deck>.qmd` (auto-renders stale decks), `--no-render`, `--dump PATH` (raw JSON), `--warn-only`. Exit 1 on violations. Needs headless Chrome (`CHROME_BIN` overrides).
- Measurement essentials: divide by `Reveal.getScale()` and launch with `--force-device-scale-factor=1` (headless DPR ≠ 1 shrinks everything ~26%); measure `span.MathJax` inside `MathJax_Display`, not the full-width div; write the instrumented HTML copy **next to the deck** (relative `*_files/` resources break from a temp dir).
- `--dump` `w` for math inside a wrapper is measured at the WRAPPER's font size, not at 34px — don't rescale it to diagnose a wrapper as unnecessary.
- **Flake:** the auto-render pass can report false "display math never typeset" (empty latex) when MathJax hasn't finished — re-run with `--no-render` on the fresh HTML; both runs must agree.
- **Always re-render before auditing** a fresh checkout: `slides/*.html` are untracked build artifacts, and stale HTML gives false alarms. Delete orphaned HTML for retired decks.
- **what-are-networks is unmeasurable** (`embed-resources: true`, 8.2MB; headless Chrome returns an empty DOM); QA scripts skip it.

**Phantom-slide pitfall:** a `---` directly under a `$$...$$` line with no blank line makes pandoc parse the equation as a setext heading (own auto-titled slide, heading size). Always put a blank line between display math (or a raw `</div>`) and `---`.

**Static image retrofit:** replace `width="85%"`/`height="420px"` with an explicit `width="NNNpx"` equal to the real displayed width (from `--dump`, rounded at or below). The audit otherwise falls back to the full natural raster. For knitr figures, set `fig-width`/`fig-height` proportional to the real displayed size (a 12in strip displayed at 844px fails at 73%; at 8.8in it renders ~1:1).

### 5. Slide Overflow QA
No slide may scroll vertically; split rather than shrink fonts aggressively.

**Minimum visibility floors** (never shrink below; split, rebalance columns, or move content into the column with slack):
- Figures (ggraph/ggplot): square figures ≥ **3.5in** (keep w = h so layouts don't distort); 3.3in tolerable only in a narrow (~30%) side column; wide multi-panel strips ≥ **2.9in** tall. Node points ≥ **11**, node labels ≥ **6**; arrowheads ≥ 3.5mm with `end_cap` ≥ 6mm (small open arrowheads read as undirected). **Node/label are 11/6, not the older 15/7** — 11/6 is the shipped house minimum (`node_size = 11` is the most common value, `lab = 6` appears 60+ times); a 15/7 floor flags most of the corpus, so it was recalibrated 2026-12-04. Enforced only by two warn-only tools (below), never a gate.
- kable tables: `font_size` ≥ **18** (20 preferred for primary worked-example matrices); one-off 16 only for secondary tables in narrow columns. Helper defaults ARE the floor — never pass sub-18 sizes, so source and render agree.
- If an exhibit needs squinting, the slide is overfull. A referenced worked-example graph/matrix must be visible on the same slide.

**QA scripts (repo root):**
- `check_overflow.py` — per-slide vertical overflow; `--all`, `--dump`, `--warn-only`; accepts .qmd or .html; exits 1 on overflow. Forces `section{display:block}` + `.fragment{visibility:visible}`, so it measures with all fragments shown.
- `check_horizontal.py` — horizontal spill (any element past the slide's right content edge) and pipe-table clipping (a table or scroll container hiding content behind `scrollWidth > clientWidth`). `--all`, `--dump`, `--warn-only`. Exit **1** = real spill/clipping, **2** = could not measure (no browser / nothing resolved) so an environment failure is distinguishable from a defect. Never renders (resolves `.qmd` → `.html`, skips missing). Added 2026-12-04; **blocking in CI**. 0 false positives across all rendered decks.
- `dump_slide.py <html> <slide-id...|--overflow|--all>` — per-element geometry sorted by bottom edge; finds WHICH element pushes a slide over.
- `check_figure_floors.py` — **source lint, warn-only, always exit 0**. Node ≥ 11 / label ≥ 6 / arrow ≥ 3.5mm / end_cap ≥ 6mm against the `.qmd`; resolves helper-signature defaults and call-site overrides.
- `check_figure_display.py` — **warn-only, always exit 0**. On-slide px from the rendered HTML: `size × 2.91 × (display_px / (fig_width_in × 96))`. Floors node **24px** / label **16px** on-slide (`--min-px`, `--min-label-px`). Resolves literal, call-site-override, and helper-**body** sizes. Why it exists: chart point size is an absolute unit (size 11 = 32px in the raster at any width), but Reveal scales the PNG to a fixed display width, so the same size lands ~61px on a 3.3in figure and ~18px on an 11in one. Keys figures to chunks by Quarto's `unnamed-chunk-N` ordinal (counts only *unnamed* chunks — a `{r setup}` shifts a naive count). Both `fig-width:` and `fig.width:` spellings occur. Quarto's default `fig-width` is **10in** (measured, not 7). Coverage ≈79/80 figures on subgroups; object-rendered figures (`p_x <- ggraph(...)` rendered in another chunk) stay unattributed, never guessed — chains-of-affection is 0/8.
- The four canvas scripts share the audit's injection guarantees plus: isolated `--user-data-dir` per launch, 4-attempt retry, POST transport for payloads (GET query strings hit the http.server request-line limit), UTF-8-safe stdout, `what-are-networks` auto-skip.
- On this machine always `export CHROME_BIN=~/.posit-assistant/tools/chrome-headless-shell/linux-156.0.8078.47/chrome-headless-shell-linux64/chrome-headless-shell` first (auto-detection fails). Install chrome-headless-shell OUTSIDE the repo (`chrome-headless-shell/` is gitignored): `npx -y @puppeteer/browsers@2.4.1 install chrome-headless-shell@stable`. (pin 2.4.1: the latest installer needs Node ≥ 20). For custom probes, `npm i puppeteer-core` (v25 is ESM-only: use dynamic `import()`).

**Measurement rules (for any custom probe):**
- `scrollable: true` makes overflowing slides scroll; measure, don't eyeball. A slide scrolls iff `scrollHeight > clientHeight` and computed `overflow-y` is `auto`/`scroll`; these ignore Reveal's transform scale. `# Part N` dividers report small deltas but are `overflow-y: visible` — ignore. Quarto's `scrollable` class is only a heuristic.
- Drive slides with `Reveal.slide(h, v, f)` (decks nest `##` slides inside `#` sections); wait for `Reveal.isReady()`, `MathJax.startup.promise`, `document.fonts.ready`, every `<img>` loaded (Quarto emits lazy `data-src` images that report height 0), and poll `scrollHeight` until stable (~250ms).
- **Never advance fragments with a blind `Reveal.next()` loop** — once fragments run out it moves to the next slide, so measurements land on the wrong slide. Raise the fragment index via `Reveal.slide(h, v, f)` and assert you stayed on the target slide.
- Check table (or `scroll_box` wrapper) bottom edges against the slide bottom; QA checks vertical overflow only — check horizontal spills (display math overflowing its column onto a neighbor, long single-span inline math) by eye. Inline `$...$` spans wrap only BETWEEN spans; split long ones into comma-separated spans. Dense-wrap equations that near their column width.
- An injected `<script>` block MUST include its closing `</script>`, or nothing runs and failures look deck-dependent.
- **Fragment screenshots:** decks with `incremental: true` render bullets as hidden `li.fragment`; plain screenshots show only titles. Write a temp HTML copy next to the deck, inject `<style>.fragment{visibility:visible !important;opacity:1 !important;transform:none !important}</style>` before `</head>`, screenshot, delete the copy. Screenshot via chrome-headless-shell with id-hash URLs (`#/slide-id`; numeric hashes unreliable) and `--virtual-time-budget=15000`.

**Markdown pipe tables in slide decks render at the 34px base** (the `p, li { font-size: 0.85em }` rule doesn't apply to tables), and a table placed at slide level (outside a column) goes full-width. Inside columns, use a `results: asis` kable chunk with `kable_styling(font_size = 20)` instead of a pipe table; skip the `: Caption` line (it renders a "Table N:" prefix at full size). **These tables also break silently (2026-11-17, valenced deck):** at 34px a 4-column pipe table spills past the right edge behind a horizontal scrollbar (the whole last column invisible), and a 7-row one at slide level runs past the bottom edge, clipping its last row. The **horizontal** clip is now caught by `check_horizontal.py` (2026-12-04); the **vertical** clip is still not caught by `check_overflow.py`, so eyeball any slide carrying a pipe table. Fix by converting to kable: `font_size` 18–22 depending on how many columns must fit (18 for a 4-column table in a half column, 22 for a full-width 3-column reference table).

**r-stretch trap at slide level (2026-11-17):** Quarto adds `class="r-stretch"` to knitr figures AND to raw `<img>` blocks sitting at slide top level (inside columns it does not). r-stretch sizes the image by available height and overflows the slide bottom by ~30–50px regardless of an explicit `width` attribute. For a full-width figure slide: put bullets in two side-by-side columns, generate the figure in a labeled chunk with `output: false` (`#| label: name` → `name-1.png`), then embed with a raw `<div style="text-align: center;"><img src="<deck>_files/figure-revealjs/name-1.png" width="N"></div>` — the div wrapper suppresses r-stretch. Choose N from measured space (dump_slide.py), keeping panel width ≥ 3.5in.

**Solid negative edges (balance deck, 2026-11-17):** negatives are now solid red (only `±` stays dashed). In dense complete-graph figures solid reds overdraw the greens; use the deck's `edge_layer_2()` helper (negatives drawn first/under, positives on top). When overriding `scale_fill_manual` per-slide (e.g., highlighting a node green), start from `ext_map`/`fac_map` and add overrides — building the values vector from `fac_map` alone drops H/I and renders them grey (NA fill).

**Fence-count discipline:** when wrapping existing content in new `::: {.columns}` blocks, recount the closers — a missing `.columns` closer nests the NEXT slide inside the previous one (stray `<hr>` + doubled headings in the render) and silently shifts all later slide ids.

**get_edges() filtering:** inside `data = function(l)` layers, subset the edge frame `ed` returned by `get_edges()(l)` — never the layout `l` (wrong row count fails with a subscript-size error).

**Quarto/Pandoc pitfalls:**
1. A raw `<div style=...>` must open and close **within** one `:::` fenced div. If `</div>` lands after the parent `:::` closes, pandoc swallows the rest of the deck (render still says "Output created", with a `Div ... unclosed` WARNING — always check the log). In columns, close the raw `<div>` BEFORE the column's `:::`.
2. `::: {.column width="60%" style="font-size: 85%;"}` drops the custom style ("Ignoring duplicate attribute"); use `::: {.column style="width: 60%; font-size: 85%;"}`.
3. When splitting a `::::` columns block mid-slide, the first half needs its own `::::` closer before the `---`.

**Layout facts and fixes:**
- `ucla-theme.css`: 34px base font; `p, li { font-size: 0.85em }` does NOT apply to tables, so tables (especially text tables in narrow columns, one word per line) are usually the tallest element.
- Fix order: split the slide; move bullets into the column with slack; drop subheadings that duplicate the title; wrap a column in `<div style="font-size: 80-90%">` (72% floor); shrink square figures with w = h.
- Costs to budget: each MathJax display line ~80–100px (merge step-by-step calcs into ONE display line, put the takeaway in a bullet; convert mid-sentence `$$` to inline `$`); a knitr figure cell renders ~35px taller than fig-height×96; an empty `. . .` marker renders as a ~35px `<p>` + margins; a 55% column wraps at ~44 chars/line. Never stack intro bullets above a columns block holding a figure + two matrices.
- Small overflows (+1 to +10px): trim ONE wrap line, shrink a figure ~0.1in, or drop an empty `. . .` marker — don't restructure.
- Tall images: use a raw block `<img src="../images/x.jpg" width="320" style="display:block; margin: 0 auto;">` inside the column to avoid the Quarto figure/`p` wrapper (~57px). Negative-margin wrapper divs don't work in flex columns.
- Six-term trace equations (~1030–1076px at 34px) can never fit 1024px: wrap in `<div class="math-dense" style="font-size: 100%">` (renders at 28.9px prose size) and keep the wrappers. Put long calculations on a full-width line BELOW the columns block.
- Circle layouts: keep the `coord_cartesian` xlim:ylim span ratio equal to the figure w:h ratio, or circles render as ellipses. Prefer side-by-side columns over a full-width centered square figure. Drop edge-width legends (`guide = "none"`) that eat panel width.
- Wide figures in narrow columns: shrink the ggsave canvas (e.g., 6.6→4.0in) to scale in-figure text up. Strip internal titles/subtitles from figures; slide text carries them.

### 6. Deck Helper Conventions
- Highlight colors: light red `#F5B7B1` = active/left-matrix row; light blue `#AED6F1` = right-matrix column; green `#ABEBC6` / forestgreen = focal answer node; tan = others and intermediates.
- Per-deck helper functions are documented in each deck's setup chunk, not here.
- **subgroups.qmd `plot_core(reveal=)` (2026-12-04):** the k-core peel slides. `reveal` = deepest shell peeled so far; every node with `coreness <= reveal` takes its coreness color (pale→firebrick, 1→4), not-yet-reached nodes stay neutral `#D5DBDB`. Call with `reveal = 0/1/2/3` on the k=0/1/2/3 slides. Do **not** reintroduce a fixed per-node palette that colors shells before they peel (Omar's explicit ask).
- **kable pitfalls:** `knitr::kable` silently DROPS sequential integer rownames (1:n), so `column_spec(n+1)` goes out of bounds and fails the render; use an explicit label column (LETTERS rownames are kept). Apply `column_spec` BEFORE `row_spec` so the row color wins the intersection. `match()` on empty `active` → guard with `length(ai) && !is.na(ai)`. Per-cell background coloring: `m[] <- lapply(m, ...)` DEMOTES a matrix to a list (kable then renders one flattened row) — use `m[] <- vapply(m, f, "")` then restore `dim`/`dimnames`, with `cell_spec(v, background = ...)` and `escape = FALSE`.
- **ggplot pitfalls:** `annotate()` ignores `nudge_x` (bake offsets into x); `scale_linewidth_identity` fails on character values (use two `geom_segment` layers); use compact P1/P2 tags above nodes to avoid label collisions.
- **ggraph matrix layouts are matched POSITIONALLY, not by rowname (2026-11-12):** passing `layout = m` to `ggraph()` assigns row i to vertex i of the graph (alphabetical order from `graph_from_data_frame`), ignoring rownames. A layout built in custom node order only works if its rows are reordered to `V(g)$name` first (`m[V(g)$name, ]`); colnames must be `x`/`y` (unnamed columns are silently ignored → scrambled circle). Earlier decks got away with rowname layouts only because their node names were alphabetical. Also: `theme_graph()` (inside `theme_slides()`) resets `legend.position` to "right", so adding `theme_slides()` AFTER a `theme(legend.position = "none")` resurrects legends — re-add `legend.position = "none"` last.
- **ggraph arc routing (2026-11-10):** `geom_edge_arc()` silently IGNORES `curvature`/`strength` given through `aes()` ("Ignoring unknown aesthetics" — suppressed by `warning = FALSE`), so per-edge curvature mapping does nothing; all edges render at the default `strength = 1`. Arc variation must be done with **one `geom_edge_arc` layer per constant `strength`**, filtering with the deck's `data = function(l) { e <- get_edges()(l); e[...] }` pattern. `get_edges()` returns `from`/`to` as **integer vertex indices, not node names** — filter on indices. Positive `strength` bows left of the travel direction (up for left-to-right edges); sign per layer may need one visual iteration.

### 7. Bruin Learn (Canvas)
Canvas API rules live in `../SOCIOL 111/AGENTS.md`. The one procedure used from this repo is the slide-link swap:
- Slide items are `ExternalUrl`. Find IDs via `GET /api/v1/courses/238980/modules?include[]=items`, then `PUT .../modules/:module_id/items/:item_id` with form `module_item[external_url]=<url>`. Published state is preserved; confirm with GET.
- Canvas lesson pages that embed slides use an `iframe` to the GitHub Pages deck URL plus an "Open slides" link. Swap both when changing a deck.

## AI Agent Guidelines
- **Adding chapters:** follow the naming convention and add the file to `_quarto.yml` under `book: chapters:`.
- **LaTeX matrix rows:** inside `$$\begin{pmatrix}...\end{pmatrix}$$` separate rows with exactly `\\`; `\\\\` renders empty rows that double matrix height.
- **Slide figure sizing:** match chunk `fig-width` to the displayed column width (e.g., `fig-width: 3.5` for a ~263px half-column) so text renders ~1:1.
- **No homework or Canvas assignment links in the textbook:** Canvas assignment IDs and due dates change each term, so do not add "Associated Assignment" callouts or links to homework pages.
- **Slide image references:** decks reference root images as `../images/<filename>`; `images/` is registered under `project.resources` in `_quarto.yml`.
- **R execution:** use `renv::restore(prompt = FALSE)` (the prompt doesn't render in the Positron console and looks like a hang).
- **Context:** educational resource — keep explanations clear and accessible to students.
- **Content accuracy:** verify every quoted number in a deck against the deck's own setup objects (graphs are generated from matrices, so graph↔matrix agreement holds by construction). Don't invent product features or real-world mechanisms to motivate a network concept.
- **"Missing image" reports:** before debugging source, verify with a headless screenshot + `curl` of the live URL; a browser tab older than the image file needs a hard reload.
- **Figure text clipping:** white node labels wider than their circle get cut at the edge ("Alter 1" → "lter"). Label nodes with short ids and put longer text beside the node; add `plot.margin` so titles/nodes don't clip. Use `coord_cartesian(clip = "off")`.
- **Bitmap QA gap:** the QA scripts measure layout only; view every regenerated PNG (read tool) before calling a figure fixed.
- **Rounding in worked examples:** carry three decimals and compute final ratios from unrounded intermediates (H/H_max = 0.611/0.667 = 0.92, not 0.61/0.67 = 91%).
- **Figure provenance (rule):** every static PNG referenced in `slides/*.qmd` MUST have a committed generating script (`images/make_<name>.R`, run from repo root). Exempt: third-party/photographic assets (`aig-interlocks-2004.jpg`, `body.jpg`, `brain.jpg`, `got.png`, `usairport.png`). Commit generating code alongside any redrawn PNG.
- **Schematic-figure captions (removed 2026-11-10 per Omar):** do NOT add "schematic example / not data from a particular study" boilerplate captions — Omar finds they add nothing, and all such notices were swept from the decks. Keep only provenance notes that do real work (e.g., measured-midpoint sourcing in diffusion, "not effect sizes" clarifications, invented-response-format disclosures).
- **Measured-midpoint schematics:** S-curve schematics (`images/make_diffusion_schematic.R`) anchor only each curve's 50% midpoint to a cited measured value. Curve steepness is illustrative and must be labeled as such. Each series' denominator goes in its legend label. A series with no measured 50% point is left out.
- **Census sourcing:** prefer primary Census tables. When a value comes from a secondary reproduction or a web summary, flag it in the sources table rather than presenting it as Census data.
- **Bibliography keys:** use `burt92` (*Structural Holes*, 1992), not the old `burt95`.
- **Cross-reference hygiene (2026-11-11):** never write "Figure @fig-…", "Table @tbl-…", "Equation @eq-…", or "Section @sec-…" — Quarto renders the reference itself as "Figure N"/"Table N", so the word duplicates. Use the bare reference ("@fig-egograph shows…", "shown in @tbl-terms"). Swept across all active chapters 2026-11-11 (27 fixes); verify with `grep -rnE "\b(Figures?|Tables?|Figs?\.|Tabs?\.|Sections?|Equations?)\s+@" *.qmd`.
- **Build steps in decks (Omar, 2026-11-17):** when a build's figure changes step to step, put each step on its own slide — but each slide carries **only its new line**. Never re-list the accumulated bullets, and show a shared framing bullet ("Cliques can overlap for two reasons…", "A clique is a complete subgraph…") **once**, on the first slide of the run. Repeating the full list with `.incremental` re-animates text the room already read; the subgroups deck had ~60 of 134 slides doing exactly this.
- **No deploy polling (Omar, 2026-11-17):** never block a session waiting on GitHub Actions — push, report the commit SHA, and stop there. Omar verifies the live site himself; long `sleep`/`gh run watch` loops stall the conversation.
- **Git hygiene:** never blanket `git add .` (large binaries slip in; GitHub rejects files >100 MB).
- **Figure↔text consistency is a required QA axis (2026-12-04).** The layout QA scripts (`check_overflow.py`, `audit_slide_sizes.py`) and a bitmap eyeball verify *rendering*, not *meaning*. A slide can render perfectly and still be wrong because its figure shows a different state than its caption claims. Whenever a deck presents a step-by-step build (a removal, peel, split, or toggle whose argument changes slide to slide), audit text against figure by hand. The recurring defects, all found in the subgroups/balance/positional-equivalence/valenced decks on 2026-12-04:
  1. **One-step-ahead / one-step-behind:** the figure shows the state *after* the change while the text describes the state *before* (or vice versa). Common when the same plotting call is reused and only its `drop`/`keep`/`reveal` argument changes while the caption is copy-pasted.
  2. **Highlight no-op:** a highlight (`hl`, `hl_red`, `hl_edge`) names a node/edge the same call has already dropped, so the highlight silently does nothing. With the deck's `drop`+`hl` helpers, never highlight a node that is in the `drop` set.
  3. **Color reveal timing:** if a palette encodes each element's *terminal* category (e.g., k-core coreness), it pre-reveals the answer on every earlier slide. Prefer revealing color **as each element's turn arrives** (see `plot_core(reveal=)` in subgroups: a node takes its coreness color only once `coreness <= reveal`, the shells peeled so far).
  4. **ggplot2 duplicate-name scale bug:** `c(named_vec, setNames(new_cols, keys_already_in_named_vec))` does **not** override — ggplot2 4.0.3 uses the **first** occurrence, so the new color is ignored. Verified empirically. Fix with `replace(named_vec, keys, new_cols)` (balance deck's `ext_map` highlight overrides).
  5. **Index-vs-name graph construction:** `tbl_graph(edges = data.frame(from = <integers>, ...), nodes = data.frame(name = ...))` treats the integers as **row indices** into `nodes`, not as names/ids, so the node table order silently remaps every edge. Name both endpoints (positional-equivalence `gr_big` was drawn as a scrambled, unrelated graph this way; caught 2026-12-04).
  6. **Merged vs. alternative scenes:** a figure drew the *finished* outcome (all edges) on the slide that introduces the *process*, pre-empting the next slide that presents the outcomes as alternatives (valenced "Interaction-Based Model").
  7. **Panel/label swaps and geometry impossibility:** mis-paired captions (balance triad readings: A,C vs B), and "rotate the node to each seat" panels that are geometrically impossible (the balance "You" triad's O is the only member with two negative ties, so it can never leave the apex — the highlight must rotate to a *different member*, not the same member to different seats).
  8. **Duplicate parallel edges / dropped rows:** list each directed tie once (valenced Solidarity Dynamics listed each mutual tie twice → 8 overlapping edges for 4 ties); a table cell can be silently missing (nested matrix sizing).
  - **Method:** read the deck source; trace each plotting call's arguments into the deck's helper functions; verify the *graph-theoretic* claims in a live R session against the actual constructed objects (`stopifnot` assertions in the setup chunk are the deck's own intent — check them, they can be wrong); screenshot the suspect slides via id-hash URLs and read the PNGs. A read-only `explore`/`general` subagent is fine for reconnaissance, but **verify every finding yourself** before editing — a 2026-12-04 subagent audit over-reported (called a valid min-cut "not a cut") and missed nuance (the balance rotation is geometry-forbidden, not just mislabeled).

## Open Items
- **Skill packaging (2026-12-04, UNCOMMITTED).** A `networks-slides` skill was drafted at `~/.posit/assistant/skills/networks-slides/` (thin SKILL.md + five references) plus three new repo-root QA scripts: `check_horizontal.py` (blocking in CI), `check_figure_floors.py` and `check_figure_display.py` (both warn-only). The `publish.yml` horizontal step is also uncommitted. Dated narrative for all of this is in `logs/2026-12-04_qa_enforcement_audit.md`. **The skill duplicates rules that also live in this file** — if both are kept, this file is authoritative and the skill should be treated as a portable copy.
- **Figure-legibility findings not yet triaged (2026-12-04).** `check_figure_display.py` at node 24px / label 16px reports 13 in subgroups, 20 in balance, 4 in valenced, 1 in positional (0 in chains). Largest single cause is balance's helper `lab = 5`/`4.6` on dense complete-graph figures. Not yet judged whether these are genuine defects or acceptable for dense figures.
- **Deck-session narratives (2026-11-11 → 2026-12-03, moved to INCIDENT_LOG 2026-12-04).** Eight dated accounts — the balance deck's Google-Slides rebuild and its 2026-11-17 session pass, the valenced deck's concept-accuracy and Part 3 Solidarity passes, the 2026-11-19 subgroups consistency/correctness pass, the 2026-12-03 subgroups + positional-equivalence passes, and the CI deleted-file blocker fix — now live in `INCIDENT_LOG.md`. Their durable rules are distilled above (sections 3–6); read the log only when you need the history. **Verified 2026-12-04:** every commit those entries named is an ancestor of `origin/main`, and `gh-pages:.deploy-marker` is `feda0eac`, a descendant — the "deploy UNVERIFIED / unpushed" statuses they carried are all stale.
- **Figure/text consistency audit across decks (2026-12-04, PUSHED as `f4cf2bbb`, `feda0eac`, `616a97f6`, `2400c4fa`, `3ad01866`; see the rule "Figure↔text consistency is a required QA axis" and INCIDENT_LOG for the full list).** A step-by-step slide audit of the subgroups, balance, positional-equivalence, and valenced decks found and fixed ~18 figure/text mismatches. Highlights: subgroups peeling run (slide 1 falsely said "already disconnected"; figures were one step ahead of the text), subgroups k-core onion (`plot_core` removed-shell fill was nearly invisible; now `reveal=`-gated color), balance "Reorder the Matrix" showed the already-reordered matrix, balance "You"-rotation triad was geometrically impossible (reworked as "Balance from Every Member's Point of View", highlight rotates P→Q→O, O stays at the apex), balance highlight no-ops from the ggplot2 first-duplicate-name bug, positional-equivalence `gr_big` was drawn as a scrambled graph from index-vs-name edges (the CONCOR section now matches the text), valenced Interaction-Based-Model / Co-Evolution Phase 1&3 / Solidarity-Dynamics fixes. All decks pass both QA scripts. **The CI deploy blocker described below is FIXED** — see the CI/CD note.
- **Sentiment-theory figure rule (Omar, 2026-11-12):** figures for Karma/Status/Solidarity must depict the theory's actual claim — a node-level correspondence between the valence actors send and receive, with senders and receivers being DIFFERENT alters. Never draw dyadic reciprocity (You↔Alter mutual arrows), never stack multiple parallel edges between one dyad to mean "several acts", and never label a node "High"/"Low" without showing that status comes from others' incoming ties. Do not use "structural equivalence" before that concept is introduced; say "same status position".
- **ggraph nudge/legend pitfalls (2026-11-12):** `nudge_x`/`nudge_y` are evaluated eagerly by `position_nudge()` — they CANNOT be aes-mapped off `name` (error: object 'name' not found). For per-node label offsets, use two `geom_node_text()` layers with `data = function(l) { n <- get_nodes()(l); n[condition, ] }` filters and constant nudges. Also: when some layers carry `aes(color, linetype)` and others only `aes(color)`, the linetype scale spawns its own duplicate black legend keys — give every edge layer the identical aes set so legends merge.
- **Diffusion Canvas swap:** Lesson 18 page and module item 8300738 still embed Google Slides. Swap both to `slides/diffusion-of-innovations` once GitHub Pages serves the deck.
- **Diffusion chapter render:** chapter 46 has an opening section (Figure 1, Table 1). Only that chapter was rendered; run a full book render before the site is updated.
- **Diffusion sources:** the automobile (1948) and radio (1932) midpoints rest on secondary summaries. Electricity and telephone values come from Census reproductions, not the original PDFs. Verify before publication.
- **Ego-metrics deck (rebuilt 2026-11-10):** restructured to the reference lecture-deck pattern (persistent 8-alter guiding figure, text-left/figure-right, one metric per slide with definition → formula → worked example; adds Effective Size and Composition). All figures knitr-generated from the setup chunk; `images/ego-metrics-ei.png` is now unreferenced and can be deleted. The old "Homogeneity (E-I)" naming inconsistency is resolved.
- **Ego-collect deck (reworked 2026-11-10):** dense full-width tables converted to card/column layouts with fragment builds (data sources, tie types, name generators ×2 slides, famous generators, interpreter questions); Fischer slides merged with pull-quote callout; interpreter/summary tables bumped to font 20. Figure-driven slides untouched. Cosmetic nit: first column on some card slides sits a few px lower (fragment artifact).
- **Ego-homogeneity deck:** "Majors & activities" (figure label, line ~92) vs. "course areas" (line ~328); overclaims at lines ~242 ("automatically"), ~390 ("mathematically forced"), and ~490 ("mathematically dilutes"); "Positive Affiliation Contagion" (line ~365) vs. the "Indirect Contagion" heading (line ~360).
- **Ungenerated statics:** RESOLVED 2026-12-04 — `images/hofstra-minority-paradox.png` was regenerated from a new committed script, `images/make_hofstra_minority_paradox.R` (commit 2700b818), bringing it under the provenance rule. (`ego-metrics-ei.png` is now unreferenced — delete it.)
- **Citations to verify:** `burt05`, `obstfeld05`, `krackhardt88`, `simmel08`, `simmel50` (added from memory); Feld (1982) attribution; Hofstra sample figures (N = 2,810, ~1.1 million ties).
- **what-are-networks:** `embed-resources: true` (line 13) makes the deck unmeasurable by the audit. Decide whether to drop it.
- **Stray root files:** `Affiliation Networks .pptx` and `Centrality.pptx` are untracked clutter. Delete, gitignore, or keep. (2026-12-04: tracked root PDFs `fiischer.pdf` and the "…Registrar's Office.pdf" were removed in commit 2700b818; `WandF.pdf` remains tracked.)
- **Glossary and navbar homework references:** `glossary.qmd` has about 51 plain-text "Homework N" references, and `_quarto.yml` links the navbar to Bruin Learn Assignments and Syllabus pages. Decide whether to remove both.
- **Repo weight:** `_freeze/`, `ppt_slides/`, `WandF.pdf`, and `homeworks/` are the large tracked items if weight matters.
