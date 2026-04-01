import asyncio
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from playwright.async_api import async_playwright, Page, Browser, Response
from wtracer.patterns import DomPattern, DomCondition


@dataclass
class PageData:
    url: str
    html: str = ""
    scripts: List[str] = field(default_factory=list)
    js_globals: Dict[str, str] = field(default_factory=dict)
    cookies: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    meta: Dict[str, List[str]] = field(default_factory=dict)
    xhr_urls: List[str] = field(default_factory=list)
    title: str = ""
    status_code: int = 0
    dom: Dict[str, bool] = field(default_factory=dict)
    js_eval: Dict[str, str] = field(default_factory=dict)


class PlaywrightEngine:
    def __init__(
        self,
        timeout: int = 30000,
        user_agent: Optional[str] = None,
        headless: bool = True,
    ):
        self.timeout = timeout
        self.user_agent = user_agent
        self.headless = headless
        self.browser: Optional[Browser] = None

    async def __aenter__(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.browser:
            await self.browser.close()
        if hasattr(self, "playwright"):
            await self.playwright.stop()

    async def evaluate_dom_patterns(
        self, page: Page, dom_patterns: List[DomPattern]
    ) -> Dict[str, bool]:
        results = {}

        for pattern in dom_patterns:
            selector = pattern.selector
            condition = pattern.condition

            try:
                # Simple existence check or attribute/text checks
                if (
                    condition.exists
                    or not condition.attributes
                    and condition.text is None
                    and not condition.src
                    and not condition.properties
                ):
                    result = await page.evaluate(
                        f"""(selector) => {{
                        try {{
                            return document.querySelectorAll(selector).length > 0;
                        }} catch (e) {{
                            return false;
                        }}
                    }}""",
                        selector,
                    )

                # Check attributes with regex
                elif condition.attributes:
                    result = await page.evaluate(
                        """([selector, attrs]) => {
                        try {
                            const elements = document.querySelectorAll(selector);
                            for (const el of elements) {
                                let allMatch = true;
                                for (const [attr, pattern] of Object.entries(attrs)) {
                                    if (pattern === '') {
                                        // Empty pattern means attribute should exist
                                        if (!el.hasAttribute(attr)) {
                                            allMatch = false;
                                            break;
                                        }
                                    } else {
                                        const val = el.getAttribute(attr) || '';
                                        if (!val.match(pattern)) {
                                            allMatch = false;
                                            break;
                                        }
                                    }
                                }
                                if (allMatch) return true;
                            }
                            return false;
                        } catch (e) {
                            return false;
                        }
                    }""",
                        [selector, condition.attributes],
                    )

                # Check text content with regex
                elif condition.text is not None:
                    result = await page.evaluate(
                        """([selector, textPattern]) => {
                        try {
                            const elements = document.querySelectorAll(selector);
                            for (const el of elements) {
                                const text = el.textContent || '';
                                if (text.match(textPattern)) return true;
                            }
                            return false;
                        } catch (e) {
                            return false;
                        }
                    }""",
                        [selector, condition.text],
                    )

                # Check src attribute
                elif condition.src:
                    result = await page.evaluate(
                        """(selector) => {
                        try {
                            const elements = document.querySelectorAll(selector);
                            for (const el of elements) {
                                if (el.hasAttribute('src') && el.src) return true;
                            }
                            return false;
                        } catch (e) {
                            return false;
                        }
                    }""",
                        selector,
                    )

                # Check JS properties on elements
                elif condition.properties:
                    result = await page.evaluate(
                        """([selector, props]) => {
                        try {
                            const elements = document.querySelectorAll(selector);
                            for (const el of elements) {
                                let allMatch = true;
                                for (const prop of Object.keys(props)) {
                                    if (!(prop in el)) {
                                        allMatch = false;
                                        break;
                                    }
                                }
                                if (allMatch) return true;
                            }
                            return false;
                        } catch (e) {
                            return false;
                        }
                    }""",
                        [selector, condition.properties],
                    )

                else:
                    result = False

            except Exception:
                result = False

            results[f"{selector}"] = result

        return results

    async def evaluate_js_expressions(
        self, page: Page, expressions: List[str]
    ) -> Dict[str, str]:
        results = {}

        for expr in expressions:
            try:
                value = await page.evaluate(f"""() => {{
                    try {{
                        return String({expr});
                    }} catch (e) {{
                        return null;
                    }}
                }}""")
                if value and value != "null" and value != "undefined":
                    results[expr] = value
            except Exception:
                pass

        return results

    async def fetch(
        self,
        url: str,
        dom_patterns: List[DomPattern] = None,
        js_expressions: List[str] = None,
    ) -> PageData:
        context = await self.browser.new_context(
            user_agent=self.user_agent,
            extra_http_headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
            },
        )

        page = await context.new_page()
        page_data = PageData(url=url)

        try:
            response = await page.goto(
                url, timeout=self.timeout, wait_until="domcontentloaded"
            )
            if response:
                page_data.status_code = response.status
                page_data.headers = dict(response.headers)

            await page.wait_for_load_state("networkidle", timeout=self.timeout)

            page_data.html = await page.content()
            page_data.title = await page.title()

            scripts = await page.evaluate("""() => {
                const scripts = Array.from(document.querySelectorAll('script[src]'));
                return scripts.map(s => s.src);
            }""")
            page_data.scripts = scripts

            js_globals = await page.evaluate("""() => {
                const globals = {};
                for (let key in window) {
                    try {
                        if (typeof window[key] !== 'function' && typeof window[key] !== 'object') {
                            globals[key] = String(window[key]);
                        } else if (typeof window[key] === 'function') {
                            globals[key] = '[Function]';
                        } else if (window[key] && window[key].version) {
                            globals[key] = String(window[key].version);
                        }
                    } catch (e) {
                        globals[key] = '[Restricted]';
                    }
                }
                return globals;
            }""")
            page_data.js_globals = js_globals

            cookies = await context.cookies(url)
            page_data.cookies = {c["name"]: c["value"] for c in cookies}

            if dom_patterns:
                page_data.dom = await self.evaluate_dom_patterns(page, dom_patterns)

            if js_expressions:
                page_data.js_eval = await self.evaluate_js_expressions(
                    page, js_expressions
                )

            meta_tags = await page.evaluate("""() => {
                const metas = {};
                document.querySelectorAll('meta').forEach(m => {
                    const name = m.name || m.getAttribute('property') || m.getAttribute('http-equiv');
                    const content = m.getAttribute('content');
                    if (name && content) {
                        if (!metas[name]) metas[name] = [];
                        metas[name].push(content);
                    }
                });
                return metas;
            }""")
            page_data.meta = meta_tags

            await page.goto("about:blank")
            await context.close()

        except Exception as e:
            error_msg = str(e)
            if "Timeout" in error_msg:
                page_data.html = f"Error: Page load timeout after {self.timeout}ms"
            elif "net::ERR" in error_msg:
                page_data.html = f"Error: Network error - {error_msg}"
            elif "SSL" in error_msg or "certificate" in error_msg.lower():
                page_data.html = f"Error: SSL certificate error"
            else:
                page_data.html = f"Error: {error_msg}"

        return page_data

    async def fetch_multiple(self, urls: List[str]) -> List[PageData]:
        tasks = [self.fetch(url) for url in urls]
        return await asyncio.gather(*tasks)
