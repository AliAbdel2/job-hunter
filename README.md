# Job Hunter

Initial Python foundation for an AI-assisted job discovery and application workflow system.

## Run

```bash
uv sync --dev
uv run uvicorn app.api.main:app --reload
```

## Test

```bash
uv run ruff check .
uv run pytest
```

## Browser Setup

The browser adapters are configured through env vars:

```bash
BROWSER_HEADED=true
BROWSER_SLOW_MO_MS=250
CHROME_EXECUTABLE_PATH=/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome
CHROME_USER_DATA_DIR=$HOME/Library/Application\ Support/Google/Chrome
CHROME_PROFILE_DIRECTORY=Default
CHROME_CDP_URL=
```

Notes:

- `playwright` can launch Chrome directly or attach over CDP.
- `browser-use` uses its own visible session first, and currently falls back to the Playwright extractor for discovery when search-page DOM extraction times out.
- For supervised LinkedIn work, prefer a visible Chrome profile or CDP-attached session instead of headless mode.
