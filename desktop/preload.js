const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("abr", {
  getState: () => ipcRenderer.invoke("state:get"),
  onState: (fn) => ipcRenderer.on("state", (_e, s) => fn(s)),
  rescan: () => ipcRenderer.invoke("scan:now"),
  openReport: () => ipcRenderer.invoke("report:open"),
  openFile: (file) => ipcRenderer.invoke("file:open", file),
  setHeight: (h) => ipcRenderer.invoke("popup:height", h),
  askCopy: (text) => ipcRenderer.invoke("ask:copy", text),
  askOpen: (text) => ipcRenderer.invoke("ask:open", text),
});
