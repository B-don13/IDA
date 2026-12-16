chrome.action.onClicked.addListener(async tab=>{
  if(!tab.url||!/^https?:/.test(tab.url))return;
  if(!await chrome.permissions.request({origins:[new URL(tab.url).origin+"/*"]}))return;
  await chrome.tabs.create({url:chrome.runtime.getURL("bridge.html")+"?tab="+tab.id,active:false});
});