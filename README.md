# glasses-search

**English** | [한국어](docs/README.ko.md) | [日本語](docs/README.ja.md) | [简体中文](docs/README.zh-CN.md) | [Español](docs/README.es.md) | [Português (Brasil)](docs/README.pt-BR.md)

Read a website’s own page summary on a **32-column, 8-line smart glasses simulator**. Enter a page URL to see the title, summary, source and the date the publisher checked it. The reader runs locally without an AI model.

This experimental MVP runs in a terminal or a desktop window. [DeviceAdapter](glasses/display.py) defines how to send a frame to a display. This version has no hardware or SDK integration.

## Try it offline

Run these commands from the repository root. The client uses the Python standard library and has been tested with Python 3.13. The three [fictional sites](glasses/samples.py) work without a network connection.

```sh
python -B -m glasses --demo library
python -B -m glasses --demo trail
python -B -m glasses --demo museum --size 24x6
```

The library includes a check date. The trail leaves it out, so the display shows `확인일 미상` (date unknown).

To open the desktop simulator, use a Python build with Tk and a graphical display.

```sh
python -B -m glasses
```

The interface is in Korean. Paste a public HTTPS page URL and select **읽기** (Read). **복사** copies the full page or source URL. In the terminal, replace `PAGE_URL` in `python -B -m glasses "PAGE_URL"` with the page address.

- Choose `24x6`, `32x8` (default) or `40x10`. Use **요약** or Page Up/Down to read the full summary, and **출처** or Alt + ←/→ to switch sources independently. **반투명 창** opens a translucent preview. Esc closes it.
- **최근 저장본** reopens the last successful online result from memory without a request. Closing the app clears it. The time shown beside the saved copy is when you retrieved it. A failed read always shows its own error.
- On Windows, **화면 낭독** reads the current screen aloud. **음성 명령** starts one microphone session on demand. Both use local Windows speech components. Recognition requires an installed Korean or US English recognizer. English commands include `next`, `previous`, `next source`, `previous source` and `read`.

## Check public pages

```sh
python -B -m glasses --check https://moatownmap.com/ https://moatownmap.com/qa.html
```

The [checker](glasses/check.py) makes real requests. It prints one JSON line per input in order, including HTTP status, timings in milliseconds and the result. It exits with code 1 if any check fails. To try publishing locally, the museum demo uses a standalone [HTML page](examples/museum/index.html) and [JSON brief](examples/museum/guide.json). Replace `https://museum.example/` in the JSON with your own canonical page URL before publishing.

## How a site publishes a brief

“AI context brief” is a working name for an experimental format. This project makes no claim of formal standardization. The [v1 reader](glasses/brief.py) looks for one explicit brief link in the initial HTML `<head>`, without running JavaScript or guessing a file path.

```html
<link rel="canonical" href="https://books.example/visit/hours">
<link id="context-brief" rel="alternate" type="application/json" href="/notes/open.json">
```

In this fictional example, `/notes/open.json` returns UTF-8 `application/json`.

```json
{
  "version": 1,
  "page_url": "https://books.example/visit/hours",
  "type": "library",
  "title": "Moonlight Library",
  "summary": "Open until 9 pm on weekdays. The return box is to the right of the main entrance.",
  "source_url": "https://books.example/guide#hours",
  "checked_on": "2026-12-18"
}
```

`version` must be the integer `1`. `page_url` must match the canonical URL declared in the HTML. If the page declares no canonical URL, the reader checks against the final page URL. `type`, `title` and `summary` must be nonempty strings. Sites can define their own types. `source_url` and `checked_on` are optional.

## Reading the display

- Each source stays with its own check date (`YYYY-MM-DD`). Missing values appear as unknown. The reader flags future dates, checks older than 30 days and partial coverage. It does not independently verify the facts.
- A dataset’s `snapshot_date` is a reference date. A stage uses `stage.checked_on`, a news item uses `verified_on` and each Q&A topic uses its own `checked_on`.
- Separate messages identify a missing brief, an unsupported version, invalid data, a page mismatch, a blocked request or a network failure.

## Network limits and tests

The [HTTP client](glasses/transport.py) accepts public HTTPS on port 443. Brief links and redirects must stay on the same origin. A cited source may be on another site and is never fetched automatically. Each request has an 8-second timeout. Each resource allows up to 3 redirects. Uncompressed UTF-8 responses are limited to 512 KiB for HTML and 64 KiB for JSON.

```sh
python -B -m unittest discover -s tests -v
```

The offline suite covers [discovery and validation](tests/test_brief.py), [five Moatown formats](tests/test_moatown.py), [network restrictions](tests/test_transport.py) and [display layout and controls](tests/test_display.py). The Tk tests are skipped when Tk or a graphical display is unavailable.
