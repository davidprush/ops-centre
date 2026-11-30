/* ops-web 0.2.0: apply the saved theme before first paint (client-side only; nothing is sent anywhere). */
(function () {
  'use strict';
  try {
    if (new URLSearchParams(location.search).has('theme')) { return; }
    var t = localStorage.getItem('ops-web-theme');
    if (t === 'huddy' || t === 'github-dark' || t === 'slate') { document.documentElement.setAttribute('data-theme', t); }
  } catch (e) { /* storage may be unavailable */ }
}());
