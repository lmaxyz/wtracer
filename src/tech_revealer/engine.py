import asyncio
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from playwright.async_api import async_playwright, Page, Browser, Response


@dataclass
class PageData:
    url: str
    html: str = ""
    scripts: List[str] = field(default_factory=list)
    js_globals: Dict[str, str] = field(default_factory=dict)
    cookies: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    meta: Dict[str, str] = field(default_factory=dict)
    xhr_urls: List[str] = field(default_factory=list)
    title: str = ""
    status_code: int = 0
    dom: Dict[str, bool] = field(default_factory=dict)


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

    async def fetch(self, url: str, dom_selectors: List[str] = None) -> PageData:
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

            if dom_selectors:
                page_data.dom = await page.evaluate(
                    """(selectors) => {
                    const results = {};
                    for (const selector of selectors) {
                        try {
                            const elements = document.querySelectorAll(selector);
                            results[selector] = elements.length > 0;
                        } catch (e) {
                            results[selector] = false;
                        }
                    }
                    return results;
                }""",
                    dom_selectors,
                )

            meta_tags = await page.evaluate("""() => {
                const metas = {};
                document.querySelectorAll('meta').forEach(m => {
                    const name = m.name || m.getAttribute('property') || m.getAttribute('http-equiv');
                    const content = m.getAttribute('content');
                    if (name && content) metas[name] = content;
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
