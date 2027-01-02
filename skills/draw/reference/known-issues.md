# Known issues worked around here

Problems outside this skill's own code that its workflow runs into, with the
workaround for each. Paths are relative to the skill directory.

## Contents

- Rendering: viewer cache and stale stencils
- Interactive preview (Playwright)
- Why preview.py serves a page of its own
- Rasterising the reference PDFs
- Concurrent agents share more than you expect
- Bash tool and console encoding traps
- Verification log

## Rendering: viewer cache and stale stencils

`scripts/render.py` needs the draw.io viewer (`viewer-static.min.js`) and its
stencils (`stencils.min.js`), about 9 MB together. The first render downloads
them into `~/.cache/awsdiagram/<draw.io version>` (override the folder above it
with `AWSDIAGRAM_CACHE`); every later render loads them from there, so
rendering works offline.

Both files come from **one pinned draw.io release** (`DRAWIO_VERSION` in
`render.py`, fetched from the release tag on jsDelivr, then on
raw.githubusercontent.com) and must match the SHA-256 recorded beside it, so
every machine and every CI run draws the same pixels and a truncated or
altered download is refused. A version of this skill that pins another release
downloads it on its first render; if that fails, the release cached before is
used with a WARNING. The `wrote` line prints the release.

- draw.io updates the stencils roughly quarterly. A newer icon set arrives with
  an update of this skill, which moves the pin and the name list
  (`tools/pin_viewer.py --update` in its repository), not by deleting the cache;
  `--no-cache` renders online once with whatever viewer.diagrams.net serves
  today, without touching the cache.
- `viewer-static.min.js` and `stencils/` directly in `~/.cache/awsdiagram` are
  from version 2 of this skill, which kept one release there. Version 3 does not
  read them - its first render needs the network - and they can be deleted.
- The reverse also bites: a `.drawio` or `.drawio.png` opened in a draw.io
  build older than a stencil it uses draws that icon as a coloured square
  with no glyph — `bedrock_agentcore` (added around draw.io 29.6, 2026-03)
  is the current example. The picture inside a `.drawio.png` is unaffected;
  only draw.io's re-render is. Update draw.io or open the file on
  app.diagrams.net, which is always current.
- The usual way to hit that: the VS Code / Cursor extension
  `hediet.vscode-drawio` registers itself for `*.drawio.png`, so the file
  opens as a diagram editor there, not as an image, re-rendered by the
  draw.io build bundled in the extension (`<extension>/drawio/VERSION` says
  which). To see the real picture in the editor, right-click the file →
  Reopen Editor With → Image Preview.
- A blank render means the viewer did not load: no cache and no network, or a
  slow first download — `--time-budget 30000` gives Chrome longer.
- No Chrome or Edge found: install one, or point `AWSDIAGRAM_CHROME` at any
  Chromium binary (the Playwright MCP's bundled Chromium works). On a Linux CI
  runner `google-chrome` or `chromium` on PATH is enough.
- `scripts/preview.py` always loads the viewer from viewer.diagrams.net and
  needs network.

## Interactive preview (Playwright)

`scripts/render.py` is the default and is enough for inspection. Use the
browser route only when render.py has no Chrome or Edge to run (the Playwright
MCP ships its own Chromium), when you need DOM measurements
(`playwright:browser_evaluate` with `getBoundingClientRect()` over the labels),
or to try the viewer's own hover and lightbox behaviour.

1. Start the page server in the background (Bash tool, `run_in_background`):

   ```bash
   python3 scripts/preview.py <name>.drawio.png --port <free port>
   ```

   It serves `http://127.0.0.1:<port>/preview.html` and rebuilds the page on
   every request, so rebuilding the diagram and reloading shows the new
   version. Confirm it is up with `curl -s -o /dev/null -w "%{http_code}"` on
   that URL.
2. `playwright:browser_resize` **before** navigating, to about canvas width
   + 34 by canvas height + 100. The viewer fits the diagram to the window it
   loads into and never re-fits: a smaller window at load time gives a
   scaled-down diagram with unreadable labels, however large the window is
   made afterwards.
3. `playwright:browser_navigate` to the URL. Navigate again after every
   regeneration.
4. `playwright:browser_take_screenshot` at zoom 1. Neither `fullPage` nor
   `document.body.style.zoom` (via `playwright:browser_evaluate`) captures
   horizontal overflow, so with either the right-hand side — the step panel —
   disappears without an error. For detail use `render.py --crop` instead.
5. Check that the shot contains the step panel before trusting anything in it.

Clean-up: the screenshot tool writes only under the repository root and
leaves a `.playwright-mcp/` directory of snapshots and console logs there;
delete both. Stop the server by PID — on Windows
`Get-NetTCPConnection -LocalPort <port> -State Listen | Select-Object -ExpandProperty OwningProcess`,
then `Stop-Process -Id <pid> -Force`. The background task then reports
"failed, exit code 127": that is the kill, not a fault. The one console error
on navigation is the `/favicon.ico` 404 and can be ignored.

## Why preview.py serves a page of its own

Three obvious ways to show a `.drawio` in a browser fail:

- `app.diagrams.net/#create=...` and `viewer.diagrams.net/#R...` carry the
  whole diagram in the URL fragment; past a few kB the result is
  `invalid distance too far back`, a truncated deflate stream.
- `viewer.diagrams.net/?url=...` is fetched by draw.io's own proxy, which
  cannot reach `127.0.0.1`.
- Playwright refuses `file://` URLs.

So `preview.py` serves a small page that inlines the XML and loads the viewer and
its stencils, and `render.py` builds the same page and opens it from
`file://` in headless Chrome with `--allow-file-access-from-files`. draw.io
desktop, which could export PNG, SVG and PDF from the command line, is not
assumed to be installed; `scripts/drawio_png.py` makes the editable
`.drawio.png` instead - and `scripts/build.py` does that as the last step of
every build, so the `.drawio.png` is the only file a diagram ships as.

## Rasterising the reference PDFs

`pdftoppm` (poppler) may not be available. `pypdfium2` is a self-contained
wheel; `to_pil()` needs Pillow beside it:

```python
import pypdfium2 as pdfium
pdfium.PdfDocument("ref.pdf")[0].render(scale=2.2).to_pil().save("ref.png")
```

## Concurrent agents share more than you expect

Another agent working in the same repository at the same time shares, and
silently clobbers:

- the scratchpad directory — name files after the task (`orders-api.py`,
  `orders-probe.png`), never `out.py` or `probe.png`
- the repository root, the only place the Playwright screenshot tool writes
- the Playwright browser itself: one browser, one tab. Another agent's
  `playwright:browser_navigate` moves the page out from under you, and your
  screenshot or evaluate then describes their diagram. Treat any browser
  result that does not look like what you loaded as contamination, not as a
  finding
- TCP ports for `preview.py`

`render.py` is safe to run from several agents at once: each call uses its own
temporary directory and Chrome profile.

## Bash tool and console encoding traps

- A bash heredoc containing Japanese, a backslash or an apostrophe breaks in
  the Bash tool on Windows (`unexpected EOF while looking for matching`).
  Write generator scripts, and any file with non-ASCII content, with the Write
  tool; keep heredocs for short ASCII snippets.
- A Windows console is often cp932. A `print()` containing an em dash, or a
  path with an accented character (a profile under `%USERPROFILE%` can be
  one), raises `UnicodeEncodeError` — after the file was written, so the
  output exists and only the message failed. Keep printed strings ASCII;
  the builder's warnings already are. Docstrings, file contents and diagram
  labels can be anything.
- The skill's commands are bash; run them in the Bash tool even when
  PowerShell is the primary shell.

<details>
<summary>Verification log</summary>

- 2026-09-06: skill packaged as a Claude Code plugin; the optional
  external validator / badge-fixer step was removed and its structural checks
  folded into `scripts/lint.py`, so the skill depends on nothing outside this
  repository.
- 2026-08-30: Playwright steps confirmed on a 2320 × 1100 canvas:
  `playwright:browser_resize(2354, 1200)` before navigating gave a 1:1 fit
  with the panel in frame; an 800 px window at load time gave 0.51× and no
  later resize or zoom recovered it; `fullPage` with `body.style.zoom` cut
  the panel off in two earlier runs.
- 2026-08-30: a `render.py` render from the cache matched the online render
  pixel for pixel; without `--allow-file-access-from-files` the stencil
  request fails and only the icons differ.
- 2026-08-30: on the authoring machine `pdftoppm` and draw.io desktop absent,
  Chrome and Edge present, console code page cp932; a heredoc with Japanese
  failed twice and one with an English apostrophe once.
</details>
