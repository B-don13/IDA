// No crawler or capture code: dispatch to the independently installed SingleFile.
window.idaTabId = async function (url) {
  const tabs = (await chrome.tabs.query({})).filter(t => t.url === url);
  if (tabs.length !== 1) throw Error("Expected one matching IDA tab");
  return tabs[0].id;
};
window.idaCapture = async function (tabId, singleFileId) {
  window.idaReceipt = null;
  try {
    const value = await chrome.runtime.sendMessage(singleFileId, {
      method: "capture-page", tabId, displayName: "IDA SingleFile Connector",
      config: {removeFrames: false}
    });
    if (typeof value?.content !== "string") throw Error("SingleFile did not return HTML. Confirm its permission and version.");
    window.idaReceipt = {ok: true, value};
  } catch (error) {
    window.idaReceipt = {ok: false, error: String(error)};
  }
};
