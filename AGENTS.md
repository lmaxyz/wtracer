# Tech Revealer - Developer Guide

## Project Overview

Tech Revealer is a CLI tool for detecting technologies used on websites using Playwright as the browser engine and Wappalyzer patterns for technology detection.

## Quick Start

```bash
# Install dependencies
uv sync

# Run detection
uv run tech-revealer detect <url>

# Example
uv run tech-revealer detect https://wordpress.org
```

## Commands

### Detect Technologies
```bash
uv run tech-revealer detect <url> [options]

Options:
  --format, -f          Output format: json, text (default: text)
  --confidence, -c      Minimum confidence threshold 0-100 (default: 90)
  --timeout, -t         Page load timeout in ms (default: 30000)
  --headless/--no-headless  Run browser in headless mode (default: true)
  --show-implied/--no-implied  Show implied technologies (default: true)
  --user-agent, -u      Custom user agent string
  --data-path, -d       Path to Wappalyzer JSON files
```

### List Categories
```bash
uv run tech-revealer categories
```

## Project Structure

```
tech-revealer/
├── src/tech_revealer/
│   ├── __init__.py        # Package init
│   ├── cli.py             # CLI interface (Click)
│   ├── engine.py          # Playwright page fetching
│   ├── detector.py        # Pattern matching & detection
│   └── patterns.py        # Wappalyzer pattern loader
├── data/
│   └── technologies/      # Wappalyzer JSON patterns (3931 techs)
├── pyproject.toml         # Project config
└── PLAN.md                # Implementation plan
```

## Development

### Setup
```bash
# Create virtual environment and install
uv sync

# Install Playwright browsers (if needed)
playwright install chromium
```

### Running Tests
```bash
# Quick test
PYTHONPATH=src uv run python -c "
import asyncio
from tech_revealer.engine import PlaywrightEngine
from tech_revealer.patterns import PatternLoader
from tech_revealer.detector import Detector
from pathlib import Path

async def test():
    loader = PatternLoader(Path('data/technologies'))
    detector = Detector(loader)
    async with PlaywrightEngine() as engine:
        data = await engine.fetch('https://wordpress.org')
        result = detector.detect(data, min_confidence=90)
        print(f'Detected: {len(result.detected)}')

asyncio.run(test())
"
```

### Code Style
- Follow PEP 8
- Use type hints where beneficial
- No comments unless requested
- Import order: stdlib, third-party, local

## Architecture

### Pattern Detection Flow
1. **Engine** (`engine.py`): Fetches page with Playwright, extracts HTML, scripts, JS globals, cookies, headers, meta tags
2. **Detector** (`detector.py`): Matches patterns against extracted data using regex
3. **Pattern Loader** (`patterns.py`): Loads and parses Wappalyzer JSON files

### Supported Detection Methods
- `html` - HTML tag/attribute matching
- `scriptSrc` - Script source URL regex
- `js` - JavaScript global variable detection
- `headers` - HTTP response headers
- `meta` - Meta tag content
- `dom` - DOM element selectors
- `cookies` - Cookie names
- `url` - URL pattern matching
- `xhr` - XHR/fetch request URLs
- `implies` - Technology dependency chain

### Version Extraction
Patterns can include `;version:\1` suffix to extract version from matched text using capture groups.

## Known Issues

1. **False Positives**: The Wappalyzer patterns include many generic patterns that can match unrelated sites. Use higher confidence thresholds (e.g., 95+) to reduce false positives.

2. **Some Sites Timeout**: Some websites may timeout or block Playwright. Adjust timeout with `--timeout` flag.

3. **Pattern Escaping**: JSON patterns use double-backslash escaping that requires special handling in regex compilation.

## Adding New Features

1. Add detection method support in `detector.py`
2. Update CLI options in `cli.py`
3. Add tests for new functionality
4. Update documentation

## Dependencies

- `playwright` - Browser automation
- `click` - CLI framework
- `rich` - Terminal output formatting