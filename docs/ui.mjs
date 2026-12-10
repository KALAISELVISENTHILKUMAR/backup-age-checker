import {classify} from "./core.mjs";
const $ = id => document.getElementById(id);
const states = {fresh:"Fresh",stale:"Stale",future:"Timestamp is in the future",invalid:"Invalid threshold",unavailable:"File unavailable",empty:"No file selected"};
let session = 0, handle = null, metadata = null, selection = "", issue = "";
const stamp = value => Number.isFinite(value) ? new Date(value).toLocaleString() : "—";
function accept(file) { return {name:file.name,stamp:file.lastModified}; }
function render() {
  const verdict = metadata ? classify(metadata.stamp, Date.now(), Number($("age").value)) : {state:issue ? "unavailable" : "empty",expires:null};
  const status = states[verdict.state];
  if ($("badge").textContent !== status) $("badge").textContent = status;
  $("badge").className = "badge " + verdict.state;
  $("file").textContent = (metadata?.name || selection || "Not selected");
  $("mode").textContent = handle ? "Watch mode · every 2 seconds" : metadata ? "Snapshot · reselect to recheck file" : "Waiting for input";
  $("updated").textContent = stamp(metadata?.stamp);
  $("expires").textContent = stamp(verdict.expires);
  $("detail").textContent = issue || (verdict.state === "invalid" ? "Enter a whole number from 1 to 525600." : verdict.state === "empty" ? "Select a file to start." : "Only modification time is evaluated.");
  $("stop").disabled = !handle && !metadata && !issue;
}
function clear() { session++; handle=null; metadata=null; selection=""; issue=""; $("snapshot").value=""; }
async function poll() {
  const selected = session, current = handle;
  if (current) {
    try {
      const next = accept(await current.getFile());
      if (selected === session) { metadata=next; issue=""; }
    } catch {
      if (selected === session) { metadata=null; issue="File access changed. Select the file again if it was replaced or removed."; }
    }
  }
  render();
  setTimeout(poll, 2000);
}
$("age").addEventListener("input",render);
$("snapshot").addEventListener("change", e => {
  const next=e.target.files[0];
  clear();
  if (next) { metadata=accept(next); selection=next.name; }
  render();
});
$("stop").addEventListener("click",()=>{clear();render();});
if (typeof window.showOpenFilePicker === "function") {
  $("watch").hidden=false;
  $("watch").addEventListener("click",async () => {
    try {
      const [chosen] = await window.showOpenFilePicker({multiple:false});
      if (!chosen) return;
      clear();
      handle=chosen;
      selection=chosen.name;
      const selected=session;
      const next=accept(await chosen.getFile());
      if (selected===session) { metadata=next;issue=""; }
    } catch (e) { if (e.name!=="AbortError") issue="Live file access was not granted. Use the snapshot picker, or try selecting the file again."; }
    render();
  });
}
render();
setTimeout(poll,2000);
