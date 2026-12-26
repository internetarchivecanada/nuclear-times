/* Enhancements only: every page works without this file. Text is set with textContent, never as HTML. */
"use strict";
const ROOT = document.body.dataset.root || "";

// ---- in-page reader
let dialog, frame, heading, external, opener;
function makeDialog() {
  dialog = document.createElement("dialog");
  dialog.setAttribute("aria-labelledby", "readtitle");
  const bar = document.createElement("div");
  bar.className = "readbar";
  heading = document.createElement("h2");
  heading.id = "readtitle";
  external = document.createElement("a");
  external.textContent = "Open on archive.org";
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "Close";
  close.addEventListener("click", () => dialog.close());
  frame = document.createElement("iframe");
  frame.allowFullscreen = true;
  const note = document.createElement("span");
  note.className = "wait";
  note.textContent = "The scan can take a few seconds to appear.";
  bar.append(heading, note, external, close);
  dialog.append(bar, frame);
  dialog.addEventListener("close", () => { frame.remove(); if (opener) opener.focus(); });
  document.body.append(dialog);
}
function openReader(item, leaf, label, href, query) {
  if (!dialog) makeDialog();
  opener = document.activeElement;
  heading.textContent = label;
  external.href = href;
  // a new iframe each time, so the reader does not add entries to the page history
  const next = frame.cloneNode();
  next.title = "Page viewer: " + label;
  const mode = window.innerWidth < 700 ? "1up" : "2up";
  next.src = "https://archive.org/embed/" + encodeURIComponent(item) + "?ui=embed#page/n" + Number(leaf) +
    "/mode/" + mode + (query ? "/search/" + encodeURIComponent(query) : "");
  if (frame.parentNode) frame.remove();
  frame = next;
  dialog.append(frame);
  dialog.showModal();
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-item]");
  if (!a || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || !window.HTMLDialogElement) return;
  e.preventDefault();
  openReader(a.dataset.item, a.dataset.leaf, a.dataset.label, a.href, a.dataset.query);
});

const fold = (s) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// ---- filter and sort a list of articles
for (const form of document.querySelectorAll("form[data-filter]")) {
  const list = document.querySelector("[data-list]");
  const rows = [...list.children];
  const text = rows.map((r) => fold(r.textContent));
  const count = form.querySelector(".count");
  const apply = () => {
    const words = fold(form.f.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    rows.forEach((r, i) => {
      const ok = (!form.y.value || r.dataset.year === form.y.value) && words.every((w) => text[i].includes(w));
      r.hidden = !ok;
      shown += ok;
    });
    const order = form.o.value === "new" ? [...rows].reverse() : rows;
    list.append(...order);
    count.textContent = shown + (shown === 1 ? " article" : " articles");
    const url = new URL(location.href);
    for (const k of ["f", "y", "o"]) {
      if (form[k].value && form[k].value !== "old") url.searchParams.set(k, form[k].value);
      else url.searchParams.delete(k);
    }
    history.replaceState(null, "", url);
  };
  const params = new URLSearchParams(location.search);
  for (const k of ["f", "y", "o"]) if (params.get(k)) form[k].value = params.get(k);
  form.hidden = false;
  form.addEventListener("input", apply);
  form.addEventListener("submit", (e) => e.preventDefault());
  if (location.search) apply();
}

// ---- filter the name lists
for (const form of document.querySelectorAll("form[data-names]")) {
  const rows = [...document.querySelectorAll("ul.names:not(.ranked) > li, ul.people > li")];
  const ranked = document.querySelector("ul.ranked");
  const count = form.querySelector(".count");
  const text = rows.map((r) => fold((r.querySelector("summary") || r).textContent));
  const apply = () => {
    const words = fold(form.f.value).split(/\s+/).filter(Boolean);
    const kind = form.k ? form.k.value : "";
    let shown = 0;
    rows.forEach((r, i) => {
      const ok = (!kind || r.dataset.kind === kind) && words.every((w) => text[i].includes(w));
      r.hidden = !ok;
      shown += ok;
    });
    const byCount = form.o && form.o.value === "count";
    if (ranked) {
      ranked.hidden = !byCount;
      ranked.textContent = "";
      if (byCount) {
        rows.filter((r) => !r.hidden).sort((a, b) => b.dataset.count - a.dataset.count)
          .forEach((r) => ranked.append(r.cloneNode(true)));
      }
      for (const s of document.querySelectorAll("section.letter")) s.hidden = byCount || !s.querySelector("li:not([hidden])");
      document.querySelector(".jump").hidden = byCount;
    }
    count.textContent = shown + (shown === 1 ? " name" : " names");
  };
  form.hidden = false;
  form.addEventListener("input", apply);
  form.addEventListener("submit", (e) => e.preventDefault());
}

// ---- random article
const random = document.querySelector("[data-random]");
if (random) {
  random.hidden = false;
  random.addEventListener("click", async () => {
    const data = await (await fetch(ROOT + "data/articles.json")).json();
    const pool = data.articles.filter((a) => a[4] !== "Letters");
    const a = pool[Math.floor(Math.random() * pool.length)];
    const issue = data.issues[a[0]];
    openReader(issue[0], a[1], a[2] + ", " + issue[1],
      "https://archive.org/details/" + issue[0] + "/page/n" + a[1] + "/mode/2up");
  });
}

// ---- front page: show the cover of the issue under the pointer or the keyboard focus
const preview = document.querySelector("a.preview");
if (preview) {
  const img = preview.querySelector("img");
  const name = preview.querySelector("strong");
  const line = preview.querySelector("span");
  let on = document.querySelector(".yr a.on");
  const show = (e) => {
    const a = e.target.closest("a[data-cover]");
    if (!a || a === on) return;
    if (on) on.classList.remove("on");
    on = a;
    a.classList.add("on");
    img.src = ROOT + a.dataset.cover;
    img.height = Number(a.dataset.h);
    preview.href = a.href;
    name.textContent = a.dataset.label;
    line.textContent = a.dataset.line;
  };
  const years = document.querySelector(".years");
  years.addEventListener("mouseover", show);
  years.addEventListener("focusin", show);
}
