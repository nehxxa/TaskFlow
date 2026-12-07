/* Demo app logic. Accounts live in your browser's localStorage only —
   this is a practice site, not real authentication. */

var PLANS = {
  starter: { item_id: 'plan_starter', item_name: 'Starter Plan', price: 9 },
  pro:     { item_id: 'plan_pro',     item_name: 'Pro Plan',     price: 29 },
  team:    { item_id: 'plan_team',    item_name: 'Team Plan',    price: 79 }
};

// ---------- tiny helpers ----------
function $(sel) { return document.querySelector(sel); }
function param(name) { return new URLSearchParams(location.search).get(name); }
function getUser() { try { return JSON.parse(localStorage.getItem('demoUser')); } catch (e) { return null; } }
function getUsers() {
  var list;
  try { list = JSON.parse(localStorage.getItem('demoUsers')); } catch (e) {}
  if (!list || !list.length) list = [{ id: 'u_demo', name: 'Demo User', email: 'demo@example.com', password: 'demo123', plan: 'free' }];
  return list;
}
function saveUsers(list) { localStorage.setItem('demoUsers', JSON.stringify(list)); }
function setSession(u) {
  var safe = { id: u.id, name: u.name, email: u.email, plan: u.plan };
  localStorage.setItem('demoUser', JSON.stringify(safe));
  identifyUser(safe);
}
function showError(form, msg) {
  var box = form.querySelector('.error');
  box.textContent = msg;
  box.hidden = false;
}

// ---------- shared header / footer ----------
function renderChrome() {
  var user = getUser();
  var links = '<a href="index.html">Home</a><a href="pricing.html">Pricing</a><a href="contact.html">Contact</a>';
  links += user
    ? '<a href="dashboard.html">Dashboard</a><a href="#" id="logout">Log out</a>'
    : '<a href="login.html">Log in</a><a class="btn btn-small" href="signup.html" data-track="cta_click" data-label="nav_signup">Sign up</a>';
  $('header').innerHTML = '<a class="logo" href="index.html">✔ TaskFlow</a><nav>' + links + '</nav>';
  $('footer').innerHTML = '<p>TaskFlow is a fictional product for practicing web analytics. ' +
    '<a href="assets/brochure.txt" download>Download brochure</a> · ' +
    '<a href="https://support.google.com/analytics" target="_blank" rel="noopener">GA4 Help (outbound link)</a></p>';

  var out = $('#logout');
  if (out) out.onclick = function (e) {
    e.preventDefault();
    track('logout', {}, function () {
      localStorage.removeItem('demoUser');
      location.href = 'index.html';
    });
  };
}

// ---------- page logic ----------
var pages = {
  login: function () {
    var form = $('#login-form');
    var next = param('next') || 'dashboard.html';
    form.onsubmit = function (e) {
      e.preventDefault();
      var email = form.email.value.trim().toLowerCase();
      var u = getUsers().find(function (x) { return x.email === email && x.password === form.password.value; });
      if (!u) {
        track('login_failed', { method: 'email' });
        return showError(form, 'Wrong email or password. Try demo@example.com / demo123');
      }
      setSession(u);
      track('login', { method: 'email' }, function () { location.href = next; });
    };
  },

  signup: function () {
    var form = $('#signup-form');
    var started = false;
    form.addEventListener('focusin', function () {
      if (!started) { started = true; track('form_start', { form_name: 'signup' }); }
    });
    form.onsubmit = function (e) {
      e.preventDefault();
      var users = getUsers();
      var email = form.email.value.trim().toLowerCase();
      if (users.some(function (x) { return x.email === email; })) {
        return showError(form, 'An account with that email already exists. Log in instead.');
      }
      if (form.password.value.length < 6) return showError(form, 'Password must be at least 6 characters.');
      var u = { id: 'u_' + Date.now(), name: form.name.value.trim(), email: email, password: form.password.value, plan: 'free' };
      users.push(u);
      saveUsers(users);
      setSession(u);
      track('sign_up', { method: 'email', source: form.source.value }, function () {
        location.href = 'thank-you.html?type=signup';
      });
    };
  },

  contact: function () {
    var form = $('#contact-form');
    var started = false;
    form.addEventListener('focusin', function () {
      if (!started) { started = true; track('form_start', { form_name: 'contact' }); }
    });
    form.onsubmit = function (e) {
      e.preventDefault();
      // Never send names/emails/phone numbers to GA — it breaks Google's PII policy.
      track('generate_lead', { form_name: 'contact', topic: form.topic.value, currency: 'USD', value: 10 }, function () {
        location.href = 'thank-you.html?type=lead';
      });
    };

    var url = window.ANALYTICS_CONFIG.GOOGLE_FORM_EMBED_URL;
    var box = $('#google-form');
    if (url) {
      box.innerHTML = '<iframe src="' + url + '" width="100%" height="700" frameborder="0">Loading…</iframe>';
    }
  },

  pricing: function () {
    var items = Object.keys(PLANS).map(function (k, i) {
      return Object.assign({ index: i, item_list_name: 'Pricing page' }, PLANS[k]);
    });
    track('view_item_list', { item_list_name: 'Pricing page', items: items });

    document.querySelectorAll('[data-plan]').forEach(function (btn) {
      btn.onclick = function () {
        var key = btn.dataset.plan;
        var p = PLANS[key];
        track('add_to_cart', { currency: 'USD', value: p.price, items: [Object.assign({ quantity: 1 }, p)] }, function () {
          location.href = 'checkout.html?plan=' + key;
        });
      };
    });
  },

  checkout: function () {
    var key = param('plan');
    var p = PLANS[key];
    if (!p) { location.href = 'pricing.html'; return; }
    var items = [Object.assign({ quantity: 1 }, p)];
    $('#plan-name').textContent = p.item_name;
    $('#plan-price').textContent = '$' + p.price + '/month';
    track('begin_checkout', { currency: 'USD', value: p.price, items: items });

    var form = $('#checkout-form');
    var user = getUser();
    if (user) form.email.value = user.email;
    form.onsubmit = function (e) {
      e.preventDefault();
      if (user) {
        user.plan = key;
        localStorage.setItem('demoUser', JSON.stringify(user));
        saveUsers(getUsers().map(function (x) { return x.id === user.id ? Object.assign(x, { plan: key }) : x; }));
        identifyUser(user);
      }
      track('purchase', {
        transaction_id: 'T' + Date.now(),
        currency: 'USD', value: p.price, tax: 0, coupon: form.coupon.value.trim() || undefined,
        items: items
      }, function () {
        location.href = 'thank-you.html?type=purchase&plan=' + key;
      });
    };
  },

  dashboard: function () {
    var user = getUser();
    if (!user) { location.href = 'login.html?next=dashboard.html'; return; }
    $('#user-name').textContent = user.name;
    $('#user-plan').textContent = user.plan;
    $('#user-id').textContent = user.id;
  },

  thankyou: function () {
    var msgs = {
      signup:   ['Welcome aboard! 🎉', 'Your account is ready. This page is a good place for a "sign_up" conversion.', 'dashboard.html', 'Go to dashboard'],
      lead:     ['Thanks for reaching out!', 'We received your message. This page is a good place for a "generate_lead" conversion.', 'index.html', 'Back to home'],
      purchase: ['Payment successful ✅', 'You are now on the ' + (PLANS[param('plan')] || {}).item_name + '. No real money was charged.', 'dashboard.html', 'Go to dashboard']
    };
    var m = msgs[param('type')] || msgs.lead;
    $('#ty-title').textContent = m[0];
    $('#ty-text').textContent = m[1];
    $('#ty-link').href = m[2];
    $('#ty-link').textContent = m[3];
  }
};

renderChrome();
var page = document.body.dataset.page;
if (pages[page]) pages[page]();
