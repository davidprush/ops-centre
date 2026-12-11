/* ops-web 0.11.0: theme toggle (S24: opt-in HUDdy Slate too), a quiet refresh of the page body every 10 s and the S15 GUI actions.
   GET /partial for the refresh. The only POSTs go to /api/actions/* with the page's CSRF token (X-Ops-CSRF) and the
   same-origin session cookie: they create a plan, record a typed approval or ask the engine to execute / cancel.
   A drop (Pointer Events: mouse or touch) or the keyboard path (m, then Enter) only opens a plan.
   S16: Keys-card buttons (data-kact) open SSHush's own preview through the same plan endpoint; rows select with
   click or Enter (?krow=). The two actions coming with SSHush 1.1.1 are disabled spans: no handler.
   S17: Deploy-card buttons (data-dact) open a dry-run plan; rows select with click or Enter (?drow=); each settings
   row's checkbox posts its own acknowledgement (ack); Undo (data-op="undo") opens the undo plan. The hidden action
   field forms and the Keys host fields are built here (same markup as before, kept out of /partial).
   S18: Research-card buttons (data-ract) open a research plan with the card's question / attach / wake fields; rows
   select with click or Enter (?rrow=); approve / execute / cancel go through the same gr- plan endpoints. */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'ops-web-theme';
  var FIELDS = { rename: [['new_name', 'New name']], 'change-ip': [['address', 'New address'], ['iface', 'lan or thunderbolt']],
    merge: [['into', 'Merge into (machine)']], remove: [], add: [['machine', 'New machine id'], ['address', 'Address']] };
  var KF = '<span class="kfields"><input class="kfld" data-key="host" aria-label="Target host (fleet member name)" ' +
    'placeholder="host (member name)"><input class="kfld" data-key="via" placeholder="lan or tb">' +
    '<button class="act kact" data-kact="keys-install">Install on host</button>' +
    '<button class="act kact" data-kact="keys-remove">Remove from host</button></span>';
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
    // 0.14.1 (item 12): links rendered with ?theme= (filters, rows) lose it: the saved choice decides
    if (typeof window !== 'undefined' && window.opsTheme) {
      var tl = document.querySelectorAll('a[href*="theme="]:not([data-theme-set])');
      for (var x = 0; x < tl.length; x++) { tl[x].setAttribute('href', window.opsTheme.strip(tl[x].getAttribute('href'))); }
    }
    var links = document.querySelectorAll('[data-theme-set]');
    for (var i = 0; i < links.length; i++) {
      if (links[i].getAttribute('data-theme-set') === t) { links[i].setAttribute('aria-current', 'true'); }
      else { links[i].removeAttribute('aria-current'); }
    }
    // text inputs: no autofill, no spellcheck (set here so the markup stays small)
    var tools = document.querySelector('.menu.tools');
    if (tools && !document.querySelector('.fields')) {
      tools.insertAdjacentHTML('afterend', Object.keys(FIELDS).map(function (aid) {
        return '<div class="fields" data-for="' + aid + '" hidden>' + FIELDS[aid].map(function (f) {
          return '<input class="fld" data-key="' + f[0] + '" placeholder="' + f[1] + '">';
        }).join('') + (FIELDS[aid].length ? '' : '<span class="fnote">Removes the selected machine from the dry-run ' +
          'fleet; nothing to type.</span>') + '<button class="act primary" data-op="plan" data-act="' + aid +
          '">Preview plan</button></div>';
      }).join(''));
    }
    keyReasons();
    var kf = document.querySelector('[data-kf]');
    if (kf && !kf.firstChild) { kf.innerHTML = KF; }
    var ins = document.querySelectorAll('input');
    for (var j = 0; j < ins.length; j++) { ins[j].autocomplete = 'off'; ins[j].spellcheck = false; }
  }
  /* 0.14.1: a disabled Keys button says why (its title, and one visible line: WebKit shows no tooltip on a disabled
     button). Copy public key is off only with no key selected; Rekey / Retire off with a key selected means it is
     retired; Undo rekey off with a key selected means no rekey is pending. */
  function keyReasons() {
    var bar = document.querySelector('#keys .kbar');
    if (!bar || bar.getAttribute('data-why') === '1') { return; }
    var picked = !!document.querySelector('#keys button[data-kact="keys-copy-public"]:not([disabled])');
    var names = { 'keys-rekey': 'Rekey', 'keys-undo-rekey': 'Undo rekey', 'keys-copy-public': 'Copy public key', 'keys-retire': 'Retire' };
    var by = {}, order = [], k, b, why;
    for (k in names) {
      if (!Object.prototype.hasOwnProperty.call(names, k)) { continue; }
      b = bar.querySelector('button[data-kact="' + k + '"][disabled]');
      if (!b) { continue; }
      why = !picked ? 'select a key first' : k === 'keys-undo-rekey' ? 'the selected key has no pending rekey' : 'the selected key is retired';
      b.title = why;
      if (!by[why]) { by[why] = []; order.push(why); }
      by[why].push(names[k]);
    }
    bar.setAttribute('data-why', '1');
    if (!order.length) { return; }
    var p = document.createElement('p');
    p.className = 'knote kwhy';
    p.textContent = order.map(function (w) { return by[w].join(', ') + ': ' + w + '.'; }).join(' ');
    bar.parentNode.insertBefore(p, bar.nextSibling);
  }
  function setTheme(t) {
    if (t === 'github-dark') { t = 'slate'; }  /* 0.14.0: GitHub Dark is gone; a saved github-dark opens Slate */
    if (t !== 'huddy' && t !== 'slate') { return; }
    if (typeof window !== 'undefined' && window.opsTheme) { window.opsTheme.set(t); } else {
      root.setAttribute('data-theme', t);
      try { localStorage.setItem(KEY, t); } catch (e) { /* ignore */ }
    }
    mark();
  }
  function csrf() {
    var m = document.querySelector('meta[name="ops-csrf"]');
    return m ? m.getAttribute('content') : '';
  }
  function status(text) {
    var s = document.querySelector('.drag-status');
    if (s) { s.textContent = text; }
  }
  function go(params) {
    var q = new URLSearchParams(location.search);
    q.delete('theme');  // 0.14.1 (item 12): never carry a theme in the address
    var cv = document.documentElement.getAttribute('data-view');  // 0.14.5: the current view goes along
    if (cv && !Object.prototype.hasOwnProperty.call(params, 'view')) { q.set('view', cv); }
    Object.keys(params).forEach(function (k) { if (params[k]) { q.set(k, params[k]); } else { q.delete(k); } });
    location.href = '/?' + q.toString() + (params.action ? '#approval' : '');
  }
  function post(op, body) {
    return fetch('/api/actions/' + op, {
      method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-Ops-CSRF': csrf() }, body: JSON.stringify(body)
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, status: r.status, json: j }; }); });
  }
  function pickParams(el) {
    /* 0.14.5: a machine card opens that computer's own page; a row in the Computer actions list selects it and keeps
       the current view (the computer page follows it) */
    var id = el.getAttribute('data-host') || el.getAttribute('data-select');
    var cv = document.documentElement.getAttribute('data-view');
    if (!cv) { return { select: id, action: '' }; }
    return { select: id, action: '', view: el.matches('.card[data-host]') ? 'computer' : cv };
  }
  function selected() {
    return new URLSearchParams(location.search).get('select') || '';
  }
  function planMove(chip, card, via) {
    if (!csrf()) { status('Actions are off on this ops-web.'); return; }
    post('plan', { kind: 'move', via: via, role: chip.getAttribute('data-role'),
      role_class: chip.classList[1], target: card.getAttribute('data-host') })
      .then(function (r) {
        if (r.ok) { go({ action: r.json.id }); } else { status('Refused: ' + (r.json.error || r.json.why || r.status)); }
      }).catch(function () { status('ops-web did not answer.'); });
  }
  /* ---- drag and drop with Pointer Events (mouse and touch) ---- */
  var drag = null;
  function dropCard(x, y, from) {  /* 0.14.1 (item 15): the source card is passed in; endDrag has already cleared drag */
    var el = document.elementFromPoint(x, y);
    var c = el && el.closest ? el.closest('.card[data-host]') : null;
    return c && c.getAttribute('data-drop') === 'true' && c !== from ? c : null;
  }
  document.addEventListener('pointerdown', function (ev) {
    var chip = ev.target && ev.target.closest ? ev.target.closest('.role[data-role]') : null;
    if (!chip) { return; }
    if (chip.getAttribute('data-pinned') === 'true') {
      status(chip.getAttribute('data-role') + ' is pinned: pinned roles never move.'); return;
    }
    if (chip.getAttribute('data-movable') !== 'true') { return; }
    ev.preventDefault();
    var ghost = chip.cloneNode(true);
    ghost.classList.add('drag-ghost');
    ghost.style.left = ev.clientX + 'px'; ghost.style.top = ev.clientY + 'px';
    document.body.appendChild(ghost);
    chip.classList.add('ghost');
    drag = { chip: chip, ghost: ghost, from: chip.closest('.card'), type: ev.pointerType || 'mouse', over: null };
    status(chip.getAttribute('data-role') + ' \u00b7 drag in progress');
  });
  document.addEventListener('pointermove', function (ev) {
    if (!drag) { return; }
    drag.ghost.style.left = ev.clientX + 'px'; drag.ghost.style.top = ev.clientY + 'px';
    var c = dropCard(ev.clientX, ev.clientY, drag.from);
    if (drag.over && drag.over !== c) { drag.over.classList.remove('drop-target'); }
    if (c) { c.classList.add('drop-target'); }
    drag.over = c;
  });
  function endDrag(ev, cancelled) {
    if (!drag) { return; }
    var d = drag; drag = null;
    d.ghost.remove(); d.chip.classList.remove('ghost');
    if (d.over) { d.over.classList.remove('drop-target'); }
    var c = cancelled ? null : dropCard(ev.clientX, ev.clientY, d.from);
    if (c) { planMove(d.chip, c, d.type === 'touch' ? 'drag-touch' : 'drag-mouse'); }
    else { status('Drag cancelled: drop on a machine that accepts roles.'); }
  }
  document.addEventListener('pointerup', function (ev) { endDrag(ev, false); });
  document.addEventListener('pointercancel', function (ev) { endDrag(ev, true); });
  /* ---- keyboard path: focus a role, m = "move to...", arrows / Tab pick the card, Enter plans ---- */
  var kbd = null;
  document.addEventListener('keydown', function (ev) {
    var t = ev.target;
    if (t && (t.tagName === 'INPUT')) {
      if (ev.key === 'Enter' && t.id === 'approve-typed') {
        var b = document.querySelector('[data-op="approve"]'); if (b) { b.click(); }
      }
      return;
    }
    if (ev.key === 'm' && t && t.matches && t.matches('.role[data-role]')) {
      if (t.getAttribute('data-pinned') === 'true') { status(t.getAttribute('data-role') + ' is pinned: it never moves.'); return; }
      if (t.getAttribute('data-movable') !== 'true') { return; }
      // 0.14.5: on the computer page the other cards are hidden: show Fleet so the target cards can be picked
      if (document.documentElement.getAttribute('data-view') === 'computer' && window.opsView) { window.opsView.set('fleet'); }
      var cards = Array.prototype.filter.call(document.querySelectorAll('.card[data-drop="true"]'),
        function (c) { return c !== t.closest('.card'); });
      if (!cards.length) { return; }
      kbd = { chip: t, cards: cards, i: 0 };
      cards[0].classList.add('drop-target'); cards[0].focus();
      status('Move ' + t.getAttribute('data-role') + ' to\u2026 arrows pick a machine, Enter opens the plan, Esc cancels.');
      ev.preventDefault(); return;
    }
    if (kbd && (ev.key === 'ArrowRight' || ev.key === 'ArrowDown' || ev.key === 'ArrowLeft' || ev.key === 'ArrowUp')) {
      kbd.cards[kbd.i].classList.remove('drop-target');
      kbd.i = (kbd.i + (ev.key === 'ArrowRight' || ev.key === 'ArrowDown' ? 1 : kbd.cards.length - 1)) % kbd.cards.length;
      kbd.cards[kbd.i].classList.add('drop-target'); kbd.cards[kbd.i].focus(); ev.preventDefault(); return;
    }
    if (kbd && ev.key === 'Escape') { kbd.cards[kbd.i].classList.remove('drop-target'); kbd = null; status('Cancelled.'); return; }
    if (kbd && ev.key === 'Enter') { var k = kbd; kbd = null; planMove(k.chip, k.cards[k.i], 'keyboard'); ev.preventDefault(); return; }
    if (ev.key === 'Enter' && t && t.matches && t.matches('tr[data-drow]')) {
      go({ drow: t.getAttribute('data-drow'), rrow: '', action: '' }); return;
    }
    if (ev.key === 'Enter' && t && t.matches && t.matches('tr[data-rrow]')) {
      go({ rrow: t.getAttribute('data-rrow'), drow: '', krow: '', action: '' }); return;
    }
    if (ev.key === 'Enter' && t && t.matches && t.matches('tr[data-krow]')) {
      go({ krow: t.getAttribute('data-krow'), rrow: '', action: '' }); return;
    }
    if (ev.key === 'Enter' && t && t.matches && t.matches('.card[data-host], .mrow[data-select]')) {
      go(pickParams(t));
    }
    if (ev.key === 'Escape' && !kbd && !drag && document.documentElement.getAttribute('data-view') === 'computer' &&
        !(t && t.tagName === 'INPUT')) {  // 0.14.5: Esc on the computer page goes back to Fleet
      if (window.opsView) { window.opsView.set('fleet'); }
    }
  });
  /* ---- clicks: theme, machine selection, toolbar, approval card ---- */
  document.addEventListener('click', function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('[data-theme-set]') : null;
    if (a) { ev.preventDefault(); setTheme(a.getAttribute('data-theme-set')); return; }
    var cb = ev.target && ev.target.matches && ev.target.matches('input.dack') ? ev.target : null;
    if (cb) {
      var holder = cb.closest('section').querySelector('button[data-id]');
      post('ack', { id: holder ? holder.getAttribute('data-id') : '', item: cb.getAttribute('data-i'), on: cb.checked })
        .then(function (r) { if (!r.ok) { cb.checked = !cb.checked; status('Refused: ' + (r.json.error || r.status)); } })
        .catch(function () { cb.checked = !cb.checked; });
      return;
    }
    var btn = ev.target.closest ? ev.target.closest('button[data-op], button[data-act], button[data-kact], button[data-dact], button[data-ract], button[data-mact], button[data-lact]') : null;
    if (btn) {
      var op = btn.getAttribute('data-op') || (btn.getAttribute('data-kact') || btn.getAttribute('data-dact') || btn.getAttribute('data-ract') || btn.getAttribute('data-mact') || btn.getAttribute('data-lact') ? 'plan' : null);
      if (!op) {
        var f = document.querySelectorAll('.fields');
        for (var i = 0; i < f.length; i++) { f[i].hidden = f[i].getAttribute('data-for') !== btn.getAttribute('data-act'); }
        return;
      }
      var id = btn.getAttribute('data-id');
      var body = { id: id };
      if (op === 'plan' && btn.getAttribute('data-kact')) {
        var params = {};
        Array.prototype.forEach.call(btn.attributes, function (at) {
          if (at.name.indexOf('data-kp-') === 0) { params[at.name.slice(8)] = at.value; }
        });
        var box = btn.closest('.kfields');
        if (box) { box.querySelectorAll('.kfld').forEach(function (inp) { if (inp.value) { params[inp.getAttribute('data-key')] = inp.value; } }); }
        body = { kind: btn.getAttribute('data-kact'), via: 'keys-card', params: params };
      } else if (op === 'plan' && btn.getAttribute('data-dact')) {
        var dp = {};
        Array.prototype.forEach.call(btn.attributes, function (at) {
          if (at.name.indexOf('data-dp-') === 0) { dp[at.name.slice(8)] = at.value; }
        });
        if (!dp.live) { btn.parentNode.querySelectorAll('.dsel').forEach(function (s) { dp[s.getAttribute('data-key')] = s.value; }); }
        if (btn.getAttribute('data-dact') !== 'deploy-brew-diff') { delete dp.other; }
        if (['deploy-brew-install', 'deploy-brew-cleanup'].indexOf(btn.getAttribute('data-dact')) < 0) { delete dp.profile; }
        body = { kind: btn.getAttribute('data-dact'), via: 'deploy-card', params: dp };
      } else if (op === 'plan' && btn.getAttribute('data-mact')) {
        var mp = { model: btn.getAttribute('data-mp-model') || '' };
        if (btn.getAttribute('data-mp-size')) { mp.size_gb = btn.getAttribute('data-mp-size'); }
        body = { kind: btn.getAttribute('data-mact'), via: 'models-card', params: mp };
      } else if (op === 'plan' && btn.getAttribute('data-lact')) {
        body = { kind: btn.getAttribute('data-lact'), via: 'launch-row', params: { host: btn.getAttribute('data-lp-host') || '' } };
      } else if (op === 'plan' && btn.getAttribute('data-ract')) {
        var rp = { host: btn.getAttribute('data-rp-host') || '' };
        btn.closest('section').querySelectorAll('.rfld').forEach(function (f) {
          rp[f.getAttribute('data-key')] = f.type === 'checkbox' ? (f.checked ? '1' : '0') : f.value;
        });
        body = { kind: btn.getAttribute('data-ract'), via: 'research-card', params: rp };
      } else if (op === 'plan') {
        var act = btn.getAttribute('data-act'); var payload = {}; var machine = selected();
        btn.parentNode.querySelectorAll('.fld').forEach(function (inp) {
          if (inp.getAttribute('data-key') === 'machine') { machine = inp.value; } else { payload[inp.getAttribute('data-key')] = inp.value; }
        });
        body = { kind: act, via: 'toolbar', machine: machine, payload: payload };
      }
      if (op === 'approve') { body.typed = (document.getElementById('approve-typed') || {}).value || ''; }
      post(op, body).then(function (r) {
        if (r.ok) { go({ action: r.json.id || id }); } else { status('Refused: ' + (r.json.error || r.json.why || r.status)); }
      }).catch(function () { status('ops-web did not answer.'); });
      return;
    }
    var dr = ev.target.closest ? ev.target.closest('tr[data-drow]') : null;
    if (dr) { go({ drow: dr.getAttribute('data-drow'), rrow: '', action: '' }); return; }
    var rr = ev.target.closest ? ev.target.closest('tr[data-rrow]') : null;
    if (rr) { go({ rrow: rr.getAttribute('data-rrow'), drow: '', krow: '', action: '' }); return; }
    var kr = ev.target.closest ? ev.target.closest('tr[data-krow]') : null;
    if (kr) { go({ krow: kr.getAttribute('data-krow'), rrow: '', action: '' }); return; }
    var pick = ev.target.closest ? ev.target.closest('.card[data-host], .mrow[data-select]') : null;
    if (pick && !(ev.target.closest('.role[data-role]'))) {
      go(pickParams(pick));
    }
  });
  if (root.getAttribute('data-theme') === 'github-dark') { setTheme('slate'); }
  if (typeof window !== 'undefined' && window.opsTheme) { window.opsTheme.onChange(function () { mark(); }); }  // Ops.app's menu, other tabs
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
  function busy() {
    var act = document.activeElement;
    if (drag || kbd || (act && act.tagName === 'INPUT')) { return true; }
    var ins = document.querySelectorAll('#ops-root input');
    for (var i = 0; i < ins.length; i++) { if (ins[i].type !== 'checkbox' && ins[i].value) { return true; } }
    return false;
  }
  function tick() {
    if (busy()) { setTimeout(tick, every); return; }
    var q = new URLSearchParams(location.search);
    q.delete('theme');
    q.delete('view');  // 0.14.5: the view is client-side only; the refresh asks for the same body as before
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
        if (html !== null && !busy()) {
          document.getElementById('ops-root').innerHTML = html;
          mark();
          if (window.opsView) { window.opsView.after(); }
          // 0.14.2 (item 16): place rows and the panel before the next paint, so nothing jumps
          if (window.opsAlignMetrics) { window.opsAlignMetrics(); }
          if (window.opsFitActions) { window.opsFitActions.fit(); }
        }
      })
      .catch(function () { root.setAttribute('data-unreachable', '1'); })
      .then(function () { setTimeout(tick, document.querySelector('#approval[data-state="running"]') ? 1000 : every); });
  }
  setTimeout(tick, every);
}());

/* ops-web 0.14.1: the CPU / RAM / Swap rows line up across the cards that share a row of the grid. A card whose
   address or path line wraps (AlphaPro's "TB to AirHub, AirClient") no longer sits lower than its neighbours: each
   card's metrics block gets the extra top margin that brings it level with the lowest one in its row. Checked again
   on resize and after each quiet refresh. Without script nothing moves (as in 0.14.0). */
(function () {
  'use strict';
  if (!document.querySelectorAll || !document.getElementById) { return; }
  var queued = false;
  function align() {
    queued = false;
    var ms = document.querySelectorAll('.fleet .cards .card > .mts, .fleet .cards .card > .metrics');
    var rows = {}, i, m, key, list, max, d, base;
    for (i = 0; i < ms.length; i++) { if (ms[i].style.marginTop) { ms[i].style.marginTop = ''; } }
    for (i = 0; i < ms.length; i++) {
      m = ms[i];
      if (!m.firstElementChild || !m.parentNode) { continue; }
      key = String(Math.round(m.parentNode.getBoundingClientRect().top));
      (rows[key] = rows[key] || []).push([m, m.getBoundingClientRect().top]);
    }
    for (key in rows) {
      if (!Object.prototype.hasOwnProperty.call(rows, key)) { continue; }
      list = rows[key]; max = 0;
      for (i = 0; i < list.length; i++) { max = Math.max(max, list[i][1]); }
      for (i = 0; i < list.length; i++) {
        d = max - list[i][1];
        if (d > 0.5) {
          base = parseFloat(window.getComputedStyle(list[i][0]).marginTop) || 0;
          list[i][0].style.marginTop = (base + d) + 'px';
        }
      }
    }
  }
  function soon() {
    if (queued) { return; }
    queued = true;
    if (window.requestAnimationFrame) { window.requestAnimationFrame(align); }
    window.setTimeout(align, 120);
  }
  window.opsAlignMetrics = align;
  window.addEventListener('resize', soon);
  window.addEventListener('load', soon);
  align();  /* 0.14.2 (item 16): before first paint, not 120 ms later */
  var root = document.getElementById('ops-root');
  if (root && window.MutationObserver) {
    new window.MutationObserver(soon).observe(root, { childList: true, subtree: true });
  }
  soon();
}());

/* ops-web 0.13.10: below 1600 px the Computer actions panel follows the cards. It is pinned to the bottom of the window
   (class "pin") only while the whole panel fits below every card at the top of the page, so it never covers card content
   (drive rows, app rows, roles), at rest or while scrolling; otherwise it stays in the page after the cards (at
   1440x900 with Computer actions on, for example). Checked again on resize, after each quiet refresh and whenever the
   panel or the cards change size. Without script the panel is never pinned. */
(function () {
  'use strict';
  if (!window.matchMedia || !document.getElementById) { return; }
  var narrow = window.matchMedia('(max-width: 1599px)');
  var GAP = 8;
  var PEEK = 120;  /* 0.13.11: an unpinned panel whose top would show by less than this starts just below the fold */
  var queued = false;
  function shouldPin(cardsBottom, panelHeight, viewHeight, isNarrow) {
    return isNarrow && cardsBottom + panelHeight + GAP <= viewHeight;
  }
  function fit() {
    queued = false;
    var a = document.querySelector('.fleet > .actions');
    // 0.14.1: measured to the bottom of the whole fleet column (cards, link strip, its notes), so a pinned panel
    // never covers the strip's dots, labels or the Temp note
    var cards = document.querySelector('.fleet .flm, .fleet .fleet-main') || document.querySelector('.fleet .cards');
    if (!a) { return; }
    var de = document.documentElement;
    if (de && de.hasAttribute && de.hasAttribute('data-view')) {  // 0.14.5: Computer actions has its own view
      if (a.classList.contains('pin')) { a.classList.remove('pin'); }
      if (a.getAttribute('data-shift')) { a.removeAttribute('data-shift'); a.style.marginTop = ''; }
      return;
    }
    var pin = !!cards && shouldPin(cards.getBoundingClientRect().bottom + window.scrollY, a.offsetHeight,
      window.innerHeight, narrow.matches);
    if (a.classList.contains('pin') !== pin) { a.classList.toggle('pin', pin); }
    if (typeof a.getBoundingClientRect !== 'function' || !a.style) { return; }
    var extra = parseFloat(a.getAttribute('data-shift') || '0') || 0;
    var top = a.getBoundingClientRect().top + window.scrollY - extra;
    var peek = window.innerHeight - top;
    var pos = window.getComputedStyle ? window.getComputedStyle(a).position : '';
    var placed = pos === 'fixed' || pos === 'absolute';  /* positioned by something else: leave it where it is */
    var shift = (!pin && !placed && narrow.matches && peek > 0 && peek < PEEK) ? Math.ceil(peek + GAP) : 0;
    if (shift !== extra) {
      a.setAttribute('data-shift', String(shift));
      a.style.marginTop = shift ? shift + 'px' : '';
    }
  }
  function soon() {
    if (queued) { return; }
    queued = true;
    if (window.requestAnimationFrame) { window.requestAnimationFrame(fit); }
    // a hidden or background window (Ops.app behind another window) gets no animation frames: a short timer as well
    window.setTimeout(fit, 120);
  }
  window.opsFitActions = { shouldPin: shouldPin, fit: fit, PEEK: PEEK };
  window.addEventListener('resize', soon);
  window.addEventListener('load', soon);
  fit();  /* 0.14.2 (item 16): before first paint, not 120 ms later */
  var opsRoot = document.getElementById('ops-root');
  if (opsRoot && window.MutationObserver) {
    new window.MutationObserver(soon).observe(opsRoot, { childList: true, subtree: true, attributes: true,
      attributeFilter: ['hidden', 'class'] });
  }
  if (window.ResizeObserver && document.body) { new window.ResizeObserver(soon).observe(document.body); }
  soon();
}());

/* ops-web 0.14.5: views (tabs) with no page scroll. boot.js picks the view before first paint; here the tabs switch it
   in place (address and saved choice follow), the computer page gets its breadcrumb, switch chips and its own status
   and alerts (copies of that computer's rows from Live system status and the Alerts feed), and a #target in the
   address opens the view that holds it. Checked again after each quiet refresh. */
(function () {
  'use strict';
  var root = document.documentElement;
  if (!root || !root.hasAttribute || !root.hasAttribute('data-view') || !document.querySelector) { return; }
  var KEY = 'ops-web-view';
  function cur() { return root.getAttribute('data-view') || 'fleet'; }
  function sel() { try { return new URLSearchParams(location.search).get('select') || ''; } catch (e) { return ''; } }
  function address(v) {
    try {
      var u = new URL(location.href);
      u.searchParams.set('view', v); u.searchParams.delete('theme');
      history.replaceState(history.state, '', u.pathname + '?' + u.searchParams.toString() + u.hash);
    } catch (e) { /* ignore */ }
  }
  function set(v) {
    if (v === 'computer' && !sel()) { v = 'fleet'; }
    root.setAttribute('data-view', v);
    try { localStorage.setItem(KEY, v); } catch (e) { /* ignore */ }
    address(v);
    after();
    try { window.scrollTo(0, 0); } catch (e) { /* ignore */ }
  }
  function each(q, f) { Array.prototype.forEach.call(document.querySelectorAll(q), f); }
  function after() {
    var v = cur(), s = sel();
    each('.tabbar [role=tab]', function (a) {
      var on = a.getAttribute('data-view-set') === v || (v === 'computer' && a.getAttribute('data-view-set') === 'fleet');
      a.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    var sw = document.querySelector('.tabbar .cswitch');
    if (sw && !sw.firstChild) {  // one chip per machine card, in card order
      each('.cards > .card[data-host]', function (c) {
        var a = document.createElement('a'), id = c.getAttribute('data-host'), n = c.querySelector('.card-name, .cna');
        a.href = '/?select=' + encodeURIComponent(id) + '&view=computer';
        a.setAttribute('data-select-chip', id);
        a.textContent = n ? n.textContent : id;
        sw.appendChild(a);
      });
    }
    each('.tabbar [data-select-chip]', function (a) {
      if (a.getAttribute('data-select-chip') === s) { a.setAttribute('aria-current', 'true'); } else { a.removeAttribute('aria-current'); }
    });
    var card = s ? document.getElementById('m-' + s) : null;
    var nm = card ? card.querySelector('.card-name, .cna') : null;
    var cn = document.querySelector('.tabbar .crumb-name');
    var name = nm ? nm.textContent : s;
    if (cn && cn.textContent !== name) { cn.textContent = name; }
    var fleet = document.querySelector('.fleet');
    var box = document.querySelector('.fleet > .cstat');
    if (v !== 'computer' || !fleet) { if (box) { box.parentNode.removeChild(box); } return; }
    var live = document.createElement('div'); live.className = 'dots';
    each('#ops-root > .monitor .dot-row', function (r) {
      var h = r.querySelector('.host');
      if (h && h.textContent === name) { live.appendChild(r.cloneNode(true)); }
    });
    var al = document.createElement('div'); al.className = 'alerts';
    each('#ops-root > .monitor .alert', function (r) {
      var w = r.querySelector('.when');
      if (w && w.textContent.indexOf(name + ' \u00b7') === 0) { al.appendChild(r.cloneNode(true)); }
    });
    if (!al.firstChild) {
      al.innerHTML = '<div class="alert none"><span class="tag">None</span><div><div class="msg"></div></div></div>';
      al.querySelector('.msg').textContent = 'No alerts for ' + name;
    }
    var html = '<div class="mon-col"><h2>Live system status</h2>' + live.outerHTML + '</div>' +
      '<div class="mon-col"><h2>Alerts feed</h2>' + al.outerHTML + '</div>';
    if (!box) { box = document.createElement('div'); box.className = 'monitor cstat'; fleet.appendChild(box); }
    if (box.innerHTML !== html) { box.innerHTML = html; }
  }
  document.addEventListener('click', function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('.tabbar [data-view-set]') : null;
    if (a) { ev.preventDefault(); set(a.getAttribute('data-view-set')); return; }
    var c = ev.target && ev.target.closest ? ev.target.closest('.tabbar [data-select-chip]') : null;
    if (c) {
      ev.preventDefault();
      var q = new URLSearchParams(location.search);
      q.delete('theme'); q.delete('action');
      q.set('select', c.getAttribute('data-select-chip')); q.set('view', 'computer');
      location.href = '/?' + q.toString();
    }
  });
  /* a #target in the address (a plan link, an approval card) opens the view that holds it */
  var h = location.hash ? location.hash.slice(1) : '';
  var t = h && /^[A-Za-z][\w-]*$/.test(h) ? document.getElementById(h) : null;
  var p = t;
  while (p && p.parentNode && p.parentNode.id !== 'ops-root') { p = p.parentNode; }
  var pv = !p || !p.parentNode ? '' : p.matches('.fleet, #approval') ? 'fleet' : p.matches('[data-p]') ? 'models' :
    p.matches('#reloc, .monitor, .tiles') ? 'status' : p.matches('#keys') ? 'keys' : p.matches('#deploy, #research') ? 'deploy' : '';
  if (pv) {
    if (pv === 'fleet') { if (cur() !== 'computer' && cur() !== 'actions') { root.setAttribute('data-view', 'actions'); } }
    else if (pv !== cur()) { root.setAttribute('data-view', pv); }
    try { localStorage.setItem(KEY, cur()); } catch (e) { /* ignore */ }
  }
  if (sel()) { try { localStorage.setItem('ops-web-select', sel()); } catch (e) { /* ignore */ } }
  window.opsView = { set: set, after: after, current: cur };
  after();
}());
