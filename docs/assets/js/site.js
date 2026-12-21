// A copy button on code blocks and a light/dark toggle at the end of the top bar. Loads nothing external.
(function () {
  var KEY = 'runv8-theme';
  var root = document.documentElement;
  var ICON_COPY = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>';
  var ICON_OK = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>';
  var ICON_THEME = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3v18" /><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/></svg>';

  function effective() {
    var t = root.dataset.theme;
    if (t === 'light' || t === 'dark') return t;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  // Toggle: each press swaps light and dark and saves the choice in localStorage
  // (a small script in the head restores it on the next page).
  var tb = document.createElement('button');
  tb.type = 'button';
  tb.className = 'rv-theme-toggle';
  tb.innerHTML = ICON_THEME;
  function syncTheme() {
    var d = effective() === 'dark';
    tb.setAttribute('aria-pressed', d ? 'true' : 'false');
    tb.setAttribute('aria-label', d ? 'Switch to light theme' : 'Switch to dark theme');
    tb.title = tb.getAttribute('aria-label');
  }
  tb.addEventListener('click', function () {
    var next = effective() === 'dark' ? 'light' : 'dark';
    root.dataset.theme = next;
    try { localStorage.setItem(KEY, next); } catch (e) {}
    syncTheme();
  });
  syncTheme();
  (document.querySelector('.rv-links') || document.body).appendChild(tb);

  // Copy button
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (resolve, reject) {
      var ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy') ? resolve() : reject(); } catch (e) { reject(e); }
      document.body.removeChild(ta);
    });
  }
  document.querySelectorAll('.markdown pre:has(> code)').forEach(function (pre) {
    var wrap = document.createElement('div');
    wrap.className = 'rv-code';
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(pre);
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'rv-copy';
    b.setAttribute('aria-label', 'Copy code');
    b.innerHTML = ICON_COPY;
    wrap.appendChild(b);
    b.addEventListener('click', function () {
      var text = pre.querySelector('code').textContent.replace(/\n$/, '');
      copyText(text).then(function () {
        b.innerHTML = ICON_OK; b.setAttribute('aria-label', 'Copied');
        setTimeout(function () { b.innerHTML = ICON_COPY; b.setAttribute('aria-label', 'Copy code'); }, 1500);
      });
    });
  });
})();
