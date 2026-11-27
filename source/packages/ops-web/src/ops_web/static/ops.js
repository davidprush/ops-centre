/* ops-web 0.2.0: theme toggle and a quiet refresh of the page body every 10 s.
   Read-only: the only requests are GET /partial; no forms, no POST, nothing is sent but the query string. */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'ops-web-theme';
  function mark() {
    var t = root.getAttribute('data-theme');
    var links = document.querySelectorAll('[data-theme-set]');
    for (var i = 0; i < links.length; i++) {
      if (links[i].getAttribute('data-theme-set') === t) { links[i].setAttribute('aria-current', 'true'); }
      else { links[i].removeAttribute('aria-current'); }
    }
  }
  function setTheme(t) {
    if (t !== 'huddy' && t !== 'github-dark') { return; }
    root.setAttribute('data-theme', t);
    try { localStorage.setItem(KEY, t); } catch (e) { /* ignore */ }
    mark();
  }
  document.addEventListener('click', function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('[data-theme-set]') : null;
    if (a) { ev.preventDefault(); setTheme(a.getAttribute('data-theme-set')); }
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
  function tick() {
    var q = new URLSearchParams(location.search);
    q.delete('theme');
    var qs = q.toString();
    var headers = etag ? { 'If-None-Match': etag } : {};
    fetch('/partial' + (qs ? '?' + qs : ''), { cache: 'no-store', headers: headers, method: 'GET' })
      .then(function (r) {
        if (r.status === 304) { return null; }
        if (!r.ok) { throw new Error('HTTP ' + r.status); }
        etag = r.headers.get('ETag');
        return r.text();
      })
      .then(function (html) {
        root.removeAttribute('data-unreachable');
        if (html !== null) {
          document.getElementById('ops-root').innerHTML = html;
          mark();
        }
      })
      .catch(function () { root.setAttribute('data-unreachable', '1'); })
      .then(function () { setTimeout(tick, every); });
  }
  setTimeout(tick, every);
}());
