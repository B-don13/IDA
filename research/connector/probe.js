const status = document.querySelector('#status');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function acquire(item) {
  let id;
  try {
    id = await chrome.downloads.download({
      url: item.url, filename: 'IDA-probe/' + item.id + '.' + item.ext,
      conflictAction: 'uniquify', saveAs: false
    });
    for (let i = 0; i < 450; i++) {
      const [d] = await chrome.downloads.search({id});
      if (d && d.state !== 'in_progress') return {
        id: item.id, state: d.state, path: d.state === 'complete' ? d.filename : null,
        bytes: d.bytesReceived, error: d.error || null
      };
      await sleep(100);
    }
    await chrome.downloads.cancel(id);
    return {id: item.id, state:'timeout'};
  } catch(e) { return {id:item.id, state:'failed', error:String(e)}; }
}
document.querySelector('#run').onclick = () => {
  const port = chrome.runtime.connectNative('org.ida.connector_probe');
  port.onDisconnect.addListener(() => {
    if(status.textContent !== 'PASS') status.textContent = 'FAIL: disconnected: ' + (chrome.runtime.lastError?.message || 'unknown');
  });
  port.onMessage.addListener(async msg => {
    try {
      if(msg.kind === 'plan') {
        const tabs = await chrome.tabs.query({url:msg.page});
        if(tabs.length !== 1) throw Error('Expected one selected fixture page');
        const [{result}] = await chrome.scripting.executeScript({target:{tabId:tabs[0].id},func:()=>({
          heading:document.querySelector('h1').textContent,
          links:[...document.querySelectorAll('a[href]')].map(a=>a.href),
          media:[...document.querySelectorAll('video[src],track[src]')].map(e=>e.src)
        })});
        port.postMessage({kind:'observed',data:result});
        for(const item of msg.items) port.postMessage({kind:'download',result:await acquire(item)});
        port.postMessage({kind:'finish'});
      } else if(msg.kind === 'result') {
        status.textContent = msg.pass ? 'PASS' : 'FAIL: see report';
      }
    } catch(e) { status.textContent = 'FAIL: ' + String(e); }
  });
  port.postMessage({kind:'start'});
};