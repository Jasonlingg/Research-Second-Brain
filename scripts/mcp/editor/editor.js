"use strict";
const byId = id => document.getElementById(id);
const fields = byId("fields"), preview = byId("preview"), toggle = byId("toggle");
const approve = byId("approve"), back = byId("back"), statusLine = byId("status");
const github = document.body.hasAttribute("data-github");
if (!github && location.hash) {
  sessionStorage.setItem("editor", location.hash.slice(1));
  history.replaceState(null, "", "/");
}
let id, hash, deploy, timer, saving, dirty = false, editing = false;
let parts = [];
function status(message, error = false) {
  statusLine.textContent = message;
  statusLine.classList.toggle("error", error);
}
async function api(path, data = {}) {
  const response = await fetch("/" + path, {
    method: "POST", headers: {"Content-Type":"application/json", ...(github ? {} : {Authorization:"Bearer " + sessionStorage.getItem("editor")})},
    body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Could not complete the request.");
  return result;
}
function action(fn) {
  return async () => {
    for (const button of document.querySelectorAll("button")) button.disabled = true;
    fields.inert = true;
    try { await fn(); }
    catch (error) { status(error.message, true); }
    finally {
      fields.inert = false;
      for (const button of document.querySelectorAll("button")) button.disabled = false;
    }
  };
}
async function library() {
  const {items, invalid} = await api("list");
  byId("items").replaceChildren();
  for (const item of items) {
    const button = document.createElement("button");
    button.textContent = item.title;
    button.onclick = action(() => openNote(item.id));
    byId("items").append(button);
  }
  byId("library").hidden = false;
  byId("toolbar").hidden = fields.hidden = preview.hidden = true;
  status(invalid ? invalid + " unreadable notes" : items.length + " notes", !!invalid);
}
function field(name, label, value) {
  const wrap = document.createElement("label");
  wrap.textContent = label;
  const input = document.createElement("textarea");
  input.name = name;
  input.value = value || "";
  wrap.append(input);
  fields.append(wrap);
  return input;
}
function resize(input) {
  input.style.height = "auto";
  input.style.height = input.scrollHeight + 4 + "px";
}
async function openNote(identity) {
  const result = await api("read", {id:identity});
  id = identity;
  hash = result.hash;
  deploy = result.deploy;
  editing = dirty = false;
  byId("library").hidden = fields.hidden = true;
  byId("toolbar").hidden = preview.hidden = approve.hidden = false;
  approve.textContent = deploy ? "Publish this version" : "Approve this version";
  toggle.textContent = "Edit";
  preview.srcdoc = result.html.replace("<body>", '<body><style>.site-header,footer,.note-back{display:none}.note-page{padding-top:0}</style>');
  const note = result.fields;
  fields.replaceChildren();
  field("title","Title",note.title);
  field("summary","Introduction",note.summary);
  field("my_take","My take · optional",note.my_take);
  parts = note.detail.split(/(^```[^\n]*\n[\s\S]*?^```[ \t]*$)/gm).map((text, i) => {
    if (i % 2 === 0) return field("detail","Article · Markdown", text);
    const marker = document.createElement("div");
    marker.className = "locked";
    marker.textContent = (text.slice(3).split("\n")[0] || "Code") + " · preserved";
    fields.append(marker);
    return text;
  });
  field("next_check","What to check next",note.next_check);
  status("Private preview · " + (deploy ? "Publishing pushes approved notes to GitHub." : "Publishing is disabled."));
  window.scrollTo(0,0);
}
async function flush() {
  clearTimeout(timer);
  if (saving) await saving;
  if (!dirty) return;
  const payload = Object.fromEntries([...fields.querySelectorAll("textarea")].map(t => [t.name,t.value]));
  payload.detail = parts.map(p => typeof p === "string" ? p : p.value).join("");
  dirty = false;
  status("Saving…");
  saving = api("save", {id, hash, fields:payload});
  try {
    hash = (await saving).hash;
    status(dirty ? "Unsaved edits" : "Saved to Obsidian · private");
  } catch (error) {
    dirty = true;
    throw error;
  } finally { saving = null; }
}
fields.oninput = event => {
  resize(event.target);
  dirty = true;
  status("Unsaved edits");
  clearTimeout(timer);
  timer = setTimeout(() => flush().catch(e => status(e.message,true)), 800);
};
toggle.onclick = action(async () => {
  if (editing) { await flush(); return openNote(id); }
  editing = true;
  approve.hidden = preview.hidden = true;
  fields.hidden = false;
  fields.querySelectorAll("textarea").forEach(resize);
  toggle.textContent = "Preview";
  status("Autosaves to Obsidian · figures are preserved");
});
back.onclick = action(async () => { await flush(); await library(); });
approve.onclick = action(async () => {
  if (editing || dirty || saving) return;
  const title = fields.querySelector("textarea").value;
  if (!confirm((deploy ? "Publish this exact version to GitHub Pages? " : "Approve this version for the next public export? ") + title)) return;
  status("Approving…");
  const result = await api("approve", {id,hash,confirmed:true});
  status(result.detail, result.status === "failed");
});
window.onbeforeunload = event => {
  if (dirty || saving) { event.preventDefault(); event.returnValue = ""; }
};
if (github) {
  byId("logout").hidden = false;
  byId("logout").onclick = action(async () => {
    await flush();
    const response = await fetch("/logout", {method:"POST", headers:{"Content-Type":"application/json"}, body:"{}"});
    if (!response.ok) throw Error("Could not sign out.");
    location.replace("/signed-out");
  });
}
action(library)();
