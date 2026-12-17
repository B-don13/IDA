"""Shared page-readiness policy using native Playwright waits, not a crawler.

WGU lesson metadata is a product-specific profile. No custom navigation engine.
"""
from urllib.parse import urlsplit, unquote

def textbook_route(url):
    return "/learning/course/" in urlsplit(url).path

def lesson_route(url):
    path=unquote(urlsplit(url).path)
    return textbook_route(url) and ("type@vertical" in path or "/unit-" in path)

# Require actual metadata and rendered navigation, not an arbitrary sleep or
# networkidle (which cannot guarantee that the instructional content is ready).
LESSON_READY = r"""() => {
    const heading = document.querySelector('.unit h3')?.textContent?.trim();
    const parts = document.title.split(' | ').map(s => s.trim());
    const section = parts.length >= 4 && /^(Section\s+\d+\s*:|Exam Readiness$)/i.test(parts[1]);
    const nav = Array.from(document.querySelectorAll('a[href],area[href]')).some(a => {
        try {
            const u = new URL(a.href, location.href);
            const m = location.pathname.match(/^\/learning\/course\/[^/]+/);
            return m && u.origin === location.origin && u.pathname.startsWith(m[0] + '/') &&
                u.pathname !== location.pathname;
        } catch { return false; }
    });
    return Boolean(heading && section && /WGU-CGP-OEX$/i.test(parts.at(-1)) &&
        document.querySelector('#unit-iframe') && nav);
}"""
GENERIC_READY = r"""() => {
    const title = document.title.trim(), heading = document.querySelector('h1')?.textContent?.trim();
    return Boolean(document.body && (heading || (title && !/^(Course\s*\|?|Loading[.…]*)$/i.test(title))) &&
        !document.querySelector('input[type=password]'));
}"""
# Do not accept an empty frame: the native frame locator crosses origin boundaries
# through normal Playwright browser APIs.
from re import compile, S
FRAME_TEXT = compile(r"\S.{19}", S)

def wait_sync(page, expected_url, timeout=25000):
    lesson = lesson_route(expected_url) or lesson_route(page.url)
    page.wait_for_function(LESSON_READY if lesson else GENERIC_READY, timeout=timeout)
    if lesson:
        page.frame_locator("#unit-iframe").locator("body").filter(has_text=FRAME_TEXT).wait_for(state="attached",timeout=timeout)
        page.wait_for_function(LESSON_READY, timeout=timeout)

async def wait_async(page, expected_url, timeout=25000):
    lesson = lesson_route(expected_url) or lesson_route(page.url)
    await page.wait_for_function(LESSON_READY if lesson else GENERIC_READY, timeout=timeout)
    if lesson:
        await page.frame_locator("#unit-iframe").locator("body").filter(has_text=FRAME_TEXT).wait_for(state="attached",timeout=timeout)
        await page.wait_for_function(LESSON_READY,timeout=timeout)
