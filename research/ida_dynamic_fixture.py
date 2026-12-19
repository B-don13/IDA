"""Synthetic, session-gated site with ordinary controls and distinct hash states."""
INDEX='''<!DOCTYPE html><html><head><title>Dynamic outline</title>
<link rel="canonical" href="/dynamic/index"></head><body>
<h1>Dynamic outline</h1><main id="content" aria-busy="true"></main>
<script>
const content=document.querySelector('#content');
const route=location.hash;
let count=0;
setTimeout(()=>{
 if(route.startsWith('#/')){
   const label=route==='#/first'?'First SPA lesson':'Second SPA lesson';
   document.title=label;document.querySelector('h1').textContent=label;
   content.innerHTML='<p>Actual '+label+' content</p><a href="/dynamic/index">Return</a>';
 } else {
   content.innerHTML='<div id="items"><a href="#/first">First SPA lesson</a><a href="#section">Ordinary anchor</a></div>'+
   '<button id="more" type="button">Load more</button>'+
   '<form action="/dynamic/forbidden"><button>Load more</button></form>'+
   '<button id="danger" type="button">Delete account</button>'+
   '<div id="section">Ordinary document section</div>';
   document.querySelector('#danger').onclick=()=>fetch('/dynamic/forbidden');
   document.querySelector('#more').onclick=()=>{
     const button=document.querySelector('#more');
     button.disabled=true;content.setAttribute('aria-busy','true');
     setTimeout(()=>{
       count++;
       const item=document.createElement('a');
       item.href=count===1?'/dynamic/guide':'#/second';
       item.textContent=count===1?'Disclosed guide':'Second SPA lesson';
       document.querySelector('#items').append(item);
       if(count===2){
          const other=document.createElement('a');
          other.href='/outside/forbidden';other.textContent='Outside scope';
          document.querySelector('#items').append(other);
          button.remove();
       } else button.disabled=false;
       content.setAttribute('aria-busy','false');
     },200);
   };
 }
 content.setAttribute('aria-busy','false');
},250);
</script></body></html>'''
GUIDE='''<html><title>Disclosed guide</title><h1>Disclosed guide</h1>
<p>Actual guide content</p><a href="/dynamic/last">Nested guide</a></html>'''
LAST='''<html><title>Nested guide</title><h1>Nested guide</h1>
<p>Actual nested content</p><a href="/dynamic/index">Return</a></html>'''
PAGES={"/dynamic/index":INDEX,"/dynamic/guide":GUIDE,"/dynamic/last":LAST}
