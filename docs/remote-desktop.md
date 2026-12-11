# Remote Desktop (Windows App)

Deckchair sends real key codes, left/right modifier bits and HID-state events, so RDP clients see a physical keyboard.

| Works in RDP | Limits |
|---|---|
| Clicks, menus, drop-downs, scroll | |
| OCR of English, Ukrainian, Russian, Hebrew and digits | Hebrew needs `hebrew=True` and Tesseract: see [Hebrew OCR](hebrew-ocr.md) |
| Text with capitals and symbols | |
| Cyrillic and other non-ASCII text | ~2 s per `type_text` call; the window flicks to Finder and back once |
| `shift`, `ctrl`, `alt`, `cmd` combos | |

## Non-ASCII text

The RDP client sends key codes only, so non-ASCII text can't be typed. `type_text` pastes it instead:

1. It puts the whole text on the clipboard.
2. It switches to Finder and back. Windows App syncs the clipboard to the remote side only when it becomes active.
3. It presses `ctrl+v`.
4. It restores your clipboard. The remote clipboard keeps the pasted text.
