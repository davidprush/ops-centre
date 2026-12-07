/* ops-web 0.10.0 (S19): the Grok Bot window. Theme toggle, a quiet refresh every 10 s (GET /grokbot/partial), roster
   rows that select with click or Enter (?gb=), and the window's actions: each button posts JSON to /api/grokbot/<op>
   with the page's CSRF token; a file dropped on the drop zone (or chosen with Enter) is posted as bytes to
   /api/grokbot/upload. Files over 25 MB are refused here before anything is sent (the server refuses them too). */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'ops-web-theme';
  var MAX = 25 * 1024 * 1024;
  function ensureSlateToggle(t) {
    var nav = document.querySelector('.theme-toggle');
    if (!nav) { return; }
    var existing = nav.querySelector('[data-theme-set="slate"]');
    if (t === 'slate') {
      if (!existing) {
        var a = document.createElement('a');
        a.setAttribute('href', '?theme=slate');
        a.setAttribute('data-theme-set', 'slate');
        a.setAttribute('data-theme-injected', 'true');
        a.textContent = 'Slate';
        nav.appendChild(a);
      }
      return;
    }
    if (existing && existing.getAttribute('data-theme-injected') === 'true') { existing.remove(); }
  }
  function mark() {
    var t = root.getAttribute('data-theme');
    ensureSlateToggle(t);
    if (typeof window !== 'undefined' && window.opsTheme) {  // 0.14.1 (item 12)
      var tl = document.querySelectorAll('a[href*="theme="]:not([data-theme-set])');
      for (var x = 0; x < tl.length; x++) { tl[x].setAttribute('href', window.opsTheme.strip(tl[x].getAttribute('href'))); }
    }
    var links = document.querySelectorAll('[data-theme-set]');
    for (var i = 0; i < links.length; i++) {
      if (links[i].getAttribute('data-theme-set') === t) { links[i].setAttribute('aria-current', 'true'); } else { links[i].removeAttribute('aria-current'); }
    }
  }
  function csrf() {
    var m = document.querySelector('meta[name="ops-csrf"]');
    return m ? m.getAttribute('content') : '';
  }
  function say(text) {
    var s = document.querySelector('.glast');
    if (s) { var li = document.createElement('li'); li.textContent = text; s.insertBefore(li, s.firstChild); }
  }
  function done(r) {
    return r.json().then(function (j) { say(j.result || j.error || j.why || ('HTTP ' + r.status)); refresh(); });
  }
  function post(op, body) {
    if (!csrf()) { say('The Grok Bot window is read-only here (no --grokbot-config).'); return; }
    fetch('/api/grokbot/' + op, { method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-Ops-CSRF': csrf() }, body: JSON.stringify(body) })
      .then(done).catch(function () { say('ops-web did not answer.'); });
  }
  function upload(file) {
    if (!file) { return; }
    if (file.size > MAX) { say('refused before copy: the file is over the 25 MB limit; nothing was sent'); return; }
    if (!csrf()) { say('The Grok Bot window is read-only here (no --grokbot-config).'); return; }
    fetch('/api/grokbot/upload', { method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/octet-stream', 'X-Ops-CSRF': csrf(), 'X-Ops-Name': encodeURIComponent(file.name) },
      body: file }).then(done).catch(function () { say('ops-web did not answer.'); });
  }
  function pick(name) {
    var q = new URLSearchParams(location.search);
    q.delete('theme');  // 0.14.1 (item 12)
    if (name) { q.set('gb', name); } else { q.delete('gb'); }
    location.href = '/grokbot?' + q.toString();
  }
  function act(btn) {
    var op = btn.getAttribute('data-gact');
    if (op === 'download') { post(op, { file: btn.getAttribute('data-f'), dest: (document.getElementById('gdest') || {}).value || '' }); }
    else if (op === 'open-page') { post(op, { i: Number(btn.getAttribute('data-i')) }); }
    else if (op === 'wake-setting') { post(op, { on: btn.getAttribute('data-on') === '1' }); }
    else { post(op, {}); }
  }
  if (typeof window !== 'undefined' && window.opsTheme) { window.opsTheme.onChange(function () { mark(); }); }
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest ? ev.target.closest('[data-theme-set]') : null;
    if (a) {
      ev.preventDefault();
      var t = a.getAttribute('data-theme-set');
      if (typeof window !== 'undefined' && window.opsTheme) { window.opsTheme.set(t); } else {
        root.setAttribute('data-theme', t);
        try { localStorage.setItem(KEY, t); } catch (e) { /* ignore */ }
      }
      mark(); return;
    }
    var btn = ev.target.closest ? ev.target.closest('button[data-gact]') : null;
    if (btn) { act(btn); return; }
    if (ev.target.closest && ev.target.closest('.gdrop')) { var f = document.getElementById('gfile'); if (f) { f.click(); } return; }
    var row = ev.target.closest ? ev.target.closest('tr[data-gb]') : null;
    if (row) { pick(row.getAttribute('data-gb')); }
  });
  document.addEventListener('keydown', function (ev) {
    var t = ev.target;
    if (ev.key !== 'Enter' || !t || !t.matches) { return; }
    if (t.matches('tr[data-gb]')) { pick(t.getAttribute('data-gb')); ev.preventDefault(); }
    else if (t.matches('.gdrop')) { var f = document.getElementById('gfile'); if (f) { f.click(); } ev.preventDefault(); }
  });
  document.addEventListener('change', function (ev) {
    if (ev.target && ev.target.id === 'gfile') { upload(ev.target.files[0]); ev.target.value = ''; }
  });
  document.addEventListener('dragover', function (ev) {
    if (ev.target.closest && ev.target.closest('.gdrop')) { ev.preventDefault(); ev.target.closest('.gdrop').classList.add('over'); }
  });
  document.addEventListener('dragleave', function (ev) {
    var z = ev.target.closest ? ev.target.closest('.gdrop') : null; if (z) { z.classList.remove('over'); }
  });
  document.addEventListener('drop', function (ev) {
    var z = ev.target.closest ? ev.target.closest('.gdrop') : null;
    if (!z) { return; }
    ev.preventDefault(); z.classList.remove('over');
    if (ev.dataTransfer && ev.dataTransfer.files.length) { upload(ev.dataTransfer.files[0]); }
  });
  mark();
  try {
    new PerformanceObserver(function (list) {
      list.getEntries().forEach(function (en) {
        if (en.name === 'first-contentful-paint') { root.setAttribute('data-fcp-ms', String(Math.round(en.startTime))); }
      });
    }).observe({ type: 'paint', buffered: true });
  } catch (e) { /* paint timing unsupported */ }
  var etag = null;
  var every = Number(root.getAttribute('data-refresh-ms')) || 10000;
  var timer = null;
  function busy() {
    var act = document.activeElement;
    return !!(act && act.tagName === 'INPUT');
  }
  function refresh() {
    var q = new URLSearchParams(location.search);
    q.delete('theme');
    var qs = q.toString();
    var headers = etag ? { 'If-None-Match': etag } : {};
    return fetch((root.getAttribute('data-partial') || '/grokbot/partial') + (qs ? '?' + qs : ''), { cache: 'no-store', headers: headers })
      .then(function (r) {
        if (r.status === 304) { return null; }
        if (!r.ok) { throw new Error('HTTP ' + r.status); }
        etag = r.headers.get('ETag');
        return r.text();
      })
      .then(function (html) {
        root.removeAttribute('data-unreachable');
        if (html !== null && !busy()) { document.getElementById('ops-root').innerHTML = html; mark(); }
      })
      .catch(function () { root.setAttribute('data-unreachable', '1'); });
  }
  function tick() {
    (busy() ? Promise.resolve() : refresh()).then(function () { timer = setTimeout(tick, every); });
  }
  timer = setTimeout(tick, every);
}());
