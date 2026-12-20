# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=1.30,<2", "pyobjc-framework-Quartz", "pyobjc-framework-Vision", "pyobjc-framework-ScreenCaptureKit", "pyobjc-framework-ApplicationServices"]
# ///
import asyncio
import json
import string
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import AppKit
import Foundation
import Quartz
import Vision
import server

server._acquire_lock()
second = subprocess.run(
    [sys.executable, "-c", "import server; server._acquire_lock()"],
    cwd=Path(__file__).parent,
    capture_output=True,
    text=True,
)
assert second.returncode != 0 and "already in use" in second.stderr, second.stderr
print("lock: a second process is refused")

original_clipboard = server._save_clipboard()
subprocess.run(["pbcopy"], input="clipboard check ✓".encode(), check=True)
saved = server._save_clipboard()
subprocess.run(["pbcopy"], input=b"overwritten", check=True)
server._restore_clipboard(saved)
restored = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout
server._restore_clipboard(original_clipboard)
assert restored == "clipboard check ✓", restored
server.write_clipboard("write_clipboard ✓ тест")
assert server.read_clipboard() == "write_clipboard ✓ тест", server.read_clipboard()
board = AppKit.NSPasteboard.generalPasteboard()
board.clearContents()
board.setString_forType_("a secret", AppKit.NSPasteboardTypeString)
board.setString_forType_("", "org.nspasteboard.ConcealedType")
try:
    server.read_clipboard()
    raise AssertionError("read_clipboard read a concealed item")
except PermissionError:
    pass
server._restore_clipboard(original_clipboard)
print("clipboard: saved and restored; write_clipboard / read_clipboard round trip; a concealed item is refused")

def render(text: str, font_px: float = 10, scale: int = 2):
    attributes = {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_(font_px)}
    attributed = Foundation.NSAttributedString.alloc().initWithString_attributes_(text, attributes)
    width, height = int(attributed.size().width) + 16, int(attributed.size().height) + 10
    rep = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, width * scale, height * scale, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0
    )
    rep.setSize_((width, height))
    AppKit.NSGraphicsContext.saveGraphicsState()
    AppKit.NSGraphicsContext.setCurrentContext_(AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
    AppKit.NSColor.whiteColor().set()
    AppKit.NSRectFill(((0, 0), (width, height)))
    attributed.drawAtPoint_((8, 5))
    AppKit.NSGraphicsContext.restoreGraphicsState()
    return rep.CGImage(), [0, 0, width, height]


if server._homebrew_tool("tesseract"):
    hebrew_line = "עו\"ש בנק הפועלים ILS 2,151,051.55"
    hebrew_image, hebrew_tile = render(hebrew_line)
    upscaled = server._upscale(hebrew_image, 2)
    tesseract_lines = [line for box, line, point in server._tesseract_tile(upscaled, hebrew_tile, None)]
    vision_lines = [line for box, line, point in server._ocr_tile(upscaled, hebrew_tile, None)]
    assert "בנק הפועלים" in " ".join(tesseract_lines), tesseract_lines
    assert "2,151,051.55" in " ".join(tesseract_lines), tesseract_lines
    assert "בנק" not in " ".join(vision_lines), vision_lines
    found = server._tesseract_tile(upscaled, hebrew_tile, "הפועלים")
    assert found and server._inside(server._centre(found[0][2]), hebrew_tile), found

    page_image, page_tile = render("Trial Balance 383,682.71\n" + hebrew_line)
    page_image = server._upscale(page_image, 2)
    merged = server._merge_hebrew(
        server._dedupe(server._ocr_tile(page_image, page_tile, None), page_tile),
        server._dedupe(server._tesseract_tile(page_image, page_tile, None), page_tile),
    )
    merged_lines = [line for box, line, point in merged]
    assert len(merged_lines) == 2, merged_lines
    assert merged_lines[0] == "Trial Balance 383,682.71", merged_lines
    assert "בנק הפועלים" in merged_lines[1] and "2,151,051.55" in merged_lines[1], merged_lines
    print(f"hebrew: merged {merged_lines}; Vision alone gave {vision_lines} for the Hebrew line")
else:
    print("hebrew: skipped, brew install tesseract")

for char in string.ascii_letters + string.digits + string.punctuation + " \n\t":
    assert server._char_key(char) is not None, f"no keycode for {char!r}"
assert server._char_key("П") is None

server._capture_jpeg()
start = time.perf_counter()
jpeg = server._capture_jpeg()
elapsed_ms = (time.perf_counter() - start) * 1000
source = Quartz.CGImageSourceCreateWithData(jpeg, None)
image = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
size = (Quartz.CGImageGetWidth(image), Quartz.CGImageGetHeight(image))
assert size == server._screen_size(), (size, server._screen_size())
main_api = server.last_capture_api[0]
assert main_api == "ScreenCaptureKit", main_api
legacy_image = server._capture_legacy()
assert Quartz.CGImageGetWidth(legacy_image) == Quartz.CGImageGetWidth(server._capture_native()[0])
working_sck = server._capture_sck


def broken_sck(display_id):
    raise TimeoutError("simulated ScreenCaptureKit failure")


server._capture_sck = broken_sck
fallback_image, _ = server._capture_native()
assert server.last_capture_api[0] == "CGWindowListCreateImage", server.last_capture_api
server._capture_sck = working_sck
print(f"screenshot {size[0]}x{size[1]}, {len(jpeg) // 1024} KB, {elapsed_ms:.0f} ms via {main_api}; "
      f"a failing ScreenCaptureKit falls back to {server.last_capture_api[0]} at the same size")

# apps without a bundle id (a bare binary started from a terminal): lookups go by NSRunningApplication and name
finder = [server._find_running_app(name) for name in ("Finder", "com.apple.finder")]
assert all(finder) and finder[0].processIdentifier() == finder[1].processIdentifier(), finder
assert server._find_running_app("no such app, deckchair check") is None
real_workspace = server.AppKit.NSWorkspace
fakes = [type("App", (), {"activationPolicy": lambda self: 0, "bundleIdentifier": lambda self, b=b: b,
                          "localizedName": lambda self, n=n: n, "processIdentifier": lambda self, p=p: p})()
         for n, b, p in [("Siesta", "dev.siesta", 1), ("siesta", None, 2), ("SIESTA", None, 3)]]
server.AppKit.NSWorkspace = type("Workspace", (), {"sharedWorkspace": staticmethod(
    lambda: type("Shared", (), {"runningApplications": lambda self: fakes})())})
try:
    assert server._find_running_app("siesta").processIdentifier() == 2  # several match: the exact name wins
    try:
        server._find_running_app("Siesta ")  # nothing exact
    except RuntimeError:
        raise AssertionError("no match should be None, not an error")
    try:
        server._find_running_app("sIeStA")
        raise AssertionError("several apps without an exact match should refuse")
    except RuntimeError as error:
        assert "PID 3" in str(error), error
finally:
    server.AppKit.NSWorkspace = real_workspace
real_front = server._front_app
server._front_app = lambda: type("Bare", (), {"bundleIdentifier": lambda self: None, "localizedName": lambda self: "bare"})()
assert server._frontmost_app() == "bare", server._frontmost_app()
server._front_app = real_front
print("apps: found by name or bundle id; an app without a bundle id is named by its process name")


def log_entries() -> list[dict]:
    if not server._log_path().exists():
        return []
    return [json.loads(line) for line in server._log_path().read_text(encoding="utf-8").splitlines()]


log_start = len(log_entries())
original = server._mouse_global()
width, height = server._screen_size()
bounds = server._display_bounds()
left, top = bounds.origin.x, bounds.origin.y
right, bottom = left + bounds.size.width - 1, top + bounds.size.height - 1
Quartz.CGWarpMouseCursorPosition((left, top))
for name, call in {
    "click": lambda: server.click(700, 500),
    "type_text": lambda: server.type_text("x"),
    "key": lambda: server.key("esc"),
}.items():
    try:
        call()
        raise AssertionError(f"{name} not aborted in the top-left corner")
    except server.AbortedByUser:
        pass
origins = [Quartz.CGDisplayBounds(display).origin for display in server._displays()]
for corner in [(right, top), (left, bottom), (right, bottom)]:
    if any(abs(corner[0] - o.x) <= server.CORNER_TOLERANCE + 1 and abs(corner[1] - o.y) <= server.CORNER_TOLERANCE + 1 for o in origins):
        continue  # the top-left corner of a neighbouring display
    Quartz.CGWarpMouseCursorPosition(corner)
    server._check_abort()  # the other corners don't abort
Quartz.CGWarpMouseCursorPosition(original)
print("fail-safe: the top-left corner aborts, the other corners don't")

# key(hold=...): keys stay down for the hold, and a fail-safe abort mid-hold still releases every key
real_post_key, real_check_abort = server._post_key, server._check_abort
posted = []
server._post_key = lambda keycode, is_down, flags, char=None: posted.append((keycode, is_down))
started = time.monotonic()
server._press(123, [server.MODIFIERS["shift"]], hold=0.3)
assert time.monotonic() - started >= 0.3, "hold released early"
assert posted == [(56, True), (123, True), (123, False), (56, False)], posted
posted.clear()
server._check_abort = lambda: (_ for _ in ()).throw(server.AbortedByUser("test"))
try:
    server._press(123, [server.MODIFIERS["shift"]], hold=5)
    raise AssertionError("hold not aborted")
except server.AbortedByUser:
    pass
assert posted == [(56, True), (123, True), (123, False), (56, False)], posted
server._post_key, server._check_abort = real_post_key, real_check_abort
print("key hold: keys stay down, an abort mid-hold releases them")

# _move_to and an immediate read: move() waits ~0.5 s for its screenshot, and a hand on the trackpad moves the
# cursor meanwhile
server._move_to(width // 2, height // 2)
local_x, local_y = server._mouse_position()
global_x, global_y = server._mouse_global()
scale = server._points_per_pixel()
assert abs(local_x - width // 2) <= 1 and abs(local_y - height // 2) <= 1, (local_x, local_y)
assert abs(global_x - (left + width // 2 * scale)) <= 1, (global_x, left, scale)
# moving the mouse doesn't abort
server._check_abort()
Quartz.CGWarpMouseCursorPosition((global_x + 100, global_y + 100))
server._check_abort()
print("fail-safe: moving the mouse doesn't abort")
Quartz.CGWarpMouseCursorPosition(original)
print(f"coordinates: {int(bounds.size.width)}x{int(bounds.size.height)} pt display, {scale:.3f} pt per "
      f"screenshot pixel; move({width // 2}, {height // 2}) lands at ({global_x:.0f}, {global_y:.0f}) pt")

start = time.perf_counter()
server.wait(0.5)
waited = time.perf_counter() - start
assert waited >= 0.5, waited
new_entries = log_entries()[log_start:]
aborted = [entry for entry in new_entries if "ABORTED BY USER" in entry.get("error", "")]
assert len(aborted) == 3, len(aborted)
last = new_entries[-1]
assert last["tool"] == "wait" and last["args"] == {"seconds": 0.5} and last["result"] == "ok", last
assert {"time", "pid", "app"} <= last.keys(), last
print(f"wait: {waited:.1f} s; log: {len(aborted)} aborted calls and the wait in {server._log_path()}")

# the fail-safe stops a long wait at once: an abort 0.3 s in ends wait(10) within ~0.4 s
real_check_abort = server._check_abort
abort_at = time.monotonic() + 0.3
server._check_abort = lambda: (_ for _ in ()).throw(server.AbortedByUser("test")) if time.monotonic() > abort_at else None
start = time.perf_counter()
try:
    server.wait(10, screenshot=False)
    raise AssertionError("wait not aborted")
except server.AbortedByUser:
    pass
server._check_abort = real_check_abort
waited = time.perf_counter() - start
assert waited < 1, waited
print(f"wait: an abort mid-wait stops it after {waited:.1f} s")

tools = {tool.name: tool.inputSchema for tool in asyncio.run(server.mcp.list_tools())}
assert set(tools["click"]["properties"]) == {"x", "y", "button", "clicks", "modifiers", "screenshot"}, tools["click"]
quiet = asyncio.run(server.mcp.call_tool("move", {"x": width // 2, "y": height // 2, "screenshot": False}))
loud = asyncio.run(server.mcp.call_tool("move", {"x": width // 2, "y": height // 2}))
quiet_types = [content.type for content in (quiet[0] if isinstance(quiet, tuple) else quiet)]
loud_types = [content.type for content in (loud[0] if isinstance(loud, tuple) else loud)]
assert quiet_types == ["text"] and loud_types == ["image"], (quiet_types, loud_types)
print("screenshot=False: an action returns 'ok' text instead of an image")
assert tools["wait"]["required"] == ["seconds"], tools["wait"]
print(f"schema: {len(tools)} tools, logged wrappers keep their parameters")
assert {"mouse_down", "mouse_up", "batch", "read_clipboard", "write_clipboard", "list_apps", "cursor_position",
        "app_screenshot", "app_set_text", "app_type"} <= set(tools)
assert {"button", "modifiers"} <= set(tools["drag"]["properties"]), tools["drag"]
assert {"horizontal", "modifiers"} <= set(tools["scroll"]["properties"]), tools["scroll"]

# mouse_down / move / mouse_up: modifiers held around the press, drag events in between, released at the end;
# a fail-safe abort releases a held button. Events are recorded, not posted: nothing on screen is clicked.
real_post_mouse, real_post_key, real_check_abort = server._post_mouse, server._post_key, server._check_abort
events = []
server._post_mouse = lambda event_type, x, y, button, click_state=1, flags=0: events.append((event_type, flags))
server._post_key = lambda keycode, is_down, flags, char=None: events.append(("key", keycode, is_down))
real_mouse_position = server._mouse_position
server._mouse_position = lambda: (width // 2, height // 2)
alt = server.MODIFIERS["alt"]
server.mouse_down(width // 2, height // 2, modifiers="alt", screenshot=False)
try:
    server.click(width // 2, height // 2, screenshot=False)
    raise AssertionError("click while a button is held")
except RuntimeError:
    pass
server.move(width // 2 + 50, height // 2, screenshot=False)
server.mouse_up(screenshot=False)
events = [event for event in events if event[0] != Quartz.kCGEventMouseMoved]  # the move to the press point
kinds = [event[0] for event in events]
assert events[0] == ("key", alt[0], True) and events[-1] == ("key", alt[0], False), events
assert kinds.count(Quartz.kCGEventLeftMouseDown) == 1 and kinds.count(Quartz.kCGEventLeftMouseUp) == 1, kinds
assert kinds.count(Quartz.kCGEventLeftMouseDragged) >= 20, kinds
assert all(event[1] & alt[1] for event in events if event[0] != "key"), events
assert not server.held_mouse
events.clear()
server.drag(10, 10, 60, 10, button="right", modifiers="shift", screenshot=False)
kinds = [event[0] for event in events]
assert Quartz.kCGEventRightMouseDown in kinds and Quartz.kCGEventRightMouseDragged in kinds, kinds
assert kinds[-2] == Quartz.kCGEventRightMouseUp and events[-1] == ("key", 56, False), events
server.mouse_down(10, 10, screenshot=False)
events.clear()
server._check_abort = lambda: (server._release_held_mouse(), (_ for _ in ()).throw(server.AbortedByUser("test")))[1]
try:
    server.move(20, 20, screenshot=False)
except server.AbortedByUser:
    pass
assert not server.held_mouse and [event[0] for event in events] == [Quartz.kCGEventLeftMouseUp], events
server._check_abort = real_check_abort
events.clear()
for bad in ({"modifiers": "hyper"}, {"button": "side"}):
    try:
        server.click(10, 10, screenshot=False, **bad)
        raise AssertionError(f"click accepted {bad}")
    except ValueError:
        pass
assert not events, events

# scroll: horizontal > 0 scrolls right (wheel 2 negative), modifiers on the wheel events
real_event_post = Quartz.CGEventPost
wheels = []
Quartz.CGEventPost = lambda tap, event: wheels.append((
    Quartz.CGEventGetIntegerValueField(event, Quartz.kCGScrollWheelEventDeltaAxis1),
    Quartz.CGEventGetIntegerValueField(event, Quartz.kCGScrollWheelEventDeltaAxis2),
    Quartz.CGEventGetFlags(event) & Quartz.kCGEventFlagMaskCommand,
))
try:
    server.scroll(10, 10, amount=-1, horizontal=2, modifiers="cmd", screenshot=False)
finally:
    Quartz.CGEventPost = real_event_post
assert [wheel[:2] for wheel in wheels] == [(-1, 0), (0, -1), (0, -1)] and all(wheel[2] for wheel in wheels), wheels

# batch: every action checked before the first runs; the first failure stops the rest
events.clear()
for bad in ([{"action": "nope"}], [{"action": "wait", "seconds": 0, "screenshot": True}], [{"action": "key"}]):
    try:
        server.batch([{"action": "click", "x": 10, "y": 10}, *bad], screenshot=False)
        raise AssertionError(f"batch accepted {bad}")
    except ValueError:
        pass
assert not events, events
try:
    server.batch([{"action": "click", "x": 10, "y": 10}, {"action": "mouse_up"}, {"action": "click", "x": 10, "y": 10}],
                 screenshot=False)
    raise AssertionError("batch went past a failed action")
except RuntimeError as error:
    assert "Action 2 (mouse_up)" in str(error), error
assert [event[0] for event in events].count(Quartz.kCGEventLeftMouseDown) == 1, events
assert server._describe_action("batch", {"actions": [1, 2]}) == "Run 2 actions"
assert server._describe_action("scroll", {"x": 1, "y": 2, "horizontal": -3}) == "Scroll left 3 at 1, 2"
server._post_mouse, server._post_key = real_post_mouse, real_post_key
server._mouse_position = real_mouse_position
print("mouse_down/up, drag button and modifiers, horizontal scroll, batch: events and checks right")

displays = server.list_displays()
assert displays.startswith("0: ") and "main, selected" in displays.splitlines()[0], displays
server.use_display(0)
try:
    server.use_display(len(displays.splitlines()))
    raise AssertionError("use_display accepted a missing display")
except ValueError:
    pass
print(f"displays: {len(displays.splitlines())} ({displays.splitlines()[0]})")

zoomed = server.zoom(100, 100, 300, 200)
source = Quartz.CGImageSourceCreateWithData(zoomed.data, None)
zoomed_image = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
_, scale = server._capture_native()
zoom_size = (Quartz.CGImageGetWidth(zoomed_image), Quartz.CGImageGetHeight(zoomed_image))
assert abs(zoom_size[0] - 300 * scale) <= 2 and abs(zoom_size[1] - 200 * scale) <= 2, (zoom_size, scale)
print(f"zoom: 300x200 region -> {zoom_size[0]}x{zoom_size[1]} px")

previous_app = server._frontmost_app()
server.activate_app("Finder")
assert server._frontmost_app() == "com.apple.finder", server._frontmost_app()
finder = next(window for window in server._on_screen_windows()
              if window["kCGWindowOwnerName"] == "Finder" and window["kCGWindowLayer"] == 0)
frame = finder["kCGWindowBounds"]
scale = server._points_per_pixel()
finder_region = [int((frame["X"] - left) / scale) + 20, int((frame["Y"] - top) / scale) + 20, 200, 100]
def finder_pixels(capture) -> bytes:
    image = capture()
    crop = server._crop(image, Quartz.CGImageGetWidth(image) / width, finder_region)
    return bytes(Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(crop)))
seen = {"sck": finder_pixels(lambda: server._capture_native()[0]), "legacy": finder_pixels(server._capture_legacy)}
real_blocked = server.BLOCKED_APPS
server.BLOCKED_APPS = real_blocked | {"Finder"}
assert finder_pixels(lambda: server._capture_native()[0]) != seen["sck"], "ScreenCaptureKit showed a blocked app"
assert finder_pixels(server._capture_legacy) != seen["legacy"], "CGWindowListCreateImage showed a blocked app"
for name, call in {
    "activate_app": lambda: server.activate_app("Finder", screenshot=False),
    "key": lambda: server.key("esc", screenshot=False),
    "start_recording": lambda: server.start_recording(f"{tempfile.gettempdir()}/blocked.mp4"),
}.items():
    try:
        call()
        raise AssertionError(f"{name} acted on a blocked app")
    except PermissionError:
        pass
server.BLOCKED_APPS = real_blocked
print("blocked apps: hidden from both capture APIs; activate_app, key and start_recording refuse")
server.ALLOWED_APPS = {"Finder"}
server._check_app()  # by name; the menu bar has no app window and counts as the front app
server._check_app((width // 2, 2))
server.ALLOWED_APPS = {"com.example.nothing"}
try:
    server.key("esc", screenshot=False)
    raise AssertionError("key acted in an app outside DECKCHAIR_APPS")
except PermissionError as error:
    assert "Finder (com.apple.finder)" in str(error), error
server.ALLOWED_APPS = set()
print("DECKCHAIR_APPS: the front app by name passes, an app outside the list is refused")
start = time.perf_counter()
menu = server.find_text("Finder", region=[0, 0, width, 40])
ocr_ms = (time.perf_counter() - start) * 1000
assert "at (" in menu, menu
menu_y = int(menu.split("at (")[1].split(",")[1].split(")")[0])
assert menu_y < 40, menu
start = time.perf_counter()
everything = server.find_text()
full_screen_ms = (time.perf_counter() - start) * 1000
if server._homebrew_tool("tesseract"):
    start = time.perf_counter()
    server.find_text(hebrew=True)
    hebrew_ms = (time.perf_counter() - start) * 1000
    print(f"find_text(hebrew=True) on the full screen: {hebrew_ms:.0f} ms")
assert everything.count("\n") >= 5, everything
server.activate_app(previous_app)
assert server._frontmost_app() == previous_app, server._frontmost_app()
assert "Finder (com.apple.finder" in server.list_apps(query="finder"), server.list_apps(query="finder")
assert "TextEdit" in server.list_apps(query="textedit", installed=True)
assert server.cursor_position()[0].isdigit() or server.cursor_position().startswith(("On display", "Outside"))
print(f"activate_app: Finder and back; find_text: menu title found in {ocr_ms:.0f} ms, "
      f"{everything.count(chr(10)) + 1} lines on the full screen in {full_screen_ms:.0f} ms")

with tempfile.TemporaryDirectory() as folder:
    shot = Path(server.save_screenshot(f"{folder}/shots/screen.png"))
    assert shot.stat().st_size > 0
    print(f"save_screenshot: {shot.stat().st_size // 1024} KB")

    video = Path(folder, "video.mp4")
    if server._blocked_pids():
        print("video: SKIPPED, a password manager window is on screen (recordings refuse); close it to test video")
    else:
        wall_start = time.monotonic()
        server.start_recording(str(video), region=[200, 200, 800, 450])
        time.sleep(4)
        glide_start = time.monotonic()
        server.move(600, 400)
        glide_seconds = time.monotonic() - glide_start
        server.move(300, 300)
        time.sleep(1)
        summary = server.stop_recording()
        wall_seconds = time.monotonic() - wall_start
        assert glide_seconds >= server.GLIDE_SECONDS + server.VISIBLE_PAUSE_SECONDS, glide_seconds
        assert not Path(folder, "video.raw.mov").exists(), "raw recording left behind"
        probe = subprocess.run(
            [server._homebrew_tool("ffprobe"), "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", str(video)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        codec, width, height = probe.split(",")
        video_seconds = server._video_seconds(video)
        assert codec == "h264" and int(width) == 1280, probe
        assert video_seconds < wall_seconds * 0.8, (video_seconds, wall_seconds)
        sheet = Path(summary.split("Contact sheet: ")[1].split(" (")[0])
        assert sheet.stat().st_size > 0
        print(
            f"video: {codec} {width}x{height}, {video_seconds:.1f} s from {wall_seconds:.1f} s recorded, "
            f"move while recording {glide_seconds:.1f} s, contact sheet ok"
        )

# background tools: TextEdit, opened behind the front app, gets text by Accessibility and by keys; the front app
# stays in front. Skipped while TextEdit runs: the check must not touch the user's documents.
if AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_("com.apple.TextEdit"):
    print("background tools: SKIPPED, TextEdit is running; quit it to test app_set_text / app_type / app_screenshot")
else:
    with tempfile.TemporaryDirectory() as folder:
        document = Path(folder, "deckchair-check.txt")
        document.write_text("")
        front_before = server._frontmost_app()
        subprocess.run(["open", "-g", "-a", "TextEdit", str(document)], check=True)
        deadline = time.monotonic() + 10
        while True:
            try:
                textedit = server._target_app("TextEdit")
                server._app_window_id(textedit)
                break
            except RuntimeError:
                assert time.monotonic() < deadline, "TextEdit window not found"
                time.sleep(0.1)
        time.sleep(0.5)
        try:
            server.app_set_text("TextEdit", "Рядок AX\n", screenshot=False)
            server.app_type("TextEdit", "keys Q3 = 100%", screenshot=False)
            value = server._ax(server._ax_field(textedit, None), "AXValue")
            # TextEdit capitalises a sentence start
            assert value == "Рядок AX\nKeys Q3 = 100%", repr(value)
            shot = server.app_screenshot("TextEdit")
            assert len(shot.data) > 5000, len(shot.data)
            try:
                server.app_set_text("TextEdit", "x", field="no such label", screenshot=False)
                raise AssertionError("app_set_text matched a missing label")
            except ValueError as error:
                assert "AXTextArea" in str(error), error
            assert server._frontmost_app() == front_before, (server._frontmost_app(), front_before)
        finally:
            textedit.forceTerminate()  # the probe document is unsaved: no save prompt
    print("background tools: app_set_text, app_type and app_screenshot in TextEdit behind the front app, which stays in front")

# overlay: shown during an action and hidden from captures, "Waiting" after OVERLAY_WAITING_SECONDS, gone
# OVERLAY_HIDE_SECONDS after the action, off after a click
def overlay_windows(wait: float = 1) -> list[dict]:
    """The overlay's windows on screen, waiting up to `wait` s for one: the window server lists it a moment late."""
    deadline = time.monotonic() + wait
    while True:
        found = [w for w in server._on_screen_windows() if w["kCGWindowOwnerPID"] in server._overlay_pids()]
        if found or time.monotonic() > deadline:
            return found
        time.sleep(0.05)


def overlay_text() -> str:
    """The text on the overlay: its window alone, read with Vision."""
    jpeg = server._capture_window_jpeg(overlay_windows()[0]["kCGWindowNumber"])
    data = Foundation.NSData.dataWithBytes_length_(jpeg, len(jpeg))
    request = Vision.VNRecognizeTextRequest.alloc().init()
    Vision.VNImageRequestHandler.alloc().initWithData_options_(data, None).performRequests_error_([request], None)
    return "\n".join(line.topCandidates_(1)[0].string() for line in request.results() or [])


if True:  # the overlay is off by default (DECKCHAIR_OVERLAY=1 turns it on): turn it on for the check
    server.overlay["off"] = False
    assert server._describe_action("key", {"keys": "cmd+enter"}) == "Press Cmd+Enter"
    assert server._describe_action("click", {"x": 700, "y": 330}) == "Click at 700, 330"
    server._overlay_busy("click", {"x": 1, "y": 2, "screenshot": False})
    assert overlay_windows(), "overlay not shown during an action"
    server._capture_sck(server.selected_display[0])
    assert server._overlay_pids() <= {app.processID() for app in server.sck_blocked["apps"]}, "overlay in screenshots"
    assert "Waiting" not in overlay_text(), "overlay waiting during an action"
    hide_seconds, server.OVERLAY_HIDE_SECONDS = server.OVERLAY_HIDE_SECONDS, 5  # a shorter check
    server._overlay_send("idle")
    idle_since = time.monotonic()
    while "Waiting" not in (text := overlay_text()):
        assert time.monotonic() - idle_since < server.OVERLAY_HIDE_SECONDS - 1, f"overlay never says it waits: {text}"
        time.sleep(0.1)
    assert "Click at 1, 2" in text, f"the last action is gone while waiting: {text}"
    while overlay_windows(wait=0):
        assert time.monotonic() - idle_since < server.OVERLAY_HIDE_SECONDS + 2, "overlay still shown after OVERLAY_HIDE_SECONDS"
        time.sleep(0.1)
    server.OVERLAY_HIDE_SECONDS = hide_seconds
    server._overlay_send("busy", "Check waiting", ack=True)
    server._overlay_send("idle")
    time.sleep(server.OVERLAY_WAITING_SECONDS + 0.3)
    server._overlay_busy("key", {"keys": "esc"})
    assert "Waiting" not in overlay_text(), "overlay still waiting when the next action runs"
    server._overlay_send("idle")
    time.sleep(server.OVERLAY_CLICKABLE_SECONDS + 0.3)
    frame = overlay_windows()[0]["kCGWindowBounds"]
    point = (frame["X"] + frame["Width"] / 2, frame["Y"] + frame["Height"] / 2)
    for kind in (Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp):
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateMouseEvent(None, kind, point, 0))
        time.sleep(0.05)
    time.sleep(0.5)
    server._overlay_busy("key", {"keys": "esc"})
    assert server.overlay["off"] and not server._overlay_pids(), "a click didn't turn the overlay off"
    server.overlay_panel(True)  # the agent turns it on again after the user's click
    assert overlay_windows(), "overlay_panel(True) didn't show the overlay"
    server.overlay_panel(False)
    time.sleep(0.5)
    assert not server._overlay_pids() and not overlay_windows(wait=0), "overlay_panel(False) left the overlay"
    print("overlay: plain words, shown during actions, hidden from screenshots, \"Waiting\" between actions, gone after OVERLAY_HIDE_SECONDS, a click or overlay_panel(False) turns it off, overlay_panel(True) back on")
print("OK")
