/* ops-web 0.2.0: apply the saved theme before first paint (client-side only; nothing is sent anywhere).
   0.14.1 (item 12): ONE source of truth. The saved choice (localStorage ops-web-theme) decides the theme. A ?theme=
   in the address is a choice (a theme link, Ops.app's View > Theme): it is saved, applied and dropped from the
   address, so no later navigation can carry an old theme back to the server. Every change goes through
   window.opsTheme.set: it saves, tells Ops.app (its View > Theme tick follows) and the page's own listeners; other
   tabs follow through the storage event. Ops.app pushes its menu choice with window.opsSetTheme. */
(function () {
  'use strict';
  var KEY = 'ops-web-theme';
  var root = document.documentElement;
  var fns = [];
  function canon(t) { if (t === 'github-dark') { return 'slate'; } return t === 'huddy' || t === 'slate' ? t : ''; }
  function saved() { try { return canon(localStorage.getItem(KEY)); } catch (e) { return ''; } }
  function save(t) { try { if (localStorage.getItem(KEY) !== t) { localStorage.setItem(KEY, t); } } catch (e) { /* storage may be unavailable */ } }
  function strip(href) {
    try {
      var u = new URL(href, location.href);
      if (u.origin !== location.origin || !u.searchParams.has('theme')) { return href; }
      u.searchParams.delete('theme');
      var s = u.searchParams.toString();
      return u.pathname + (s ? '?' + s : '') + u.hash;
    } catch (e) { return href; }
  }
  function tell(t) {
    try { window.webkit.messageHandlers.opsTheme.postMessage(t); } catch (e) { /* not inside Ops.app */ }
  }
  function apply(t, from) {
    t = canon(t);
    if (!t) { return false; }
    root.setAttribute('data-theme', t);
    if (from !== 'storage') { save(t); }
    if (from === 'page') { tell(t); }
    for (var i = 0; i < fns.length; i++) { try { fns[i](t); } catch (e) { /* a listener must not stop the others */ } }
    return true;
  }
  var asked = '';
  try { asked = canon(new URLSearchParams(location.search).get('theme')); } catch (e) { asked = ''; }
  var first = asked || saved() || canon(root.getAttribute('data-theme')) || 'huddy';
  root.setAttribute('data-theme', first);
  if (asked) {
    save(asked);
    try { history.replaceState(history.state, '', strip(location.href)); } catch (e) { /* ignore */ }
  }
  window.opsTheme = {
    get: function () { return canon(root.getAttribute('data-theme')) || 'huddy'; },
    set: function (t) { return apply(t, 'page'); },
    strip: strip,
    onChange: function (f) { fns.push(f); }
  };
  window.opsSetTheme = function (t) { return apply(t, 'app'); };
  window.addEventListener('storage', function (ev) {
    if (ev.key === KEY && canon(ev.newValue) && canon(ev.newValue) !== window.opsTheme.get()) { apply(ev.newValue, 'storage'); }
  });
  tell(first);
}());

/* ops-web 0.14.5: the current view (tab) before first paint, on the main page only. ?view= in the address wins, then
   the saved view (localStorage ops-web-view), then Fleet. The computer page needs a ?select=; without one it opens the
   last selected computer (ops-web-select) or Fleet. Nothing is sent anywhere. */
(function () {
  'use strict';
  if (location.pathname !== '/') { return; }
  var V = ['fleet', 'actions', 'models', 'status', 'keys', 'deploy', 'computer'];
  var KEY = 'ops-web-view', SK = 'ops-web-select';
  var root = document.documentElement;
  function ok(v) { return V.indexOf(v) >= 0 ? v : ''; }
  function get(k) { try { return localStorage.getItem(k) || ''; } catch (e) { return ''; } }
  function put(k, v) { try { if (localStorage.getItem(k) !== v) { localStorage.setItem(k, v); } } catch (e) { /* ignore */ } }
  var q;
  try { q = new URLSearchParams(location.search); } catch (e) { return; }
  var sel = (q.get('select') || '').slice(0, 48);
  var v = ok(q.get('view') || '') || ok(get(KEY)) || 'fleet';
  if (v === 'computer' && !sel) {
    var last = get(SK);
    if (last && /^[a-z0-9-]+$/.test(last)) {
      q.set('select', last); q.set('view', 'computer');
      location.replace('/?' + q.toString() + location.hash);
    } else { v = 'fleet'; }
  }
  root.setAttribute('data-view', v);
  put(KEY, v);
  if (sel) { put(SK, sel); }
}());
