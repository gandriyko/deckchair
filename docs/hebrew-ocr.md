# Hebrew OCR

Apple Vision has no Hebrew model. It skips Hebrew lines and garbles digits next to Hebrew, with full confidence. So Deckchair can't detect Hebrew by itself: the agent sees Hebrew in the screenshot and passes `find_text(..., hebrew=True)`.

With `hebrew=True`, [Tesseract](https://github.com/tesseract-ocr/tesseract) reads the same tiles:

- A line with Hebrew comes from Tesseract and replaces the Vision lines it overlaps.
- Every other line comes from Vision.
- Tesseract runs in 8 parallel processes while Vision works: a full screen takes ~2.5 s instead of ~1.7 s.
- Its fast English and Hebrew models (5 MB) download once to `~/.deckchair/tessdata`.

Install it with `brew install tesseract`. Without it, `hebrew=True` fails and asks you to install it.

## Accuracy

Measured on rendered text, 10 and 13 px, 1x and 2x:

| Line | Vision: digits / Hebrew | Tesseract `eng+heb`: digits / Hebrew |
|---|---|---|
| English only, numbers only | 100% | 100% |
| `Total <Hebrew> ILS <amount>` | 8% / 0% | 100% / 100% |
| `<number> - <Hebrew> ILS <amount>` | 17% / 0% | 75% / 100% |
| `<number> - <Hebrew>` | 8% / 0% | 42% / 100% |

A number right before Hebrew text stays unreliable. Read it with a region around the number alone.
