# Tech Revealer - CLI Technology Detection Tool

## Project Overview
- **Purpose**: Detect technologies used on websites using Playwright and Wappalyzer patterns
- **Core**: CLI tool that fetches a URL and identifies technologies based on detection patterns
- **Target**: Security researchers, developers, system administrators

## Architecture

### Components
1. **CLI Interface** (`cli.py`) - Argument parsing, output formatting
2. **Playwright Engine** (`engine.py`) - Page fetching, DOM/JS extraction
3. **Detector** (`detector.py`) - Pattern matching against extracted data
4. **Pattern Loader** (`patterns.py`) - Load and parse Wappalyzer JSON files

### Detection Methods (Wappalyzer Patterns)
- `html` - HTML tag/attribute matching
- `scriptSrc` - Script source URL regex
- `js` - JavaScript global variable detection
- `headers` - HTTP response headers
- `meta` - Meta tag content
- `dom` - DOM element selectors
- `cookies` - Cookie names
- `dns` - DNS SOA records
- `url` - URL pattern matching
- `xhr` - XHR/fetch request URLs
- `implies` - Technology dependency chain

## Implementation Steps

### Phase 1: Project Setup ✅
- [x] Initialize Python project with pyproject.toml
- [x] Add dependencies: playwright, click, rich
- [x] Create directory structure

### Phase 2: Pattern Loading ✅
- [x] Download/clone Wappalyzer patterns repo
- [x] Parse JSON files (a.json, b.json, etc.)
- [x] Build pattern index by detection type
- [x] Handle category mapping

### Phase 3: Playwright Engine ✅
- [x] Create page fetching with JavaScript execution
- [x] Extract: HTML content, scripts, cookies, headers
- [x] Evaluate JavaScript globals (window.*)
- [x] Handle dynamic content loading

### Phase 4: Detection Logic ✅
- [x] Compile regex patterns
- [x] Match against: HTML, JS, headers, cookies, meta
- [x] Resolve `implies` dependencies
- [x] Confidence scoring
- [x] Version extraction from patterns

### Phase 5: CLI Interface ✅
- [x] URL input (single)
- [x] Output format options (JSON/table/text)
- [x] Timeout, user-agent options
- [x] Category filtering
- [x] Confidence threshold

### Phase 6: Testing & Refinement ✅
- [x] Test against known sites
- [x] Optimize performance
- [x] Add error handling
- [x] Reduce false positives

## File Structure
```
tech-revealer/
├── src/tech_revealer/
│   ├── __init__.py
│   ├── cli.py
│   ├── engine.py
│   ├── detector.py
│   └── patterns.py
├── data/
│   └── technologies/   # Wappalyzer JSON files
├── pyproject.toml
└── PLAN.md
```

## Dependencies
- playwright (browser automation)
- click (CLI)
- rich (output formatting)