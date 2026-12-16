"""Development-environment qualification, NOT the IDA product or production crawler.
Real browser interaction, no mocked browser/downloads. Run on a supported runner.
"""
from fixture_site import make_server, BASE
from threading import Thread
from pathlib import Path
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright
import argparse, json, os, subprocess, re


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--out',default='evidence'); parser.add_argument('--public',action='store_true',help='Also attempt public website navigation'); args=parser.parse_args()
    out=Path(args.out).resolve(); out.mkdir(parents=True,exist_ok=True); report={'checks':[],'status':'FAIL'}
    server=make_server(); Thread(target=server.serve_forever,daemon=True).start(); base=f'http://127.0.0.1:{server.server_port}'
    def check(name,ok):
        report['checks'].append({'name':name,'pass':bool(ok)}); assert ok,name
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('IDA_CHROMIUM') or None,headless=True)
            ctx=browser.new_context(); page=ctx.new_page(); observed=[]; page.on('response',lambda r:observed.append({'url':r.url,'status':r.status}))
            try:
                if args.public:
                    
                    try:
                        page.goto('https://example.com/',wait_until='domcontentloaded',timeout=20000)
                        report['public_probe']={'pass': 'Example Domain' in page.title(), 'title':page.title()}
                    except Exception as exc: report['public_probe']={'pass':False,'error':str(exc)}
                page.goto(base+'/'); check('real browser fixture navigation','Development home' in page.locator('h1').inner_text()); page.get_by_text('Public resources',exact=True).click(); page.get_by_text('Reference page').click(); check('public nested navigation',page.locator('h1').inner_text()=='Query reference')
                page.goto(base+'/course/'); check('redirect to login',page.url.endswith('/login')); page.get_by_label('Username').fill('ida-test'); page.get_by_label('Password').fill('ida-test'); page.get_by_role('button',name='Sign in').click(); page.wait_for_url('**/course/'); check('normal login',page.locator('h1').inner_text()=='SQL Mastery course')
                sections=page.locator('main a').evaluate_all('(els)=>els.map(e=>e.href)'); lessons=[]
                for section in sections:
                    page.goto(section); more=page.locator('#more')
                    if more.count(): more.click(); page.get_by_text('02 - WHERE clause').wait_for(); check('dynamic load more',page.locator('#lessons a').count()==2)
                    if page.locator('details summary').count(): page.locator('details summary').click()
                    lessons.extend(page.locator('main a[href^="/lesson/"]').evaluate_all('(els)=>els.map(e=>e.href)'))
                check('recursive discovery of all 3 lessons',len(set(lessons))==3)
                def save(url,target,asset=None):
                    r=ctx.request.get(url); check('acquisition: '+urlsplit_path(url),r.ok); data=r.body(); target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(data)
                    if asset: check('exact source bytes: '+target.name,data==(BASE/asset).read_bytes())
                for u in dict.fromkeys(lessons):
                    page.goto(u); title=page.title(); heading=page.locator('h1').inner_text(); section=page.locator('.section').inner_text(); date=page.locator('time').get_attribute('datetime'); num=page.locator('[data-lesson-number]').get_attribute('data-lesson-number'); sec=page.locator('[data-section-number]').get_attribute('data-section-number'); folder=out/'acquired'/title/f'{sec} - {section}'/f'{num} - {heading}'; folder.mkdir(parents=True,exist_ok=True)
                    # Rendered DOM snapshot, explicitly not SingleFile or full offline preservation.
                    html=page.content(); dest=folder/f'{title} - {heading} - {date}.html'; dest.write_text(html,encoding='utf-8'); check('compound name and rendered HTML: '+heading,heading in dest.read_text(encoding='utf-8') and date in dest.name)
                    links=page.locator('a[href^="/files/"]').evaluate_all('(els)=>els.map(e=>e.href)')
                    for link in links:
                        if '/notes/' in link: save(link,folder/f'{heading} - Notes.pdf','notes-'+link[-1]+'.pdf')
                        else: save(link,folder/f'{heading} - Practice.docx','practice.docx')
                    if page.locator('video[src]').count(): save(urljoin(u,page.locator('video').get_attribute('src')),folder/f'{heading}.mp4','lesson.mp4'); save(urljoin(u,page.locator('track').get_attribute('src')),folder/f'{heading} - English.vtt','caption.vtt')
                    if page.locator('#load-stream').count():
                        page.locator('#load-stream').click(); page.get_by_text('Manifest loaded').wait_for(); manifest=urljoin(u,page.locator('video source').get_attribute('src')); scratch=out/'segments'; scratch.mkdir(exist_ok=True); save(manifest,scratch/'index.m3u8','hls/index.m3u8')
                        for line in (scratch/'index.m3u8').read_text().splitlines():
                            if line and not line.startswith('#'): save(urljoin(manifest,line),scratch/line,'hls/'+line)
                        movie=folder/f'{heading}.mp4'; subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(scratch/'index.m3u8'),'-c','copy',str(movie)],check=True); streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))['streams']; check('assembled HLS has video and audio',{s['codec_type'] for s in streams}>={'video','audio'})
                    page.screenshot(path=str(out/(num+'-'+heading+'.png')))
                report['observed_responses']=observed; report['output_files']=sorted(str(f.relative_to(out)) for f in (out/'acquired').rglob('*') if f.is_file()); report['status']='PASS' if not args.public or report.get('public_probe',{}).get('pass') else 'PARTIAL'
            finally: browser.close()
    except Exception as e: report['error']=str(e)
    finally: server.shutdown(); server.server_close(); (out/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2)); return 0 if report['status']=='PASS' else 1

def urlsplit_path(url):
    from urllib.parse import urlsplit
    return urlsplit(url).path
if __name__=='__main__': raise SystemExit(main())
