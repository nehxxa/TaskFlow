/* =====================================================================
   ANALYTICS SETUP — this is the only file you need to edit.
   Paste your IDs below. Leave a value empty ('') to switch that tool off.
   Tip: use GA4 directly OR GTM (with a GA4 tag inside), not both,
   otherwise every event is counted twice.
   ===================================================================== */
window.ANALYTICS_CONFIG = {
  GA4_ID: '',        // e.g. 'G-ABC123XYZ'  (GA4 > Admin > Data streams)
  GTM_ID: '',        // e.g. 'GTM-ABCD123'  (Google Tag Manager container)
  CLARITY_ID: '',    // e.g. 'abcd1234ef'   (Microsoft Clarity heatmaps/recordings)
  GOOGLE_FORM_EMBED_URL: '', // e.g. 'https://docs.google.com/forms/d/e/XXXX/viewform?embedded=true'
  DEBUG_MODE: true,  // sends events to GA4 > Admin > DebugView
  SHOW_EVENT_PANEL: true // on-page panel listing every event fired
};

(function () {
  var C = window.ANALYTICS_CONFIG;
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { dataLayer.push(arguments); };

  function loadScript(src) {
    var s = document.createElement('script');
    s.async = true;
    s.src = src;
    document.head.appendChild(s);
  }

  var user = null;
  try { user = JSON.parse(localStorage.getItem('demoUser')); } catch (e) {}

  // ---- Google Analytics 4 (gtag.js) ----
  if (C.GA4_ID) {
    loadScript('https://www.googletagmanager.com/gtag/js?id=' + C.GA4_ID);
    gtag('js', new Date());
    var cfg = {};
    if (C.DEBUG_MODE) cfg.debug_mode = true;
    if (user) cfg.user_id = user.id;
    gtag('config', C.GA4_ID, cfg);
    if (user) gtag('set', 'user_properties', { plan: user.plan || 'free' });
  }

  // ---- Google Tag Manager ----
  if (C.GTM_ID) {
    if (user) dataLayer.push({ user_id: user.id, user_plan: user.plan || 'free' });
    dataLayer.push({ 'gtm.start': Date.now(), event: 'gtm.js' });
    loadScript('https://www.googletagmanager.com/gtm.js?id=' + C.GTM_ID);
  }

  // ---- Microsoft Clarity ----
  if (C.CLARITY_ID) {
    window.clarity = window.clarity || function () { (window.clarity.q = window.clarity.q || []).push(arguments); };
    loadScript('https://www.clarity.ms/tag/' + C.CLARITY_ID);
    if (user) window.clarity('identify', user.id);
  }

  // ---- Event panel (helps you see what fires, even before GA is set up) ----
  var panelList = null;
  function logToPanel(name, params) {
    if (!C.SHOW_EVENT_PANEL) return;
    if (!panelList) {
      var p = document.createElement('div');
      p.id = 'event-panel';
      p.innerHTML = '<button type="button" id="event-panel-toggle">📊 Events</button><ol id="event-panel-list"></ol>';
      document.body.appendChild(p);
      panelList = p.querySelector('ol');
      p.querySelector('button').onclick = function () { p.classList.toggle('open'); };
    }
    var li = document.createElement('li');
    li.innerHTML = '<b>' + name + '</b> <code>' + JSON.stringify(params) + '</code>';
    panelList.insertBefore(li, panelList.firstChild);
  }
  var pending = [];
  function flushPanel() { pending.forEach(function (e) { logToPanel(e[0], e[1]); }); pending = null; }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', flushPanel);
  else setTimeout(flushPanel);

  /**
   * Send an event to every enabled tool.
   * track('sign_up', { method: 'email' })
   * Optional callback runs after GA4 confirms (or after 1s) — use it before navigating away.
   */
  window.track = function (name, params, callback) {
    params = params || {};
    var once = null;
    if (callback) {
      var done = false;
      once = function () { if (!done) { done = true; callback(); } };
      setTimeout(once, C.GA4_ID ? 1200 : 150); // fallback if GA is blocked
    }
    if (C.GA4_ID) {
      var gaParams = Object.assign({}, params);
      if (once) { gaParams.event_callback = once; gaParams.event_timeout = 1000; }
      gtag('event', name, gaParams);
    }
    if (C.GTM_ID) {
      if (params.items) {
        dataLayer.push({ ecommerce: null }); // clear previous ecommerce object
        dataLayer.push({ event: name, ecommerce: params });
      } else {
        dataLayer.push(Object.assign({ event: name }, params));
      }
    }
    if (C.CLARITY_ID) window.clarity('event', name);
    if (pending) pending.push([name, params]); else logToPanel(name, params);
  };

  /** Call after login/signup so GA4 can stitch sessions to one user. */
  window.identifyUser = function (u) {
    if (C.GA4_ID) {
      gtag('config', C.GA4_ID, { user_id: u.id, send_page_view: false });
      gtag('set', 'user_properties', { plan: u.plan || 'free' });
    }
    if (C.GTM_ID) dataLayer.push({ event: 'identify', user_id: u.id, user_plan: u.plan || 'free' });
    if (C.CLARITY_ID) window.clarity('identify', u.id);
  };

  /** Any element with data-track="event_name" is tracked on click.
      Extra data-* attributes become event parameters (data-label → label). */
  document.addEventListener('click', function (e) {
    var el = e.target.closest('[data-track]');
    if (!el) return;
    var params = {};
    Object.keys(el.dataset).forEach(function (k) {
      if (k !== 'track') params[k] = el.dataset[k];
    });
    track(el.dataset.track, params);
  });
})();
