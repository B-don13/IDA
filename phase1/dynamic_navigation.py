"""Bounded discovery of additive, explicitly labelled navigation disclosures.

Playwright owns the actions and Scrapy owns the URL frontier. Only activate
recognizable pagination/disclosure buttons, outside forms. No guessed
JavaScript actions, account controls, destructive controls or generic tabs.
Retain the last verified additive snapshot and replay its exact labels for
HTML capture. Unaddressed or changing states are reported, not claimed.
"""
MAX_STEPS=8
CONTROL_SELECTOR="button,[role=button],summary"
STATE=r"""() => {
 const norm=s=>(s||'').trim().replace(/\s+/g,' ');
 const visible=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden';
 const links=Array.from(new Set(Array.from(document.querySelectorAll('a[href]'),e=>e.href)
  .filter(u=>/^https?:\/\//i.test(u)))).sort();
 const elements=Array.from(document.querySelectorAll('button,[role=button],summary'));
 const controls=[];
 for(let index=0;index<elements.length;index++){
  const e=elements[index],label=norm(e.getAttribute('aria-label')||e.innerText||e.textContent);
  if(!visible(e)||e.closest('form')||e.disabled||e.getAttribute('aria-disabled')==='true')continue;
  const nav=Boolean(e.closest('nav,aside,[role=navigation]'));
  const pagination=/^(?:load|show|view) more(?: (?:lessons|pages|items|resources|results|documents|courses|chapters|sections|articles|videos))?$/i.test(label);
  const disclosure=nav&&(/^(?:expand|show) all(?: (?:lessons|sections|chapters|items|resources))?$/i.test(label)||
   e.tagName==='SUMMARY' && e.parentElement?.tagName==='DETAILS' && !e.parentElement.open && !e.parentElement.querySelector('a[href]') ||
   e.getAttribute('aria-expanded')==='false'&&Boolean(e.getAttribute('aria-controls'))&&
   /^(?:expand|show) (?:lessons|sections|chapters|resources|contents|outline)$/i.test(label));
  if(pagination||disclosure)controls.push({index,label});
 }
 const tabs=Array.from(document.querySelectorAll('[role=tab]')).filter(e=>visible(e)&&
  !e.matches('a[href]')&&e.getAttribute('aria-selected')!=='true').length;
 return {url:location.href,links,controls,tabs,heading:norm(document.querySelector('h1')?.textContent),title:document.title};
}"""
GROWTH=r"""old => {
 if(location.href!==old.url)return true;
 if(document.querySelector('[aria-busy="true"]'))return false;
 const urls=new Set(Array.from(document.querySelectorAll('a[href]'),e=>e.href).filter(u=>/^https?:\/\//i.test(u)));
 return urls.size>old.links.length && old.links.every(u=>urls.has(u));
}"""

def acceptable(before,after):
    return (after["url"]==before["url"] and after["title"]==before["title"]
            and after["heading"]==before["heading"]
            and set(before["links"]) < set(after["links"]))

async def expand_async(page,content,stopped=lambda:False):
    """Return last proven additive snapshot and replayable action labels."""
    actions=[];notes=[]
    for _ in range(MAX_STEPS):
        if stopped():break
        before=await page.evaluate(STATE)
        if not before["controls"]:
            if before["tabs"]:notes.append({"status":"unaddressed_tabs","count":before["tabs"]})
            break
        chosen=before["controls"][0]
        # Require a unique label so snapshot/replay selects the same control.
        if sum(c["label"]==chosen["label"] for c in before["controls"])!=1:
            notes.append({"status":"ambiguous_control","label":chosen["label"]});break
        try:
            await page.locator(CONTROL_SELECTOR).nth(chosen["index"]).click(timeout=2500)
            await page.wait_for_function(GROWTH,arg=before,timeout=4000)
            after=await page.evaluate(STATE)
        except Exception as e:
            notes.append({"status":"no_verified_growth","label":chosen["label"],"reason":type(e).__name__});break
        if not acceptable(before,after):
            notes.append({"status":"nonadditive_or_changed_page","label":chosen["label"]});break
        actions.append(chosen["label"])
        notes.append({"status":"expanded","label":chosen["label"],"added_links":len(after["links"])-len(before["links"])})
        content=await page.content()
    else:
        if (await page.evaluate(STATE))["controls"]:notes.append({"status":"expansion_limit","limit":MAX_STEPS})
    return content,actions,notes

def replay_sync(page,actions,stopped=lambda:False):
    """Replay only the verified additive actions of a discovered page."""
    for label in actions:
        if stopped():raise RuntimeError("Stopped before dynamic navigation replay")
        before=page.evaluate(STATE)
        matching=[r for r in before["controls"] if r["label"]==label]
        if len(matching)!=1:raise ValueError("Discovered navigation control is missing or ambiguous: "+label)
        page.locator(CONTROL_SELECTOR).nth(matching[0]["index"]).click(timeout=2500)
        page.wait_for_function(GROWTH,arg=before,timeout=4000)
        if not acceptable(before,page.evaluate(STATE)):raise ValueError("Navigation growth changed since discovery: "+label)
    return page.content()
