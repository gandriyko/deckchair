# Safety

Deckchair acts on your real screen with your real mouse and keyboard. There is no sandbox and no undo.

## Stop the agent

Push the mouse into the top-left corner of any display. Every action refuses with `ABORTED BY USER`, and the agent stops and asks. Hold the mouse there until the agent stops.

Deckchair checks before every action and before every typed character. Only the top-left corner counts: moving the mouse stops nothing, and the other corners stay free for hot corners.

## See what it does

Ask the agent to show the panel (the `overlay_panel` tool), or set `DECKCHAIR_OVERLAY=1`, to see each action in a panel in the bottom-right corner of the main display, in plain words: "Click at 700, 330", "Type: SELECT …", "Press Cmd+Enter", "Open Siesta". The last 5 actions stay listed, the newest at the bottom, so quick steps stay readable. The action in progress is orange, finished ones are grey. When no new action comes for 2 s, the panel stays and its bottom line says "Waiting for the next action…". It hides 30 s after the last action; the next action shows it again. Off by default.

- It never takes focus: keys still go to the front app.
- During an action, clicks pass through it to the app below. Between actions, a click on it hides it until the agent shows it again.
- Screenshots, `zoom` and `find_text` leave it out, so the agent never sees it. It hides while a screen recording runs: the `screencapture` CLI can't leave a window out.

## One driver at a time

The first tool call takes a lock: `$TMPDIR/deckchair.lock`, holding the PID. Another session gets an error naming that PID. The lock goes away when the session exits.

## Action log

Every acting call (click, type, key, scroll, drag, app switch, wait, files, recording) goes to `~/.deckchair/actions-YYYY-MM-DD.jsonl`: one JSON line per call, one file per day. Each line has the time, process, tool, arguments, front app and result or error.

- Typed text is in the log.
- Looking (`screenshot`, `zoom`, `find_text`) is not logged.
- Appending costs ~50 µs, whatever the file size.

## App allowlist

Set `DECKCHAIR_APPS` to the apps the agent may act in: names or bundle ids, comma-separated. Unset, every app is allowed. See [Add to an agent](../README.md#add-to-an-agent) for the flag.

- `click`, `move`, `drag` and `scroll` check the app whose window lies under each point.
- `key` and `type_text` check the front app, before every character.
- Outside app windows (menu bar, Dock, popup menus) the front app counts.
- Anything else is refused with `NOT ALLOWED`.
- `activate_app`, screenshots and OCR are not limited.

## Password managers

Deckchair never shows, opens or acts in: 1Password, Apple Passwords, Keychain Access, Bitwarden, LastPass, Dashlane, Keeper, NordPass, Proton Pass, Enpass, KeePassXC, Strongbox, MacPass, RoboForm and Secrets. The list is `PASSWORD_MANAGERS` in `server.py`, matched by bundle id or app name.

- Screenshots, `zoom`, `find_text` and `save_screenshot` hide their windows.
- `activate_app` refuses to open them. Clicks, keys and typing refuse to act in them.
- The `screencapture` CLI can't hide a window. So `start_recording` refuses while such a window is on screen, and a recording is deleted if one appears during it.

## Your part

- **Approve per call.** Deckchair does not ask before touching an app. Without an allowlist, approve its tools per call, not "always", until you trust the workflow.
- **Screenshots go to the model.** Close what the agent should not see.
- **Sign in yourself.** The agent never types passwords. Log in to RDP and apps before handing over.
