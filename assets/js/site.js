/* LOEF site script: mobile menu + static search. Vanilla JS, no external services.
   Without JavaScript the full nav list stays visible and search.html explains the limit. */
(function () {
  "use strict";
  var doc = document;

  /* ---------- Mobile menu ---------- */
  var toggle = doc.querySelector(".nav-toggle");
  var panel = doc.getElementById("site-nav");
  function setMenu(open) {
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    panel.classList.toggle("is-open", open);
  }
  if (toggle && panel) {
    toggle.addEventListener("click", function () { setMenu(toggle.getAttribute("aria-expanded") !== "true"); });
    doc.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") { setMenu(false); toggle.focus(); }
    });
  }

  /* ---------- Search ---------- */
  var base = (doc.documentElement.getAttribute("data-base") || "/");
  var index = null, loading = null;
  function norm(s) { return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }
  function load() {
    if (index) return Promise.resolve(index);
    if (!loading) {
      loading = fetch(base + "assets/search-index.json").then(function (r) { return r.json(); }).then(function (rows) {
        rows.forEach(function (r) { r._n = norm(r.n); r._h = norm(r.n + " " + (r.x || "") + " " + (r.k || "") + " " + r.t); });
        index = rows; return rows;
      });
    }
    return loading;
  }
  var typeRank = { Franchise: 0, Player: 1, Championship: 2, Record: 3, Season: 4, Rivalry: 5, Draft: 6, Trade: 7, Page: 8, "Box score": 9 };
  function search(q, limit) {
    var toks = norm(q).split(/\s+/).filter(Boolean);
    if (!toks.length || !index) return [];
    var hits = [];
    index.forEach(function (r) {
      for (var i = 0; i < toks.length; i++) if (r._h.indexOf(toks[i]) === -1) return;
      var score = r._n.indexOf(toks[0]) === 0 ? 0 : (r._n.indexOf(toks[0]) > -1 ? 1 : 2);
      hits.push({ r: r, s: score * 20 + (typeRank[r.t] === undefined ? 10 : typeRank[r.t]) });
    });
    hits.sort(function (a, b) { return a.s - b.s || a.r.n.localeCompare(b.r.n); });
    return hits.slice(0, limit).map(function (h) { return h.r; });
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function rowHtml(r) {
    return '<span class="sr-type">' + esc(r.t) + '</span><span class="sr-name">' + esc(r.n) + '</span>' + (r.x ? '<span class="sr-x">' + esc(r.x) + '</span>' : "");
  }

  /* Header combobox */
  var form = doc.querySelector(".nav-search");
  if (form) {
    var input = form.querySelector("input");
    var list = doc.getElementById("search-results");
    var active = -1, current = [];
    var close = function () { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; };
    var mark = function () {
      Array.prototype.forEach.call(list.children, function (li, i) { li.setAttribute("aria-selected", i === active ? "true" : "false"); });
      if (active >= 0) input.setAttribute("aria-activedescendant", "sr-opt-" + active); else input.removeAttribute("aria-activedescendant");
    };
    var render = function () {
      var q = input.value.trim();
      if (!q) { close(); return; }
      current = search(q, 8);
      if (!current.length) { list.innerHTML = '<li class="sr-empty" role="presentation">No matches</li>'; }
      else list.innerHTML = current.map(function (r, i) { return '<li role="option" id="sr-opt-' + i + '" aria-selected="false"><a tabindex="-1" href="' + base + r.u + '">' + rowHtml(r) + '</a></li>'; }).join("") +
        '<li role="presentation" class="sr-all"><a tabindex="-1" href="' + base + 'search.html?q=' + encodeURIComponent(q) + '">See all results</a></li>';
      list.hidden = false; input.setAttribute("aria-expanded", "true"); active = -1; mark();
    };
    input.addEventListener("focus", load);
    input.addEventListener("input", function () { load().then(render); });
    input.addEventListener("keydown", function (e) {
      if (list.hidden && e.key !== "ArrowDown") return;
      if (e.key === "ArrowDown") { if (list.hidden) { load().then(render); return; } e.preventDefault(); active = Math.min(active + 1, current.length - 1); mark(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); active = Math.max(active - 1, -1); mark(); }
      else if (e.key === "Enter" && active >= 0) { e.preventDefault(); window.location.href = base + current[active].u; }
      else if (e.key === "Escape") { close(); }
    });
    doc.addEventListener("click", function (e) { if (!form.contains(e.target)) close(); });
    form.addEventListener("focusout", function () { setTimeout(function () { if (!form.contains(doc.activeElement)) close(); }, 0); });
  }

  /* Full results page */
  var page = doc.getElementById("search-page");
  if (page) {
    var pin = page.querySelector("input");
    var out = doc.getElementById("search-page-results");
    var status = doc.getElementById("search-status");
    var go = function () {
      var q = pin.value.trim();
      load().then(function () {
        var rows = search(q, 100);
        status.textContent = q ? rows.length + (rows.length === 100 ? "+" : "") + " result" + (rows.length === 1 ? "" : "s") + " for “" + q + "”" : "Type to search.";
        out.innerHTML = rows.map(function (r) { return '<li><a href="' + base + r.u + '">' + rowHtml(r) + '</a></li>'; }).join("");
      });
    };
    var m = /[?&]q=([^&]*)/.exec(location.search);
    if (m) pin.value = decodeURIComponent(m[1].replace(/\+/g, " "));
    pin.addEventListener("input", go);
    page.addEventListener("submit", function (e) { e.preventDefault(); go(); });
    go();
  }
  /* ---------- Dropdown nav groups (button + aria-expanded; Escape, arrows; no-JS shows plain lists) ---------- */
  function qsa(sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); }
  var groups = qsa(".nav-group");
  function setGroup(g, open) { g.querySelector(".nav-btn").setAttribute("aria-expanded", open ? "true" : "false"); }
  function closeGroups(except) { groups.forEach(function (g) { if (g !== except) setGroup(g, false); }); }
  groups.forEach(function (g) {
    var btn = g.querySelector(".nav-btn"), links = qsa(".nav-menu a", g);
    btn.addEventListener("click", function () { var open = btn.getAttribute("aria-expanded") !== "true"; closeGroups(g); setGroup(g, open); });
    btn.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); closeGroups(g); setGroup(g, true); links[0].focus(); }
      else if (e.key === "Escape" && btn.getAttribute("aria-expanded") === "true") { e.stopPropagation(); setGroup(g, false); }
    });
    g.addEventListener("keydown", function (e) {
      if (e.target === btn) return;
      var i = links.indexOf(doc.activeElement);
      if (e.key === "ArrowDown") { e.preventDefault(); links[(i + 1) % links.length].focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); (i <= 0 ? btn : links[i - 1]).focus(); }
      else if (e.key === "Home") { e.preventDefault(); links[0].focus(); }
      else if (e.key === "End") { e.preventDefault(); links[links.length - 1].focus(); }
      else if (e.key === "Escape") { e.stopPropagation(); setGroup(g, false); btn.focus(); }
    });
    g.addEventListener("focusout", function () { setTimeout(function () { if (!g.contains(doc.activeElement) && window.matchMedia("(min-width: 901px)").matches) setGroup(g, false); }, 0); });
  });
  doc.addEventListener("click", function (e) { if (!e.target.closest || !e.target.closest(".nav-group")) closeGroups(null); });
  /* mark the current page in the nav */
  var here = location.pathname.replace(/index\.html$/, "");
  qsa(".nav a").forEach(function (a) {
    var u = new URL(a.href, location.href);
    if (u.pathname.replace(/index\.html$/, "") === here && !u.hash) {
      a.setAttribute("aria-current", "page");
      var grp = a.closest(".nav-group"); if (grp) grp.querySelector(".nav-btn").classList.add("is-current");
    }
  });

  function showUpdates() {
    try {
      var version = doc.body.dataset.update;
      if (doc.querySelector("[data-read-updates]")) localStorage.setItem("loef:last-update", version);
      var badge = doc.querySelector(".update-flag");
      if (badge) badge.hidden = localStorage.getItem("loef:last-update") === version;
    } catch (_) { /* Storage is optional. */ }
  }
  showUpdates();
  window.addEventListener("pageshow", showUpdates);
  /* ---------- Sortable tables (button headers, aria-sort) ---------- */
  function cellValue(td, numeric) {
    var v = td ? (td.getAttribute("data-v") || td.textContent).trim() : "";
    if (!numeric) return v.toLowerCase();
    var m = /^-?[\d,]*\.?\d+/.exec(v.replace(/^\+/, ""));
    return m ? parseFloat(m[0].replace(/,/g, "")) : -Infinity;
  }
  var params = new URLSearchParams(location.search);
  function saveParams() {
    var q = params.toString();
    history.replaceState(history.state, "", location.pathname + (q ? "?" + q : "") + location.hash);
  }
  qsa("table.sortable").forEach(function (table, ti) {
    var heads = qsa("thead th", table), body = table.tBodies[0];
    if (!body) return;
    var rows0 = qsa("tr", body);
    rows0.forEach(function (r, i) { r._i = i; });
    function sortBy(idx, dir, th) {
      var numeric = heads[idx].classList.contains("num");
      var rows = qsa("tr", body);
      rows.sort(function (a, b) {
        var x = cellValue(a.cells[idx], numeric), y = cellValue(b.cells[idx], numeric), c;
        c = numeric ? (x - y) : String(x).localeCompare(String(y), undefined, { numeric: true });
        if (x === y) c = 0;
        return (dir === "ascending" ? c : -c) || (a._i - b._i);
      });
      rows.forEach(function (r) { body.appendChild(r); });
      heads.forEach(function (h) { h.removeAttribute("aria-sort"); });
      th.setAttribute("aria-sort", dir);
    }
    heads.forEach(function (th, idx) {
      var label = th.textContent.trim();
      if (!label || th.colSpan > 1 || th.querySelector(".sr-only") && label === th.querySelector(".sr-only").textContent.trim()) return;
      var btn = doc.createElement("button");
      btn.type = "button"; btn.className = "sort-btn";
      btn.innerHTML = "<span></span><span class=\"sort-ind\" aria-hidden=\"true\"></span>";
      btn.firstChild.textContent = label;
      th.textContent = ""; th.appendChild(btn);
      btn.addEventListener("click", function () {
        var dir = th.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
        if (!th.hasAttribute("aria-sort") && th.classList.contains("num") && !/^(rk|rnd|pick|season|week)/i.test(label)) dir = "descending";
        sortBy(idx, dir, th);
        if (table.id) { params.set("sort", idx + ":" + dir); saveParams(); }
      });
    });
    var sp = table.id && params.get("sort");
    if (sp) { var parts = sp.split(":"), ix = parseInt(parts[0], 10); if (heads[ix] && heads[ix].querySelector(".sort-btn")) sortBy(ix, parts[1] === "descending" ? "descending" : "ascending", heads[ix]); }
  });

  /* ---------- Client-side filters (URL query keeps state; back button restores it) ---------- */
  qsa("form.filters").forEach(function (f) {
    var target = doc.querySelector(f.getAttribute("data-filter-target"));
    if (!target) return;
    var items = target.tagName === "TABLE" ? qsa("tbody tr", target) : qsa(":scope > *", target);
    var ctrls = qsa("select, input", f), count = f.querySelector(".filter-count");
    ctrls.forEach(function (c) { var v = params.get(c.name); if (v !== null) c.value = v; });
    function apply() {
      var shown = 0;
      items.forEach(function (it) {
        var ok = ctrls.every(function (c) {
          var v = c.value.trim();
          if (!v) return true;
          if (c.name === "q") return (it.getAttribute("data-q") || "").indexOf(v.toLowerCase()) > -1;
          return (it.getAttribute("data-" + c.name) || "").split(" ").indexOf(v) > -1;
        });
        if (ok) { it.removeAttribute("data-filter-hidden"); shown++; } else it.setAttribute("data-filter-hidden", "");
      });
      count.textContent = "Showing " + shown + " of " + items.length;
    }
    function sync() { ctrls.forEach(function (c) { if (c.value.trim()) params.set(c.name, c.value.trim()); else params.delete(c.name); }); saveParams(); apply(); }
    ctrls.forEach(function (c) { c.addEventListener(c.tagName === "SELECT" ? "change" : "input", sync); });
    f.addEventListener("submit", function (e) { e.preventDefault(); });
    var reset = f.querySelector(".filter-reset");
    if (reset) reset.addEventListener("click", function () { ctrls.forEach(function (c) { c.value = ""; }); sync(); });
    f.hidden = false; apply();
  });

  /* ---------- Scroll position restore on Back (sessionStorage) ---------- */
  (function () {
    var key = "leof:scroll:" + location.pathname + location.search, timer = null;
    try {
      var nav = (performance.getEntriesByType && performance.getEntriesByType("navigation")[0]) || {};
      if ("scrollRestoration" in history) history.scrollRestoration = "manual";
      var saved = sessionStorage.getItem(key);
      if (saved !== null && (nav.type === "back_forward" || nav.type === "reload")) {
        var y = parseInt(saved, 10);
        requestAnimationFrame(function () { requestAnimationFrame(function () { window.scrollTo(0, y); }); });
        setTimeout(function () { if (Math.abs(window.scrollY - y) > 4) window.scrollTo(0, y); }, 250);
      } else if (location.hash) {
        var el = doc.getElementById(decodeURIComponent(location.hash.slice(1)));
        if (el) el.scrollIntoView();
      }
      var save = function () { sessionStorage.setItem(key, String(Math.round(window.scrollY))); };
      window.addEventListener("scroll", function () { clearTimeout(timer); timer = setTimeout(save, 120); }, { passive: true });
      window.addEventListener("pagehide", save);
      doc.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("a")) save(); }, true);
    } catch (err) { /* storage unavailable: browser default applies */ }
  })();
})();

(function () {
  function showTeam() {
    var el = document.getElementById(location.hash.slice(1));
    if (el && el.matches('details.hon-team')) el.open = true;
  }
  window.addEventListener('hashchange', showTeam);
  document.addEventListener("click", function (e) {
    var link = e.target.closest('a[href^="#team-"]');
    if (link && link.hash === location.hash) showTeam();
  });
  showTeam();
})();

(function () {
  const button = document.getElementById('copy-note');
  if (!button) return;
  button.hidden = false;
  button.addEventListener('click', async function () {
    const note = document.getElementById('feedback-text');
    const status = document.getElementById('copy-status');
    try {
      await navigator.clipboard.writeText(note.value);
      status.textContent = 'Copied. Paste into a private Sleeper message.';
    } catch {
      note.focus();
      note.select();
      status.textContent = 'Message selected. Use Copy on your device.';
    }
  });
})();
