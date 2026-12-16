"""Ordinary browser navigation probe. No changes to browser policy."""
import json, os, sys
from playwright.sync_api import sync_playwright
results=[]
with sync_playwright() as p:
    try:
        browser=p.chromium.launch(executable_path=os.environ.get('IDA_CHROMIUM') or None, headless=True)
        page=browser.new_page()
        for url in ['https://example.com/','https://www.iana.org/help/example-domains']:
            try:
                response=page.goto(url,wait_until='domcontentloaded',timeout=15000)
                results.append({'url':url,'status':response.status if response else None,'title':page.title(),'text':page.locator('body').inner_text()[:300],'ok':bool(response and response.ok)})
            except Exception as e: results.append({'url':url,'ok':False,'error':str(e)})
        browser.close()
    except Exception as e: results.append({'ok':False,'stage':'launch','error':str(e)})
print(json.dumps(results,indent=2))
sys.exit(0 if any(r['ok'] for r in results) else 1)
