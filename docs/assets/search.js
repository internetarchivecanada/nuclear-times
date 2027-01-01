/* Search runs in the browser over data/. Text is set with textContent, never as HTML. */
"use strict";
(() => {
  const form = document.getElementById("searchform");
  const status = document.getElementById("status");
  const hits = document.getElementById("hits");
  const pages = document.getElementById("pages");
  const more = document.getElementById("more");
  const STEP = 30;
  let data, shards, results = [], shown = 0, run = 0, terms = [];
  const cache = new Map();
  const fold = (s) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/['’]/g, "");
  const slug = (s) => fold(s).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "x";
  const getJSON = async (url) => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(url + " " + r.status);
    return r.json();
  };
  const el = (tag, props, ...kids) => {
    const n = Object.assign(document.createElement(tag), props || {});
    n.append(...kids);
    return n;
  };
  // wrap matches of the search words in <mark>
  function marked(text) {
    const out = document.createDocumentFragment();
    if (!terms.length) { out.append(text); return out; }
    const re = new RegExp("(" + terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
    text.split(re).forEach((part, i) => out.append(i % 2 ? el("mark", {}, part) : part));
    return out;
  }
  function reader(issue, leaf, label, kids, cls) {
    const a = el("a", { href: "https://archive.org/details/" + issue[0] + "/page/n" + leaf + "/mode/2up", className: cls || "" }, ...kids);
    Object.assign(a.dataset, { item: issue[0], leaf, label });
    if (terms.length) a.dataset.query = terms.join(" ");
    return a;
  }
  // an entry with no issue page is the 1992 anthology, or an issue that survives only in it
  const home = (issue) => (issue[2] ? "issues/" + issue[2] + ".html" : "book.html");
  function articleLi(a) {
    const [n, leaf, title, authors, category, topics, summary, people, , mentions] = a;
    const issue = data.issues[n];
    const li = el("li", { className: "art" }, el("h3", {}, reader(issue, leaf, title + ", " + issue[1], [marked(title)])));
    if (authors.length) {
      const by = el("p", { className: "by" }, "By ");
      authors.forEach((w, i) => by.append(i ? ", " : "", el("a", { href: "writers/" + slug(w) + ".html" }, marked(w))));
      li.append(by);
    }
    li.append(el("p", { className: "sum" }, marked(summary)));
    // say which names matched, since they may not appear anywhere else in the entry
    const words = terms.map(fold);
    const named = [...new Set([...people, ...mentions])].filter((p) => words.some((w) => fold(p).includes(w)));
    if (named.length) {
      const line = el("p", { className: "by" }, "Names: ");
      named.forEach((p, i) => line.append(i ? ", " : "", marked(p)));
      li.append(line);
    }
    const meta = el("p", { className: "meta" },
      el("span", {}, el("a", { href: home(issue) }, issue[1])),
      el("a", { className: "cat", href: "categories/" + slug(category) + ".html" }, category));
    topics.forEach((t) => meta.append(el("a", { className: "tag", href: "topics/" + slug(t) + ".html" }, t)));
    li.append(meta);
    return li;
  }
  function showMore() {
    const list = hits.querySelector("ul");
    const next = results.slice(shown, shown + STEP).map(articleLi);
    list.append(...next);
    shown += next.length;
    more.hidden = shown >= results.length;
    return next[0];
  }
  more.addEventListener("click", () => {
    const first = showMore();
    if (first) first.querySelector("a").focus();
  });

  async function pageSet(word) {
    const key = word.slice(0, 2);
    if (!shards.has(key)) return new Set();
    if (!cache.has(key)) cache.set(key, getJSON("data/words/" + key + ".json"));
    const words = await cache.get(key);
    const found = new Set();
    // words of four letters or more also match longer forms: "freez" finds "freeze"
    for (const w of Object.keys(words)) {
      if (w !== word && !(word.length >= 4 && w.startsWith(word))) continue;
      let at = 0;
      for (const step of words[w]) { at += step; found.add(at); }
    }
    return found;
  }

  async function search() {
    const mine = ++run;
    const q = form.q.value.trim();
    const phrases = [...q.matchAll(/"([^"]+)"/g)].map((m) => fold(m[1]));
    const loose = fold(q.replace(/"[^"]*"/g, " ")).split(/[^a-z0-9]+/).filter(Boolean);
    const need = [...phrases, ...loose];
    terms = [...[...q.matchAll(/"([^"]+)"/g)].map((m) => m[1]), ...q.replace(/"[^"]*"/g, " ").split(/\s+/).filter((w) => w.length > 1)];
    const topic = form.topic.value, category = form.category.value, year = form.year.value;
    const url = new URL(location.pathname, location.origin);
    for (const [k, v] of Object.entries({ q, topic, category, year })) if (v) url.searchParams.set(k, v);
    history.replaceState(null, "", url);

    const scored = [];
    for (const a of data.articles) {
      const [n, , title, authors, cat, topics, summary, people, department, mentions] = a;
      if ((topic && !topics.includes(topic)) || (category && cat !== category) || (year && String(data.issues[n][3]) !== year)) continue;
      const head = fold(title + " " + authors.join(" ") + " " + people.join(" "));
      const all = head + " " + fold(summary + " " + topics.join(" ") + " " + cat + " " + department + " " + mentions.join(" "));
      if (!need.every((w) => all.includes(w))) continue;
      scored.push([need.filter((w) => head.includes(w)).length, a]);
    }
    scored.sort((x, y) => y[0] - x[0]);
    results = scored.map((s) => s[1]);
    shown = 0;
    hits.querySelector("ul").textContent = "";
    hits.hidden = !results.length;
    showMore();

    // page text: only for words, and only the year filter applies
    const words = fold(q).split(/[^a-z0-9]+/).filter((w) => w.length > 2 && !STOP.has(w));
    const list = pages.querySelector("ul");
    list.textContent = "";
    pages.hidden = true;
    let pageCount = 0;
    if (words.length && !topic && !category) {
      status.textContent = "Searching page text…";
      const sets = await Promise.all(words.map(pageSet));
      if (mine !== run) return;
      sets.sort((a, b) => a.size - b.size);
      const found = [...sets[0]].filter((p) => sets.every((s) => s.has(p))).sort((a, b) => a - b);
      const byIssue = new Map();
      for (const p of found) {
        const n = Math.floor(p / 1000);
        if (year && String(data.issues[n][3]) !== year) continue;
        if (!byIssue.has(n)) byIssue.set(n, []);
        byIssue.get(n).push(p % 1000);
        pageCount++;
      }
      for (const [n, leaves] of byIssue) {
        const issue = data.issues[n];
        const li = el("li", {}, el("strong", {}, el("a", { href: home(issue) }, issue[1])), " ");
        leaves.forEach((leaf) => {
          const a = reader(issue, leaf, issue[1] + ", page view " + (leaf + 1), [String(leaf + 1)], "pg");
          a.setAttribute("aria-label", issue[1] + ", page view " + (leaf + 1));
          li.append(a);
        });
        list.append(li);
      }
      pages.hidden = !pageCount;
    }
    const s = (n, w) => n.toLocaleString("en-US") + " " + w + (n === 1 ? "" : "s");
    status.textContent = !q && !topic && !category && !year
      ? s(results.length, "article") + " in all. Type a word or choose a filter."
      : s(results.length, "matching article") + (words.length && !topic && !category ? " and " + s(pageCount, "page") + " with the words." : ".");
  }

  const STOP = new Set("the and for that with this are was were from have has had not but they their them its his her she him you your our out all one can will would could should what when who which there been being more than then into over also some such only other about after before because between through during where these those how any may might must very just like even most much many well here each".split(" "));

  (async () => {
    status.textContent = "Loading…";
    try {
      const [d, s] = await Promise.all([getJSON("data/articles.json"), getJSON("data/shards.json")]);
      data = d;
      shards = new Set(s);
    } catch (err) {
      status.textContent = "The search data did not load. Please reload the page.";
      return;
    }
    const params = new URLSearchParams(location.search);
    for (const k of ["q", "topic", "category", "year"]) if (params.get(k)) form.elements[k].value = params.get(k);
    let timer;
    form.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(search, 250); });
    form.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(timer); search(); });
    search();
  })();
})();
