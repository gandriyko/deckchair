<div align="center">

# <img src="assets/icon.svg" width="48" align="absmiddle" alt="Deckchair icon"> Deckchair

**Let an AI agent drive your Mac while you lie back.**

Mouse · Keyboard · Screenshots · Screen recording · RDP

A single-file MCP server that gives an AI agent (Claude Code, Codex or any MCP client) eyes and hands on the macOS desktop, including apps inside a Remote Desktop session.

[![Python](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![MCP](https://img.shields.io/badge/MCP-stdio-black)](https://modelcontextprotocol.io)
[![uv](https://img.shields.io/badge/run_with-uv-DE5FE9)](https://docs.astral.sh/uv/)
[![Platform](https://img.shields.io/badge/platform-macOS-lightgrey?logo=apple)](#install)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

## Why Deckchair

- 🖥️ **The whole desktop, not just a browser.** Native apps, Electron, and Windows apps inside Microsoft Windows App (RDP).
- 🔌 **Any agent, any plan.** A plain stdio MCP server: no built-in computer use needed.
- 👀 **Every action shows its result.** Each click, key and scroll returns a fresh screenshot.
- 🔎 **Reads the screen exactly.** OCR returns text and its position, so numbers aren't guessed from pixels.
- 🪧 **See what it does, on request.** Turn on a panel above every window that names each action: "Click at 700, 330", "Press Cmd+Enter".
- 🛑 **You can always stop it.** Push the mouse into the top-left screen corner and every action aborts.
- 🪶 **One file.** `server.py`, run by `uv`.

## Install

1. Install [uv](https://docs.astral.sh/uv/) and get the code:

   ```sh
   brew install uv
   git clone git@github.com:gandriyko/deckchair.git ~/Projects/deckchair
   uv sync --script ~/Projects/deckchair/server.py   # download the dependencies once
   ```

2. Optional Homebrew tools:

   ```sh
   brew install ffmpeg      # MP4 screen recordings; without it you get the raw .mov
   brew install tesseract   # Hebrew OCR; see docs/hebrew-ocr.md
   ```

3. [Add the server to your agent](#add-to-an-agent).
4. [Grant the macOS permissions](#macos-permissions).

## Add to an agent

Every agent runs the same command: `uv run --script ~/Projects/deckchair/server.py`.

### Claude Code

```sh
claude mcp add -s user deckchair -- uv run --script ~/Projects/deckchair/server.py
claude mcp get deckchair      # should say Connected
ln -s ~/Projects/deckchair/skills/deckchair ~/.claude/skills/deckchair   # the agent skill
```

`-s user` makes the server available in every project. The tools appear in a new session: `/exit`, then `claude --continue`.

### Codex

```sh
codex mcp add deckchair -- uv run --script ~/Projects/deckchair/server.py
codex mcp list                # shows deckchair
ln -s ~/Projects/deckchair/skills/deckchair ~/.agents/skills/deckchair   # the agent skill
```

The command writes this to `~/.codex/config.toml`; you can also add it by hand:

```toml
[mcp_servers.deckchair]
command = "uv"
args = ["run", "--script", "/Users/you/Projects/deckchair/server.py"]
```

Start a new Codex session to see the tools.

### Other MCP clients

Add a stdio server with command `uv` and arguments `run --script /Users/you/Projects/deckchair/server.py`. Give the skill in [`skills/deckchair/SKILL.md`](skills/deckchair/SKILL.md) to the agent: it teaches it to look first, check every result, stop on abort and confirm before anything irreversible.

### Limit the apps

Set `DECKCHAIR_APPS` to the apps the agent may act in. Anything else is refused. Details: [Safety](docs/safety.md#app-allowlist).

```sh
claude mcp add -s user deckchair -e DECKCHAIR_APPS="Windows App,Sublime Text" -- uv run --script ~/Projects/deckchair/server.py
codex mcp add --env DECKCHAIR_APPS="Windows App,Sublime Text" deckchair -- uv run --script ~/Projects/deckchair/server.py
```

### Show the actions on screen

The panel is off by default. Ask the agent to show or hide it (the `overlay_panel` tool), or set `DECKCHAIR_OVERLAY=1` to have it on from the start. Between actions the panel stays and says "Waiting for the next action…"; it hides after 30 s without one. A click on the panel hides it. Details: [Safety](docs/safety.md#see-what-it-does).

```sh
claude mcp add -s user deckchair -e DECKCHAIR_OVERLAY=1 -- uv run --script ~/Projects/deckchair/server.py
codex mcp add --env DECKCHAIR_OVERLAY=1 deckchair -- uv run --script ~/Projects/deckchair/server.py
```

## macOS permissions

macOS grants Accessibility (mouse, keyboard) and Screen Recording (screenshots, video) to the terminal app that runs the agent: Terminal, iTerm, Ghostty, kitty, Herdr Core. Run the helper in that app:

```sh
~/Projects/deckchair/permissions.sh            # open System Settings at each missing permission, then check
~/Projects/deckchair/permissions.sh --check    # check only: OK / MISSING, exit 0 when both are granted
~/Projects/deckchair/permissions.sh --app kitty   # name the app if detection is wrong
```

After a grant, quit and reopen the app. Under Herdr, the app is **Herdr Core**, not Ghostty. If Claude Code moved the session to its background daemon, no terminal's permissions apply: the helper says so; exit and resume the session from the terminal.

By hand: **System Settings → Privacy & Security**, turn the app on in **Accessibility** and in **Screen Recording**.

## Tools

| Tool | What it does |
|---|---|
| `screenshot` | Screenshot of the selected display; image pixels equal click coordinates |
| `zoom` | A region at the display's native resolution, to read small text and digits |
| `find_text` | OCR (Apple Vision): text lines with click points; find a label and click it, read exact numbers. `hebrew=True` adds Tesseract for Hebrew lines |
| `activate_app` | Bring an app to the front by name or bundle id: a running one first (also a bare binary without a bundle id), else launch it |
| `list_apps` | The running apps (front, hidden), or `installed=True` the apps in `/Applications`; `query` filters |
| `click` | Left, right or middle click; `clicks=2` for a double click; `modifiers="shift"` / `"cmd"` / `"ctrl"` held during it |
| `list_displays` / `use_display` | The connected displays; pick the one all other tools work on |
| `move` | Move the mouse (hover); a drag while `mouse_down` holds a button |
| `cursor_position` | Where the mouse is, in screenshot coordinates |
| `drag` | Drag in a straight line; `button` left / right / middle, `modifiers="alt"` held during it |
| `mouse_down` / `mouse_up` | Hold a button (with modifiers) and release it: drags along any path, long presses |
| `scroll` | Scroll by wheel ticks: `amount` up / down, `horizontal` right / left, `modifiers="cmd"` held |
| `type_text` | Type text into the focused field |
| `key` | A key or combo: `enter`, `cmd+tab`, `shift+home`, `ctrl+alt+delete`; `hold=2` keeps it down 2 s (up to 30, no autorepeat) |
| `wait` | Wait up to 30 s without acting, then a screenshot |
| `app_screenshot` | One app's front window, also behind other windows, without bringing it forward |
| `app_set_text` | Fill a field of an app in the background (Accessibility), by label or the focused field; refuses password fields |
| `app_type` | Type into an app's focused field in the background: the user keeps the keyboard and the front window |
| `batch` | Up to 50 actions in one call, one screenshot at the end; checks all first, stops at the first failure |
| `read_clipboard` / `write_clipboard` | Read or set the clipboard text; refuses a secret a password manager copied |
| `save_screenshot` | Save a full-resolution `.png` / `.jpg` to a file |
| `overlay_panel` | Show or hide the panel that names each action for the user, in the bottom-right corner |
| `start_recording` / `stop_recording` | Record the screen or a region to an `.mp4`, clicks shown; returns a contact sheet |

Every acting tool returns a screenshot of the result (~2k tokens). Pass `screenshot=False` to get `ok` instead, for chain steps whose result needn't be seen.

Screenshots are at most 1568 px on the long edge. The agent clicks in screenshot pixels and Deckchair scales them to the screen, on any display size.

## More

- [Safety](docs/safety.md): fail-safe, lock, action log, app allowlist, password managers.
- [Screen videos](docs/screen-videos.md): how recordings are made watchable.
- [Remote Desktop](docs/remote-desktop.md): what works in Windows App, and how non-ASCII text gets there.
- [Hebrew OCR](docs/hebrew-ocr.md): why Vision needs Tesseract for Hebrew, with accuracy figures.

## Development

```sh
uv run --script check.py        # key table, screenshot size and speed, fail-safe, lock, files
```

`check.py` takes the lock too: stop any session that uses Deckchair first. Project rules for agents are in [`CLAUDE.md`](CLAUDE.md).

## License

[MIT](LICENSE)
