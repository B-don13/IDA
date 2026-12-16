const status=document.querySelector("#status"),params=new URLSearchParams(location.search);
const delay=ms=>new Promise(r=>setTimeout(r,ms));
let tabId=Number(params.get("tab")),site,port,pending;
function rpc(value){return new Promise((resolve,reject)=>{if(pending)return reject(Error("Concurrent request"));pending={resolve,reject};port.postMessage(value);});}
async function page(){const t=await chrome.tabs.get(tabId);if(!t.url||new URL(t.url).origin!==site)throw Error("Selected tab changed site. Sign in normally, then reconnect.");return t;}
async function inspect(){
  const t=await page();
  const [{result}]=await chrome.scripting.executeScript({target:{tabId},func:()=>({
    url:location.href,title:document.title,heading:document.querySelector("h1")?.innerText||document.title,
    h2:document.querySelector("h2")?.innerText||"",h3:document.querySelector("h3")?.innerText||"",
    blocked:!!document.querySelector('input[type=password]')||/^just a moment/i.test(document.title),
    items:[...document.querySelectorAll("a[href],video[src],audio[src],video source[src],audio source[src],track[src],main img[src],article img[src]")].slice(0,500).map(e=>({
      url:e.href||e.currentSrc||e.src,label:(e.innerText||e.label||e.alt||e.title||e.tagName).slice(0,200),type:e.getAttribute("type")||"",language:e.srclang||"",download:e.hasAttribute("download")
    }))
  })});
  if(result.url!==t.url)throw Error("Page changed during inspection. Retry.");return result;
}
async function download(url,ext,token){
  if(!/^[a-zA-Z0-9_+-]{1,24}$/.test(ext))throw Error("Invalid output suffix");
  const id=await chrome.downloads.download({url,filename:"IDA-connector-staging/ida-"+token+"."+ext,conflictAction:"uniquify",saveAs:false});
  for(let i=0;i<600;i++){
    const [d]=await chrome.downloads.search({id});
    if(d&&d.state!=="in_progress"){if(d.state!=="complete")throw Error(d.error||d.state);return {path:d.filename,bytes:d.bytesReceived,mime:d.mime};}
    if((await rpc({kind:"progress",id:token,bytes:d?.bytesReceived||0})).cancel){await chrome.downloads.cancel(id);throw Error("Stopped");}
    await delay(250);
  }
  await chrome.downloads.cancel(id);throw Error("Download timed out");
}
async function captureStep(token,phase,operation,limit=30000){
 const task=Promise.resolve().then(operation).then(value=>({done:true,value}),error=>({done:true,error}));
 const end=Date.now()+limit;
 while(Date.now()<end){
  const result=await Promise.race([task,delay(500).then(()=>({done:false}))]);
  if(result.done){if(result.error)throw result.error;return result.value;}
  if((await rpc({kind:"progress",id:token,phase,bytes:0})).cancel)throw Error("Stopped "+phase);
 }
 throw Error("Capture timed out: "+phase);
}
async function execute(cmd){
  const a=cmd.args;
  if(cmd.op==="inspect")return inspect();
  if(cmd.op==="open"){
    if(new URL(a.url).origin!==site)throw Error("Connect the requested site from its browser tab first.");
    await chrome.tabs.update(tabId,{url:a.url,active:true});
    for(let i=0;i<120;i++){await delay(250);const t=await chrome.tabs.get(tabId);if(t.status==="complete")return {url:t.url};}
    throw Error("Browser navigation incomplete");
  }
  if(cmd.op==="download"){
    if(!/^https?:/.test(a.url))throw Error("Unsupported URL");
    const observed=await inspect();
    if(observed.blocked||!observed.items.some(x=>x.url===a.url))throw Error("Resource no longer present on the connected authorized page.");
    return download(a.url,a.ext,cmd.id);
  }
  if(cmd.op==="capture"){
    const observed=await inspect();
    if(observed.blocked||observed.url!==a.url)throw Error("Connected page differs from selected capture or requires sign-in.");
    const [{result:frameCount}]=await chrome.scripting.executeScript({target:{tabId},func:()=>document.querySelectorAll("iframe,frame").length});
    if(frameCount)throw Error("Frame-inclusive HTML capture is not yet supported by this selected-page trial.");
    await captureStep(cmd.id,"Load SingleFile",()=>chrome.scripting.executeScript({target:{tabId},files:["capture.bundle.js"]}));
    const [{result:content}]=await captureStep(cmd.id,"Capture top-level HTML",()=>chrome.scripting.executeScript({target:{tabId},func:async()=>{
      const result=await window.idaCapture({removeFrames:true,blockScripts:true,blockVideos:true,blockAudios:true,removeHiddenElements:false});
      return result.content;
    }}),40000);
    if(!content||!/<html/i.test(content))throw Error("Empty HTML capture");
    const blob=URL.createObjectURL(new Blob([content],{type:"text/html;charset=utf-8"}));
    try{return await download(blob,"html",cmd.id);}finally{URL.revokeObjectURL(blob);}
  }
  throw Error("Unsupported connector operation");
}
async function main(){
  if(!tabId&&params.has("testUrl")){const tabs=await chrome.tabs.query({url:params.get("testUrl")});if(tabs.length!==1)throw Error("Select exactly one browser tab");tabId=tabs[0].id;}
  const t=await chrome.tabs.get(tabId);site=new URL(t.url).origin;
  port=chrome.runtime.connectNative("org.ida.connector_trial");
  port.onMessage.addListener(value=>{const p=pending;pending=null;p?.resolve(value);});
  port.onDisconnect.addListener(()=>{const e=Error(chrome.runtime.lastError?.message||"Connector disconnected");const p=pending;pending=null;p?.reject(e);status.textContent=e.message;});
  while(true){
    const reply=await rpc({kind:"poll"});status.textContent="Connected · "+site+" · ready for IDA desktop";
    if(reply.command){const cmd=reply.command;status.textContent="Working: "+cmd.op;let result;try{result={ok:true,...await execute(cmd)};}catch(e){result={ok:false,error:String(e.message||e)};}await rpc({kind:"result",id:cmd.id,result});}
    else await delay(250);
  }
}
main().catch(e=>status.textContent="Disconnected: "+String(e.message||e));