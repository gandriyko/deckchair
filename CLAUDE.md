# Deckchair

macOS desktop control (mouse, keyboard, screenshots, screen recording) as a stdio MCP server.
Everything is in `server.py`; `check.py` is the self-check; `permissions.sh` checks and grants the macOS permissions; `skills/deckchair/SKILL.md` is the agent
skill; `README.md` is the user guide, with detail pages in `docs/`. UI text, docs and code comments are English.

## Git

Work, commit and push straight on `main`. Never create branches (no feature branches, no PRs)
unless asked. The remote is `git@github-gandriyko:gandriyko/deckchair.git` (SSH host alias).

## Rules

- One file, five dependencies: `mcp<2` (`mcp` 2.x renamed FastMCP), `pyobjc-framework-Quartz`,
  `pyobjc-framework-Vision`, `pyobjc-framework-ScreenCaptureKit` and `pyobjc-framework-ApplicationServices`
  (Accessibility, for the background `app_*` tools), declared inline (PEP 723) and run with `uv run --script`. No `pyproject.toml`, no pyautogui, no Pillow.
  `server.py.lock` and `check.py.lock` pin every package version (`uv run --script` reads them). After a
  dependency change run `uv lock --script server.py` and `uv lock --script check.py`; to take updates, add
  `--upgrade`, then audit the new versions: `uv export --script server.py --no-header -q > /tmp/req.txt` and
  `uvx pip-audit -r /tmp/req.txt --disable-pip`. Commit the lock files.
  Video encoding calls the `ffmpeg` / `ffprobe` binaries, Hebrew OCR the `tesseract` binary (Homebrew,
  found by `_homebrew_tool`); everything else works without them. Tesseract models (`heb`, `eng`,
  tessdata_fast) download once to `~/.deckchair/tessdata`.
- After every change run `uv run --script check.py`. It takes the lock: stop a session that uses
  Deckchair first. Then the user reconnects the server in `/mcp`. Reconnect runs the new code but keeps
  the old tool schemas and descriptions: new or changed parameters appear only in a new session
  (`/exit`, then `claude --continue`). A newly added server also needs a new session.
- Every new tool or changed tool behaviour goes into `README.md` (Tools table) and
  `skills/deckchair/SKILL.md` in the same commit.
- Every action tool calls `_check_abort()` first (fail-safe + lock) and returns `_after_action()`.
  `type_text` checks before each character.
- Every tool that acts gets `@_logged` under `@mcp.tool()` (the action log). Tools that only look
  (`screenshot`, `zoom`, `find_text`) don't. `check.py` writes its own calls to the real log too.

## Gotchas (each one cost a debugging round)

- **RDP keyboard.** Windows App reads the key code, not the Unicode string, and checks modifier
  state through the HID system state and the left/right device bits. Keep all three: events from
  `EVENT_SOURCE` (`kCGEventSourceStateHIDSystemState`), modifiers as `kCGEventFlagsChanged` with
  `NX_DEVICEL*KEYMASK` bits in `MODIFIERS`, and a real key code plus the Unicode string per character.
- **Non-ASCII in RDP.** Key codes can't carry Cyrillic, so `type_text` pastes through the clipboard.
  Windows App syncs the Mac clipboard to the remote side only when it becomes the active app: without
  the Finder-and-back switch every paste repeats the first text, even 2 s later. The remote fetches the
  data on paste, asynchronously: restore the clipboard 1 s after `ctrl+v`, and use one paste per call
  (several quick pastes arrive out of order).
- **Front app is stale without a run loop.** `NSWorkspace.frontmostApplication()` keeps returning the
  app that was in front at the first call: `_frontmost_app()` spins the run loop 10 ms first.
- **Vision.** `VNImageRequestHandler.initWithCGImage_options_` needs `None`, not `{}` ("key does not
  exist"). No Hebrew model (`supportedRecognitionLanguagesAndReturnError_` lists the languages). The very
  first OCR call on a Mac took 34 s; later calls take 90–230 ms.
- **Hebrew OCR.** Vision reads no Hebrew and garbles digits in Hebrew lines. Tesseract `eng+heb` read
  Hebrew 100% on rendered lines; `heb+eng` dropped leading digits ("1100 - <Hebrew>" -> "0 - ..."), so
  English goes first. `-c tessedit_create_tsv=1`, not the `tsv` config: that file lives in Homebrew's
  `tessdata/configs`, not in `~/.deckchair/tessdata`. Tesseract runs only with `find_text(hebrew=True)`:
  the agent decides from the screenshot, because Vision gives no signal (nothing for a Hebrew-only line,
  confidence 1.0 for a garbled `Total <Hebrew> ILS <amount>`). `_merge_hebrew` keeps a Tesseract line only
  if it has Hebrew, dropping the Vision lines it overlaps. Tesseract runs per tile in 8 parallel processes with `OMP_THREAD_LIMIT=1` (full screen: 9.9 s
  in sequence, 2.4 s parallel; one whole-screen pass: 5.9 s and fewer lines).
- **Tool output.** Tools are `@mcp.tool(structured_output=False)` (needs `mcp>=1.10`): a return type of
  `Image | str` otherwise fails pydantic output-schema generation at import, and plain text beats the
  `{"result": ...}` wrapper. Acting tools take `screenshot: bool = True`; inside them the name shadows
  the `screenshot` tool, so they call `_after_action(screenshot)` / `_finish(screenshot)`, never `screenshot()`.
- **pyautogui-style modifiers fail.** A modifier key-down without flags on the event never reaches
  `cmd+tab` / `cmd+space`.
- **Capture API.** ScreenCaptureKit (`SCScreenshotManager`, ~37 ms with pixels read; ~200 ms the first
  time in a process), falling back to the deprecated `CGWindowListCreateImage` (~30 ms with pixels; it
  returns in 12 ms and renders lazily). SCK is async: `_sck_wait` waits on a `threading.Event`, the
  handler runs on a background queue. `SCShareableContent` (~50 ms) is cached per display.
- **Screenshot stall.** While another live process of the same Python binary has captured the screen,
  SCK doesn't answer at all and `CGWindowListCreateImage` waits 30 s (`CGDisplayCreateImage` fails after
  5 s). The lock prevents it between Deckchair processes; stop the session's server before running
  `check.py` or a test script. `screencapture` (the CLI) is not affected; only video uses it.
- **Password managers (`PASSWORD_MANAGERS` -> `BLOCKED_APPS`).** Captures hide them: SCK `excludingApplications` (the cached content refetches
  when the blocked PIDs on screen change), the fallback `CGWindowListCreateImageFromArray` without its windows.
  `save_screenshot` uses the same capture for that reason. `screencapture` can't hide a window: recording refuses.
- **Coordinates are screenshot pixels.** A screenshot is the display in points, shrunk to
  `SCREENSHOT_MAX_EDGE` (1568) on the long edge: Claude Code shrinks wider images before the model sees
  them (a 2304 px screenshot showed at 2000, every click missed by 15%). `_points_per_pixel()` scales
  back: `_post_mouse` multiplies and adds the selected display's origin (negative x left of the main),
  `_mouse_position` reverses it, `_capture_native` returns native pixels per screenshot pixel for crops.
  `CGWarpMouseCursorPosition` and `_mouse_global` stay in global points.
- **OCR needs small tiles of large text.** Vision shrinks a big image and loses small text: on a
  3840x2160 pt display the full screen gave 9 lines, its lower half 70. `find_text` runs on ~400 px tiles
  (40 px overlap), each upscaled to at least 4 native pixels per screenshot pixel (a 6 px Dock tooltip was
  found only upscaled), and grown to 1:8 if thin (a 1568x40 strip gave nothing). Longest lines win over
  tile-edge fragments; lines centred outside the request are dropped. Full screen: 360 lines in ~1.8 s.
  `minimumTextHeight` is already 0 by default; changing it doesn't help.
- **Displays.** `_displays()` puts the main display first; `screencapture -D` numbers them the same way
  (checked with a 5K main display and the built-in one). The fail-safe checks the top-left corner of every display.
- **Scroll in RDP.** One `kCGScrollEventUnitLine` event per wheel tick from `EVENT_SOURCE`: 10 ticks
  move an RDP grid ~160 px. pyautogui's scroll moved it ~16 px.
- **Video frames.** `screencapture -v` writes a frame only when the screen changes (variable rate,
  120 Hz time base). Normalise to `fps=15` before `mpdecimate`, or `setpts` plays it at the wrong speed.
  Never drop `max=2` from `mpdecimate`: without it still frames vanish and toasts only flash. The video
  rules come from the `browser-qa` skill (`~/.claude/skills/browser-qa/SKILL.md`, section 6).
- **Focus.** A terminal multiplexer (Herdr) can take focus after file edits; the agent re-activates
  the target app with `activate_app` before acting.
- **Overlay.** An AppKit window needs the main thread and a run loop; the MCP server has neither, so the panel
  is a child process (`server.py --overlay`) fed JSON lines on stdin. `busy` and `hide` wait for an ack (the
  seq on stdout): the panel must ignore mouse events before the action posts a click, or the click lands on
  it and turns it off. Captures exclude its PID (`_overlay_pids`), like the password managers.
- **Background `app_*` tools.** Checked with TextEdit behind another app: Accessibility `AXValue` and
  `CGEventPostToPid` keys work without activating it; `screencapture -l <window id>` captures its window behind
  others. What doesn't: `CGEventPostToPid` mouse events are ignored; `AXPress` on a menu item of an inactive
  app returns success and does nothing; `AXPress` on a window button works but brings the app to the front. So
  there is no `app_click` / `app_menu`. Inside RDP Accessibility sees one picture: the tools refuse RDP apps.
