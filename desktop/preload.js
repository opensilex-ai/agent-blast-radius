const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("abr", {
  getState: () => ipcRenderer.invoke("state:get"),
  onState: (fn) => ipcRenderer.on("state", (_e, s) => fn(s)),
  onBubble: (fn) => ipcRenderer.on("bubble", (_e, text) => fn(text)),
  rescan: () => ipcRenderer.invoke("scan:now"),
  openReport: () => ipcRenderer.invoke("report:open"),
  openFile: (file) => ipcRenderer.invoke("file:open", file),
  setHeight: (h) => ipcRenderer.invoke("popup:height", h),
  askCopy: (text) => ipcRenderer.invoke("ask:copy", text),
  askOpen: (text) => ipcRenderer.invoke("ask:open", text),
  // the desktop pet
  petDragStart: (x, y) => ipcRenderer.invoke("pet:drag-start", x, y),
  petDrag: (x, y) => ipcRenderer.invoke("pet:drag", x, y),
  petDragEnd: () => ipcRenderer.invoke("pet:drag-end"),
  petClick: () => ipcRenderer.invoke("pet:click"),
  petMenu: () => ipcRenderer.invoke("pet:menu"),
});
