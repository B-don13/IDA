"""Playwright-native readiness and consistent rendered snapshots, not a crawler."""
from re import compile, S
from .identity import textbook_route, lesson_route, sequence_alias, matching_lesson
from .metadata import extract

FRAME_TEXT = compile(r"\S.{19}", S)
LESSON_READY = r"""() => {
    const heading=document.querySelector('.unit h3')?.textContent?.trim();
    const parts=document.title.split(' | ').map(s=>s.trim());
    const frame=document.querySelector('#unit-iframe');
    const unit=/type@vertical|\/unit-/.test(decodeURIComponent(location.pathname));
    if(!unit || !heading || parts.length<4 ||
        !/^(Section\s+\d+\s*:|Exam Readiness$)/i.test(parts[1]) ||
        !/WGU-CGP-OEX$/i.test(parts.at(-1)) || !frame) return false;
    const scope=location.pathname.match(/^\/learning\/course\/[^/]+/)?.[0];
    const links=Array.from(document.querySelectorAll('a[href],area[href]')).map(a=>{
        try {const u=new URL(a.href,location.href); return u.origin===location.origin &&
            u.pathname.startsWith(scope+'/') ? u.pathname+u.search : '';}catch{return '';}
    }).filter(Boolean);
    if(!links.length)return false;
    // Real saved Open edX pages expose a section outline and bottom navigation.
    // Both Previous and Next must be populated anchors or disabled end controls.
    const outline=document.querySelector('#outline-sidebar-outline');
    if(outline){
        const current=Array.from(outline.querySelectorAll('a[href]')).some(a=>{
            try{return new URL(a.href,location.href).pathname===location.pathname;}catch{return false;}
        });
        if(!current)return false;
        const nav=document.querySelector('.unit-navigation:not(.top-unit-navigation)');
        if(!nav)return false;
        for(const c of ['previous-button','next-button']){
            const el=nav.querySelector('.'+c);
            if(!el || !(el.matches('a[href]') || el.disabled || el.getAttribute('aria-disabled')==='true'))return false;
        }
        if(frame.title && frame.title.trim()!==heading)return false;
    }
    if(document.querySelector('[aria-busy="true"] .unit, .unit[aria-busy="true"]'))return false;
    const key=JSON.stringify([location.pathname,document.title,heading,frame.getAttribute('src'),Array.from(new Set(links)).sort()]);
    const now=performance.now();
    if(window.__idaReadyKey!==key){window.__idaReadyKey=key;window.__idaReadyAt=now;return false;}
    return now-window.__idaReadyAt>=1200;
}"""
GENERIC_READY = r"""() => {
    const title=document.title.trim(),heading=document.querySelector('h1')?.textContent?.trim();
    return Boolean(document.body&&(heading||(title&&!/^(Course\s*\|?|Loading[.…]*)$/i.test(title)))&&!document.querySelector('input[type=password]'));
}"""

def needs_lesson(page,expected_url):
    return lesson_route(expected_url) or sequence_alias(expected_url) or lesson_route(page.url)

def validate_snapshot(content, observed_url, expected_url):
    p=extract(content,observed_url)
    if not p.wgu:raise ValueError("Rendered lesson metadata incomplete in serialized snapshot")
    if not matching_lesson(expected_url,p.url) or not matching_lesson(observed_url,p.url):
        raise ValueError("Rendered lesson identity does not match requested/observed address")
    return p

def wait_sync(page, expected_url, timeout=25000):
    lesson=needs_lesson(page,expected_url)
    page.wait_for_function(LESSON_READY if lesson else GENERIC_READY,timeout=timeout)
    if lesson:
        page.frame_locator("#unit-iframe").locator("body").filter(has_text=FRAME_TEXT).wait_for(state="attached",timeout=timeout)
        page.wait_for_function(LESSON_READY,timeout=timeout)
    content=page.content()
    if lesson:validate_snapshot(content,page.url,expected_url)
    return content

async def wait_async(page, expected_url, timeout=25000):
    lesson=needs_lesson(page,expected_url)
    await page.wait_for_function(LESSON_READY if lesson else GENERIC_READY,timeout=timeout)
    if lesson:
        await page.frame_locator("#unit-iframe").locator("body").filter(has_text=FRAME_TEXT).wait_for(state="attached",timeout=timeout)
        await page.wait_for_function(LESSON_READY,timeout=timeout)
    content=await page.content()
    if lesson:validate_snapshot(content,page.url,expected_url)
    return content
