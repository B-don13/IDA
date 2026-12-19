"""Interactive metadata element picker using the owner's authorized Chrome.

Playwright owns page navigation and browser interaction. IDA injects a small
temporary selection overlay; the owner clicks the desired element. This is
not a crawling or browser automation engine. No cookie export.
"""
from playwright.sync_api import sync_playwright

PICK_SCRIPT=r"""() => {
  window.__idaPicked=null;
  const style=document.createElement('style');
  style.textContent='.__ida_select_hover { outline: 3px solid #0977d9 !important; cursor: crosshair !important; }';
  document.documentElement.appendChild(style);
  let highlighted=null;
  const selectorFor=el=>{
    if(el.id){
      const sel='#'+CSS.escape(el.id);
      if(document.querySelectorAll(sel).length===1)return sel;
    }
    const parts=[];
    for(let node=el;node && node.nodeType===1;node=node.parentElement){
      let s=node.tagName.toLowerCase();
      const sib=Array.from(node.parentElement?.children || []).filter(n=>n.tagName===node.tagName);
      if(sib.length>1)s+=':nth-of-type('+(sib.indexOf(node)+1)+')';
      parts.unshift(s);
      const sel=parts.join(' > ');
      if(document.querySelectorAll(sel).length===1)return sel;
    }
    return parts.join(' > ');
  };
  const move=e=>{
    if(highlighted)highlighted.classList.remove('__ida_select_hover');
    highlighted=e.target;
    if(highlighted instanceof HTMLElement)highlighted.classList.add('__ida_select_hover');
  };
  const cleanup=()=>{
    if(highlighted instanceof HTMLElement)highlighted.classList.remove('__ida_select_hover');
    document.removeEventListener('mouseover',move,true);
    document.removeEventListener('click',click,true);
    document.removeEventListener('keydown',keydown,true);
    style.remove();
  };
  const click=e=>{
    e.preventDefault();e.stopImmediatePropagation();
    const element=e.target;
    window.__idaPicked={selector:selectorFor(element),
      sample:(element.innerText||element.textContent||'').trim().slice(0,240),
      attributes:Object.fromEntries(element.getAttributeNames().filter(n=>n!=='class'&&n!=='style').slice(0,20).map(n=>[n,(element.getAttribute(n)||'').slice(0,120)]))};
    cleanup();
  };
  const keydown=e=>{
    if(e.key==='Escape'){
      e.preventDefault();e.stopImmediatePropagation();
      window.__idaPicked={cancelled:true};cleanup();
    }
  };
  document.addEventListener('mouseover',move,true);
  document.addEventListener('click',click,true);
  document.addEventListener('keydown',keydown,true);
}"""

def choose_element(url,endpoint,timeout=120000):
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(endpoint,timeout=30000)
        context=browser.contexts[0]
        page=context.new_page()
        try:
            page.goto(url,wait_until="domcontentloaded",timeout=35000)
            page.bring_to_front()  # This action is explicitly user initiated.
            page.evaluate(PICK_SCRIPT)
            page.wait_for_function("window.__idaPicked !== null",timeout=timeout)
            return page.evaluate("window.__idaPicked")
        finally:
            page.close()
            browser.close()

